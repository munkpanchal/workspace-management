import asyncio
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.domain.numbering import fy_short, today_ist
from tests.conftest import Account, TenantSession, signup
from tests.invoicing import CGST, IGST, LINE, TAXABLE, base, issue, new_invoice, ready_org, uid
from tests.world import create_client, create_project


async def _org(c: httpx.AsyncClient, **kw: str | None) -> Account:
    who = await signup(c)
    await ready_org(c, who, **kw)
    return who


def _fields(r: httpx.Response) -> set[str]:
    return {".".join(str(p) for p in d["loc"][1:]) for d in r.json()["error"]["details"]}


# ---- drafts and tax ---------------------------------------------------------------------


async def test_intra_state_draft_splits_cgst_and_sgst(client: httpx.AsyncClient) -> None:
    who = await _org(client)
    inv = await new_invoice(client, who)
    line = inv["lines"][0]
    assert (line["taxable_paise"], line["cgst_paise"], line["sgst_paise"], line["igst_paise"]) == (
        TAXABLE,
        CGST,
        CGST,
        0,
    )
    assert inv["status"] == "draft" and inv["number"] is None and inv["tax_mode"] == "intra"
    assert inv["subtotal_paise"] == TAXABLE
    assert inv["total_paise"] == TAXABLE + 2 * CGST
    assert line["quantity"] == "2.500"


async def test_inter_state_uses_igst_and_totals_are_sums_of_lines(
    client: httpx.AsyncClient,
) -> None:
    who = await _org(client)
    cid = await create_client(client, who, state_code="29")
    inv = await new_invoice(client, who, client_id=cid, lines=[LINE, LINE])
    assert inv["place_of_supply_state_code"] == "29" and inv["tax_mode"] == "inter"
    assert (inv["cgst_paise"], inv["sgst_paise"], inv["igst_paise"]) == (0, 0, 2 * IGST)
    assert inv["total_paise"] == 2 * (TAXABLE + IGST)


async def test_place_of_supply_can_differ_from_the_client_state(client: httpx.AsyncClient) -> None:
    who = await _org(client)
    inv = await new_invoice(client, who, place_of_supply_state_code="29")
    assert inv["tax_mode"] == "inter"
    patched = await client.patch(
        f"{base(who)}/invoices/{inv['id']}",
        headers=who.headers,
        json={"place_of_supply_state_code": "27"},
    )
    assert patched.json()["tax_mode"] == "intra"  # recomputed on save
    assert patched.json()["lines"][0]["cgst_paise"] == CGST


async def test_place_of_supply_is_required_when_the_client_has_no_state(
    client: httpx.AsyncClient,
) -> None:
    who = await _org(client)
    cid = await create_client(client, who)
    r = await client.post(f"{base(who)}/invoices", headers=who.headers, json={"client_id": cid})
    assert r.status_code == 422 and "place_of_supply_state_code" in _fields(r)
    bad = await client.post(
        f"{base(who)}/invoices",
        headers=who.headers,
        json={"client_id": cid, "place_of_supply_state_code": "00"},
    )
    assert bad.status_code == 422


async def test_without_an_organization_state_no_tax_is_computed(client: httpx.AsyncClient) -> None:
    who = await _org(client, state=None)
    inv = await new_invoice(client, who)
    assert inv["tax_mode"] is None and inv["total_paise"] == TAXABLE
    r = await issue(client, who, inv["id"])
    assert r.status_code == 422 and r.json()["error"]["code"] == "organization_not_ready"


@pytest.mark.parametrize(
    ("override", "field"),
    [
        ({"quantity": "0"}, "lines.0.quantity"),
        ({"quantity": "1.2345"}, "lines.0.quantity"),
        ({"unit_price_paise": -1}, "lines.0.unit_price_paise"),
        ({"gst_rate_bps": 10001}, "lines.0.gst_rate_bps"),
        ({"sac_code": "12"}, "lines.0.sac_code"),
        ({"description": ""}, "lines.0.description"),
        ({"unit_price_paise": 10**13, "quantity": "5"}, "lines.0.unit_price_paise"),
    ],
)
async def test_line_validation(
    client: httpx.AsyncClient, override: dict[str, object], field: str
) -> None:
    who = await _org(client)
    cid = await create_client(client, who, state_code="27")
    r = await client.post(
        f"{base(who)}/invoices",
        headers=who.headers,
        json={"client_id": cid, "lines": [{**LINE, **override}]},
    )
    assert r.status_code == 422 and field in _fields(r), r.text


async def test_a_line_project_must_belong_to_the_invoice_client(client: httpx.AsyncClient) -> None:
    who = await _org(client)
    mine = await create_client(client, who, state_code="27")
    other = await create_client(client, who, state_code="27")
    foreign_project = await create_project(client, who, other)
    own_project = await create_project(client, who, mine)
    bad = await client.post(
        f"{base(who)}/invoices",
        headers=who.headers,
        json={"client_id": mine, "lines": [{**LINE, "project_id": foreign_project}]},
    )
    assert bad.status_code == 422 and "lines.0.project_id" in _fields(bad)
    ok = await new_invoice(client, who, client_id=mine, lines=[{**LINE, "project_id": own_project}])
    assert ok["lines"][0]["project_id"] == own_project


async def test_archived_clients_cannot_be_invoiced(client: httpx.AsyncClient) -> None:
    who = await _org(client)
    cid = await create_client(client, who, state_code="27")
    await client.post(f"{base(who)}/clients/{cid}/archive", headers=who.headers)
    r = await client.post(f"{base(who)}/invoices", headers=who.headers, json={"client_id": cid})
    assert r.status_code == 422 and "client_id" in _fields(r)


async def test_patch_replaces_lines_and_delete_removes_a_draft(client: httpx.AsyncClient) -> None:
    who = await _org(client)
    inv = await new_invoice(client, who, lines=[LINE, LINE])
    r = await client.patch(
        f"{base(who)}/invoices/{inv['id']}",
        headers=who.headers,
        json={"lines": [{**LINE, "quantity": "1", "unit_price_paise": 100}], "notes": "Thanks"},
    )
    assert [x["line_no"] for x in r.json()["lines"]] == [1]
    assert r.json()["subtotal_paise"] == 100 and r.json()["notes"] == "Thanks"
    same = await client.patch(
        f"{base(who)}/invoices/{inv['id']}", headers=who.headers, json={"notes": "Thanks"}
    )
    assert len(same.json()["lines"]) == 1  # omitted lines are left alone
    bad = await client.patch(
        f"{base(who)}/invoices/{inv['id']}",
        headers=who.headers,
        json={"issue_date": "2026-05-10", "due_date": "2026-05-01"},
    )
    assert bad.status_code == 422 and "due_date" in _fields(bad)
    assert (
        await client.delete(f"{base(who)}/invoices/{inv['id']}", headers=who.headers)
    ).status_code == 204
    assert (
        await client.get(f"{base(who)}/invoices/{inv['id']}", headers=who.headers)
    ).status_code == 404


# ---- issue ------------------------------------------------------------------------------


async def test_issue_assigns_the_number_dates_and_snapshots(
    client: httpx.AsyncClient,
    tenant_session: TenantSession,
    jobs: dict[str, list[tuple[object, ...]]],
) -> None:
    who = await _org(client)
    cid = await create_client(
        client, who, state_code="27", payment_terms_days=45, gstin="27ABCDE1234F1Z5"
    )
    inv = await new_invoice(client, who, client_id=cid)
    r = await issue(client, who, inv["id"])
    assert r.status_code == 200, r.text
    out = r.json()
    today = today_ist()
    assert out["status"] == "issued"
    assert out["number"] == f"DSG/{fy_short(today)}/00001"
    assert out["issue_date"] == today.isoformat()
    assert out["due_date"] == (today + timedelta(days=45)).isoformat()
    assert out["total_paise"] == TAXABLE + 2 * CGST
    assert jobs["render"] == [(who.org_id, __import__("uuid").UUID(inv["id"]))]

    async with tenant_session(org_id=who.org_id) as s:
        row = (
            await s.execute(
                text("SELECT org_snapshot, client_snapshot FROM invoices WHERE id = :i"),
                {"i": inv["id"]},
            )
        ).one()
    assert (
        row.org_snapshot["legal_name"] == "Design Studio LLP"
        and row.org_snapshot["state_code"] == "27"
    )
    assert row.client_snapshot["gstin"] == "27ABCDE1234F1Z5"

    # Later edits to the live client and organization never touch the snapshots.
    await client.patch(
        f"{base(who)}/clients/{cid}", headers=who.headers, json={"legal_name": "Renamed Ltd"}
    )
    await client.put(
        f"{base(who)}/settings",
        headers=who.headers,
        json={"name": "New Name", "state_code": "29", "invoice_prefix": "ZZZ"},
    )
    async with tenant_session(org_id=who.org_id) as s:
        row = (
            await s.execute(
                text("SELECT org_snapshot, client_snapshot FROM invoices WHERE id = :i"),
                {"i": inv["id"]},
            )
        ).one()
    assert (
        row.org_snapshot["legal_name"] == "Design Studio LLP"
        and row.org_snapshot["state_code"] == "27"
    )
    assert row.client_snapshot["legal_name"] != "Renamed Ltd"


async def test_issue_uses_the_organization_default_terms_when_the_client_has_none(
    client: httpx.AsyncClient,
) -> None:
    who = await _org(client)
    inv = await new_invoice(client, who)
    out = (await issue(client, who, inv["id"])).json()
    assert out["due_date"] == (today_ist() + timedelta(days=30)).isoformat()


async def test_issue_is_idempotent_and_consumes_one_number(client: httpx.AsyncClient) -> None:
    who = await _org(client)
    first = await new_invoice(client, who)
    a = (await issue(client, who, first["id"])).json()
    b = (await issue(client, who, first["id"])).json()
    assert a == b
    second = await new_invoice(client, who)
    c = (await issue(client, who, second["id"])).json()
    assert c["number"].endswith("/00002")


async def test_issue_rules(client: httpx.AsyncClient) -> None:
    who = await _org(client)
    empty = await new_invoice(client, who, lines=[])
    r = await issue(client, who, empty["id"])
    assert r.status_code == 422 and r.json()["error"]["code"] == "no_lines"
    inv = await new_invoice(client, who)
    future = (today_ist() + timedelta(days=1)).isoformat()
    f = await issue(client, who, inv["id"], issue_date=future)
    assert f.status_code == 422 and "issue_date" in _fields(f)
    no_prefix = await _org(client, prefix=None)
    other = await new_invoice(client, no_prefix)
    assert (await issue(client, no_prefix, other["id"])).json()["error"][
        "code"
    ] == "organization_not_ready"


async def test_each_financial_year_has_its_own_counter(client: httpx.AsyncClient) -> None:
    who = await _org(client)
    old = await new_invoice(client, who)
    r = await issue(client, who, old["id"], issue_date="2026-03-15")
    assert r.json()["number"] == "DSG/25-26/00001" and r.json()["fy_label"] == "2025-26"
    new = await new_invoice(client, who)
    n = await issue(client, who, new["id"], issue_date="2026-04-01")
    assert n.json()["number"] == "DSG/26-27/00001"
    again = await new_invoice(client, who)
    assert (await issue(client, who, again["id"], issue_date="2026-03-31")).json()[
        "number"
    ] == "DSG/25-26/00002"


async def test_twenty_parallel_issues_are_unique_consecutive_and_gapless(
    client: httpx.AsyncClient,
) -> None:
    who = await _org(client)
    ids = [(await new_invoice(client, who))["id"] for _ in range(20)]
    results = await asyncio.gather(*(issue(client, who, i) for i in ids))
    assert all(r.status_code == 200 for r in results), [
        r.text for r in results if r.status_code != 200
    ]
    numbers = sorted(int(r.json()["number"].rsplit("/", 1)[1]) for r in results)
    assert numbers == list(range(1, 21))


async def test_parallel_issue_of_the_same_invoice_consumes_one_number(
    client: httpx.AsyncClient,
) -> None:
    who = await _org(client)
    inv = await new_invoice(client, who)
    results = await asyncio.gather(*(issue(client, who, inv["id"]) for _ in range(5)))
    assert {r.json()["number"] for r in results} == {f"DSG/{fy_short(today_ist())}/00001"}
    nxt = await issue(client, who, (await new_invoice(client, who))["id"])
    assert nxt.json()["number"].endswith("/00002")


async def test_organizations_keep_independent_counters(client: httpx.AsyncClient) -> None:
    a, b = await _org(client), await _org(client)
    na = (await issue(client, a, (await new_invoice(client, a))["id"])).json()["number"]
    nb = (await issue(client, b, (await new_invoice(client, b))["id"])).json()["number"]
    assert na.endswith("/00001") and nb.endswith("/00001")


async def test_a_failed_issue_does_not_burn_a_number(client: httpx.AsyncClient) -> None:
    who = await _org(client)
    bad = await new_invoice(client, who, lines=[])
    assert (await issue(client, who, bad["id"])).status_code == 422
    good = await new_invoice(client, who)
    assert (await issue(client, who, good["id"])).json()["number"].endswith("/00001")


# ---- immutability -----------------------------------------------------------------------


async def test_an_issued_invoice_rejects_edits_and_deletes_through_the_api(
    client: httpx.AsyncClient,
) -> None:
    who = await _org(client)
    inv = await new_invoice(client, who)
    await issue(client, who, inv["id"])
    patch = await client.patch(
        f"{base(who)}/invoices/{inv['id']}", headers=who.headers, json={"notes": "x"}
    )
    assert patch.status_code == 409 and patch.json()["error"]["code"] == "invoice_not_editable"
    delete = await client.delete(f"{base(who)}/invoices/{inv['id']}", headers=who.headers)
    assert delete.status_code == 409


@pytest.mark.parametrize(
    ("sql", "message"),
    [
        ("UPDATE invoices SET notes = 'edited'", "cannot be edited"),
        (
            "UPDATE invoices SET total_paise = total_paise + 1, subtotal_paise = subtotal_paise + 1",
            "cannot be edited",
        ),
        ("UPDATE invoices SET number = 'DSG/26-27/99999'", "cannot be edited"),
        ("UPDATE invoices SET client_snapshot = '{}'::jsonb", "cannot be edited"),
        ("UPDATE invoices SET status = 'draft'", "cannot go from"),
        ("DELETE FROM invoices", "cannot be deleted"),
        ("UPDATE invoice_lines SET unit_price_paise = 1", "cannot be changed"),
        ("DELETE FROM invoice_lines", "cannot be changed"),
        (
            "INSERT INTO invoice_lines (org_id, invoice_id, line_no, description, quantity, unit_price_paise,"
            " taxable_paise, gst_rate_bps) SELECT org_id, id, 99, 'sneaky', 1, 1, 1, 0 FROM invoices",
            "cannot be changed",
        ),
    ],
)
async def test_the_database_rejects_changes_to_an_issued_invoice(
    client: httpx.AsyncClient, tenant_session: TenantSession, sql: str, message: str
) -> None:
    who = await _org(client)
    inv = await new_invoice(client, who)
    await issue(client, who, inv["id"])
    with pytest.raises(DBAPIError, match=message):
        async with tenant_session(org_id=who.org_id) as s:
            await s.execute(text(sql))


async def test_the_database_rejects_leaving_void(
    client: httpx.AsyncClient, tenant_session: TenantSession
) -> None:
    who = await _org(client)
    inv = await new_invoice(client, who)
    await issue(client, who, inv["id"])
    await client.post(
        f"{base(who)}/invoices/{inv['id']}/void",
        headers=who.headers,
        json={"reason": "wrong client"},
    )
    with pytest.raises(DBAPIError, match="cannot go from"):
        async with tenant_session(org_id=who.org_id) as s:
            await s.execute(
                text("UPDATE invoices SET status = 'issued', voided_at = NULL, void_reason = NULL")
            )


async def test_the_database_rejects_an_issued_invoice_without_a_number(
    client: httpx.AsyncClient, tenant_session: TenantSession
) -> None:
    who = await _org(client)
    inv = await new_invoice(client, who)
    with pytest.raises(DBAPIError, match="ck_invoice_(number|issued_fields)"):
        async with tenant_session(org_id=who.org_id) as s:
            await s.execute(
                text("UPDATE invoices SET status = 'issued' WHERE id = :i"), {"i": inv["id"]}
            )


# ---- void -------------------------------------------------------------------------------


async def test_void_keeps_the_number_and_needs_a_reason(client: httpx.AsyncClient) -> None:
    who = await _org(client)
    inv = await new_invoice(client, who)
    done = (await issue(client, who, inv["id"])).json()
    url = f"{base(who)}/invoices/{inv['id']}/void"
    assert (await client.post(url, headers=who.headers, json={"reason": "no"})).status_code == 422
    assert (await client.post(url, headers=who.headers, json={})).status_code == 422
    voided = await client.post(
        url, headers=who.headers, json={"reason": "Issued to the wrong client"}
    )
    assert voided.status_code == 200
    body = voided.json()
    assert (body["status"], body["number"], body["void_reason"]) == (
        "void",
        done["number"],
        "Issued to the wrong client",
    )
    assert body["voided_at"] is not None
    again = await client.post(url, headers=who.headers, json={"reason": "something else"})
    assert again.json()["void_reason"] == "Issued to the wrong client"  # idempotent, unchanged
    listed = (
        await client.get(f"{base(who)}/invoices", headers=who.headers, params={"status": "void"})
    ).json()
    assert [i["number"] for i in listed["items"]] == [done["number"]]
    edit = await client.patch(
        f"{base(who)}/invoices/{inv['id']}", headers=who.headers, json={"notes": "x"}
    )
    assert edit.status_code == 409
    nxt = (await issue(client, who, (await new_invoice(client, who))["id"])).json()
    assert nxt["number"].endswith("/00002")  # the voided number is never reused


async def test_only_an_issued_invoice_can_be_voided(client: httpx.AsyncClient) -> None:
    who = await _org(client)
    draft = await new_invoice(client, who)
    r = await client.post(
        f"{base(who)}/invoices/{draft['id']}/void",
        headers=who.headers,
        json={"reason": "not needed"},
    )
    assert r.status_code == 409 and r.json()["error"]["code"] == "invoice_not_issued"


# ---- listing ----------------------------------------------------------------------------


async def test_list_filters(client: httpx.AsyncClient) -> None:
    who = await _org(client)
    c1 = await create_client(client, who, state_code="27")
    c2 = await create_client(client, who, state_code="27")
    draft = await new_invoice(client, who, client_id=c1)
    issued = await new_invoice(client, who, client_id=c2)
    done = (await issue(client, who, issued["id"], issue_date="2026-04-10")).json()

    async def ids(**params: str) -> set[str]:
        r = await client.get(f"{base(who)}/invoices", headers=who.headers, params=params)
        assert r.status_code == 200, r.text
        return {i["id"] for i in r.json()["items"]}

    assert await ids() == {draft["id"], issued["id"]}
    assert await ids(status="draft") == {draft["id"]}
    assert await ids(client_id=c2) == {issued["id"]}
    assert await ids(issued_from="2026-04-10", issued_to="2026-04-10") == {issued["id"]}
    assert await ids(issued_from="2026-04-11") == set()
    assert await ids(q=done["number"][-8:-3]) == {issued["id"]}
    assert await ids(q="%") == set()  # LIKE wildcards are literal


async def test_keyset_pagination_visits_every_invoice_once(client: httpx.AsyncClient) -> None:
    who = await _org(client)
    created = {(await new_invoice(client, who))["id"] for _ in range(7)}
    seen: list[str] = []
    cursor: str | None = None
    for _ in range(10):
        params = {"limit": "3", **({"cursor": cursor} if cursor else {})}
        page = (
            await client.get(f"{base(who)}/invoices", headers=who.headers, params=params)
        ).json()
        seen += [i["id"] for i in page["items"]]
        cursor = page["next_cursor"]
        if cursor is None:
            break
    assert len(seen) == len(set(seen)) == 7 and set(seen) == created
    bad = await client.get(
        f"{base(who)}/invoices", headers=who.headers, params={"cursor": "garbage"}
    )
    assert bad.status_code == 422
    assert (
        await client.get(f"{base(who)}/invoices", headers=who.headers, params={"limit": "101"})
    ).status_code == 422


# ---- audit ------------------------------------------------------------------------------


async def test_invoice_changes_are_audited(
    client: httpx.AsyncClient, tenant_session: TenantSession
) -> None:
    who = await _org(client)
    inv = await new_invoice(client, who)
    await client.patch(
        f"{base(who)}/invoices/{inv['id']}", headers=who.headers, json={"notes": "n1"}
    )
    await issue(client, who, inv["id"])
    doomed = await new_invoice(client, who)
    await client.delete(f"{base(who)}/invoices/{doomed['id']}", headers=who.headers)
    async with tenant_session(org_id=who.org_id) as s:
        rows = (
            await s.execute(
                text(
                    "SELECT action, changes FROM audit_log WHERE entity_type = 'invoice' AND entity_id = :i ORDER BY id"
                ),
                {"i": inv["id"]},
            )
        ).all()
        deleted = (
            (
                await s.execute(
                    text(
                        "SELECT action FROM audit_log WHERE entity_type = 'invoice' "
                        "AND entity_id = :i ORDER BY id"
                    ),
                    {"i": doomed["id"]},
                )
            )
            .scalars()
            .all()
        )
    assert [r.action for r in rows] == ["create", "update", "update"]
    assert rows[1].changes == {"notes": {"old": None, "new": "n1"}}
    assert rows[2].changes["status"] == {"old": "draft", "new": "issued"}
    assert rows[2].changes["number"]["new"].startswith("DSG/")
    assert deleted == ["create", "delete"]


async def test_foreign_ids_are_not_accepted(client: httpx.AsyncClient) -> None:
    who = await _org(client)
    r = await client.post(f"{base(who)}/invoices", headers=who.headers, json={"client_id": uid()})
    assert r.status_code == 422
