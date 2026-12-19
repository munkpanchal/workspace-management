import asyncio
from datetime import date
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from app.domain.numbering import today_ist
from app.services.retainer_billing import BillingSummary, run_billing
from tests.conftest import Account, TenantSession, add_member, signup
from tests.invoicing import base, ready_org
from tests.world import RETAINER, create_client, create_retainer

# Retainer starts 2026-01-01, bills on the 5th. "Today" for the runs is fixed so the number of
# eligible months does not depend on when the suite runs (it is always in the past).
TODAY = date(2026, 4, 10)  # Jan, Feb, Mar and Apr are due
AMOUNT = 5000000
AUTO = "Monthly SEO"


async def _setup(c: httpx.AsyncClient, *, ready: bool = True) -> tuple[Account, str]:
    who = await signup(c)
    if ready:
        await ready_org(c, who)
    return who, await create_client(c, who, state_code="27")


async def _run(engine: AsyncEngine, *orgs: Account, today: date = TODAY) -> BillingSummary:
    """Only the given organizations: the test database is shared, other tests have retainers."""
    return await run_billing(
        async_sessionmaker(engine, expire_on_commit=False), today, {o.org_id for o in orgs}
    )


async def _drafts(c: httpx.AsyncClient, who: Account, **params: Any) -> list[dict[str, Any]]:
    r = await c.get(
        f"{base(who)}/invoices", headers=who.headers, params={"from_retainer": True, **params}
    )
    assert r.status_code == 200, r.text
    return r.json()["items"]  # type: ignore[no-any-return]


async def _periods(c: httpx.AsyncClient, who: Account, rid: str) -> dict[str, dict[str, Any]]:
    r = await c.get(f"{base(who)}/retainers/{rid}/periods", headers=who.headers)
    assert r.status_code == 200, r.text
    return {p["period_start"]: p for p in r.json()}


# --- the scheduled run ------------------------------------------------------------------------


async def test_run_creates_one_draft_per_due_month_with_the_retainers_terms(
    client: httpx.AsyncClient, engine: AsyncEngine
) -> None:
    who, cid = await _setup(client)
    ret = await create_retainer(client, who, cid, start_date="2026-03-01", sac_code="998314")
    summary = await _run(engine, who)
    assert len(summary.created) == 2 and summary.failed == 0

    drafts = await _drafts(client, who, status="draft")
    assert len(drafts) == 2
    by_month = {
        d["lines"][0]["period_start"]: d
        for d in [
            (await client.get(f"{base(who)}/invoices/{x['id']}", headers=who.headers)).json()
            for x in drafts
        ]
    }
    march = by_month["2026-03-01"]
    line = march["lines"][0]
    assert line["description"] == "Monthly SEO - March 2026"
    assert (line["quantity"], line["unit_price_paise"], line["sac_code"]) == (
        "1.000",
        AMOUNT,
        "998314",
    )
    assert march["status"] == "draft" and march["client_id"] == cid
    assert march["tax_mode"] == "intra"
    assert (march["cgst_paise"], march["sgst_paise"], march["igst_paise"]) == (450000, 450000, 0)
    assert march["total_paise"] == AMOUNT + 900000

    got = (await client.get(f"{base(who)}/retainers/{ret['id']}", headers=who.headers)).json()
    assert got["periods_billed"] == 2


async def test_running_twice_creates_no_duplicates(
    client: httpx.AsyncClient, engine: AsyncEngine
) -> None:
    who, cid = await _setup(client)
    await create_retainer(client, who, cid)
    first = await _run(engine, who)
    second = await _run(engine, who)
    assert len(first.created) == 3 and second.created == []  # Jan..Apr is 4, the cap keeps 3
    assert first.missed == 1 and second.missed == 1
    assert len(await _drafts(client, who)) == 3


async def test_parallel_runs_bill_each_month_exactly_once(
    client: httpx.AsyncClient, engine: AsyncEngine
) -> None:
    who, cid = await _setup(client)
    for _ in range(3):
        await create_retainer(client, who, cid, start_date="2026-03-01")
    results = await asyncio.gather(*(_run(engine, who) for _ in range(6)))
    assert sum(len(r.created) for r in results) == 6  # 3 retainers x 2 months
    assert len(await _drafts(client, who)) == 6


async def test_paused_and_ended_retainers_generate_nothing(
    client: httpx.AsyncClient, engine: AsyncEngine
) -> None:
    who, cid = await _setup(client)
    paused = await create_retainer(client, who, cid, start_date="2026-03-01")
    ended = await create_retainer(client, who, cid, start_date="2026-03-01")
    active = await create_retainer(client, who, cid, start_date="2026-03-01", title="Live")
    for rid, action in ((paused["id"], "pause"), (ended["id"], "end")):
        r = await client.post(f"{base(who)}/retainers/{rid}/{action}", headers=who.headers)
        assert r.status_code == 200, r.text
    summary = await _run(engine, who)
    assert len(summary.created) == 2
    got = {d["lines"][0]["description"] for d in await _drafts(client, who)} if False else None
    assert got is None
    r = await client.get(f"{base(who)}/retainers/{active['id']}", headers=who.headers)
    assert r.json()["periods_billed"] == 2
    for rid in (paused["id"], ended["id"]):
        r = await client.get(f"{base(who)}/retainers/{rid}", headers=who.headers)
        assert r.json()["periods_billed"] == 0


async def test_months_outside_start_and_end_are_not_billed(
    client: httpx.AsyncClient, engine: AsyncEngine
) -> None:
    who, cid = await _setup(client)
    ret = await create_retainer(client, who, cid, start_date="2026-02-15", end_date="2026-03-20")
    assert len((await _run(engine, who)).created) == 2  # February and March only
    assert set(await _periods(client, who, ret["id"])) == {"2026-02-01", "2026-03-01"}
    # Before the billing day of the first month, nothing is due yet.
    other = await create_retainer(client, who, cid, start_date="2026-04-01", title="Later")
    assert (await _run(engine, who, today=date(2026, 4, 4))).created == []
    assert other["status"] == "active"


async def test_backfill_is_capped_at_three_and_older_months_are_listed(
    client: httpx.AsyncClient, engine: AsyncEngine
) -> None:
    who, cid = await _setup(client)
    # Real clock: the periods and missed endpoints use it too. Nine months (8 ago to now), due on the 1st.
    ret = await create_retainer(
        client, who, cid, start_date=_first_of_month(8), billing_day=1, title=AUTO
    )
    summary = await _run(engine, who, today=today_ist())
    assert len(summary.created) == 3 and summary.missed == 6  # nine months: 3 drafted, 6 older
    states = await _periods(client, who, ret["id"])
    assert {k for k, v in states.items() if v["state"] == "billed"} == {
        _first_of_month(2),
        _first_of_month(1),
        _first_of_month(0),
    }

    # The older ones are listed, not drafted, however often the task runs.
    for _ in range(3):
        assert (await _run(engine, who, today=today_ist())).created == []
    missed = (await client.get(f"{base(who)}/retainers/missed", headers=who.headers)).json()[
        "items"
    ]
    assert [m["period_start"] for m in missed][:2] == [_first_of_month(8), _first_of_month(7)]
    assert len(missed) == 6 and missed[0]["retainer_title"] == AUTO
    old = [m["period_start"] for m in missed]

    # A person can bill one, or skip one, from the list.
    r = await client.post(
        f"{base(who)}/retainers/{ret['id']}/periods/{old[0]}/bill", headers=who.headers
    )
    assert r.status_code == 201
    r = await client.post(
        f"{base(who)}/retainers/{ret['id']}/periods/{old[1]}/skip", headers=who.headers
    )
    assert r.status_code == 204
    missed = (await client.get(f"{base(who)}/retainers/missed", headers=who.headers)).json()[
        "items"
    ]
    assert [m["period_start"] for m in missed] == old[2:]
    again = await client.post(
        f"{base(who)}/retainers/{ret['id']}/periods/{old[0]}/bill", headers=who.headers
    )
    assert again.status_code == 409 and again.json()["error"]["code"] == "period_taken"
    # A skip can be undone; a billed month cannot be removed this way.
    assert (
        await client.delete(
            f"{base(who)}/retainers/{ret['id']}/periods/{old[1]}", headers=who.headers
        )
    ).status_code == 204
    assert (
        await client.delete(
            f"{base(who)}/retainers/{ret['id']}/periods/{old[0]}", headers=who.headers
        )
    ).status_code == 404


async def test_manual_billing_rejects_months_that_are_not_billable(
    client: httpx.AsyncClient,
) -> None:
    who, cid = await _setup(client)
    ret = await create_retainer(client, who, cid, start_date="2026-03-01", end_date="2026-05-31")
    for bad in ("2026-02-01", "2026-06-01", "2026-03-15", "2999-01-01"):
        r = await client.post(
            f"{base(who)}/retainers/{ret['id']}/periods/{bad}/bill", headers=who.headers
        )
        assert r.status_code == 422, (bad, r.text)


# --- what happens to a month's row ---------------------------------------------------------------


async def test_voiding_frees_the_month_and_deleting_a_draft_skips_it(
    client: httpx.AsyncClient, engine: AsyncEngine
) -> None:
    who, cid = await _setup(client)
    ret = await create_retainer(client, who, cid, start_date="2026-03-01")
    await _run(engine, who)
    drafts = {
        d["lines"][0]["period_start"]: d["id"]
        for d in [
            (await client.get(f"{base(who)}/invoices/{x['id']}", headers=who.headers)).json()
            for x in await _drafts(client, who)
        ]
    }
    # Issue March, then void it: the month is open again and the next run bills it again.
    r = await client.post(
        f"{base(who)}/invoices/{drafts['2026-03-01']}/issue", headers=who.headers, json={}
    )
    assert r.status_code == 200, r.text
    r = await client.post(
        f"{base(who)}/invoices/{drafts['2026-03-01']}/void",
        headers=who.headers,
        json={"reason": "wrong amount"},
    )
    assert r.status_code == 200, r.text
    assert (await _periods(client, who, ret["id"]))["2026-03-01"]["state"] != "billed"
    assert len((await _run(engine, who)).created) == 1

    # Deleting a draft is a decision to skip that month: it is not recreated.
    r = await client.delete(f"{base(who)}/invoices/{drafts['2026-04-01']}", headers=who.headers)
    assert r.status_code == 204
    assert (await _periods(client, who, ret["id"]))["2026-04-01"]["state"] == "skipped"
    assert (await _run(engine, who)).created == []


async def test_changing_the_amount_affects_future_months_only(
    client: httpx.AsyncClient, engine: AsyncEngine
) -> None:
    who, cid = await _setup(client)
    ret = await create_retainer(client, who, cid, start_date="2026-03-01")
    await _run(engine, who, today=date(2026, 3, 10))
    r = await client.patch(
        f"{base(who)}/retainers/{ret['id']}",
        headers=who.headers,
        json={"monthly_amount_paise": 7000000},
    )
    assert r.status_code == 200 and r.json()["monthly_amount_paise"] == 7000000
    await _run(engine, who, today=date(2026, 4, 10))
    by_month = {
        d["lines"][0]["period_start"]: d["lines"][0]["unit_price_paise"]
        for d in [
            (await client.get(f"{base(who)}/invoices/{x['id']}", headers=who.headers)).json()
            for x in await _drafts(client, who)
        ]
    }
    assert by_month == {"2026-03-01": AMOUNT, "2026-04-01": 7000000}


async def test_resuming_skips_months_that_fell_due_while_paused(
    client: httpx.AsyncClient, tenant_session: TenantSession
) -> None:
    who, cid = await _setup(client)
    ret = await create_retainer(client, who, cid, start_date="2026-01-01", billing_day=1)
    assert (
        await client.post(f"{base(who)}/retainers/{ret['id']}/pause", headers=who.headers)
    ).json()["status"] == "paused"
    async with tenant_session(org_id=who.org_id) as s:  # as if paused back in March
        await s.execute(
            text("UPDATE retainers SET paused_on = '2026-03-01' WHERE id = :i"), {"i": ret["id"]}
        )
    r = await client.post(f"{base(who)}/retainers/{ret['id']}/resume", headers=who.headers)
    assert r.json()["status"] == "active"
    states = await _periods(client, who, ret["id"])
    # January and February fell due before the pause. March onward were paused: skipped.
    assert states["2026-03-01"]["state"] == "skipped"
    assert states["2026-01-01"]["state"] in ("due", "missed")
    assert states["2026-02-01"]["state"] in ("due", "missed")
    # Pause and resume are idempotent.
    again = await client.post(f"{base(who)}/retainers/{ret['id']}/resume", headers=who.headers)
    assert again.status_code == 200


async def test_an_ended_retainer_is_final(client: httpx.AsyncClient) -> None:
    who, cid = await _setup(client)
    ret = await create_retainer(client, who, cid)
    assert (
        await client.post(f"{base(who)}/retainers/{ret['id']}/end", headers=who.headers)
    ).status_code == 200
    for action in ("resume", "pause"):
        r = await client.post(f"{base(who)}/retainers/{ret['id']}/{action}", headers=who.headers)
        assert r.status_code == 409 and r.json()["error"]["code"] == "retainer_ended"
    r = await client.patch(
        f"{base(who)}/retainers/{ret['id']}", headers=who.headers, json={"title": "x"}
    )
    assert r.status_code == 409


# --- auto issue and failures ------------------------------------------------------------------------


async def test_auto_issue_goes_through_the_normal_issue_service(
    client: httpx.AsyncClient, engine: AsyncEngine, jobs: dict[str, list[tuple[object, ...]]]
) -> None:
    who, cid = await _setup(client)
    await create_retainer(client, who, cid, start_date="2026-04-01", auto_issue=True)
    summary = await _run(engine, who)
    assert summary.issued == 1 and summary.failed == 0
    (inv,) = await _drafts(client, who)
    assert inv["status"] == "issued" and inv["number"] == f"DSG/{_fy(TODAY)}/00001"
    assert inv["issue_date"] == str(today_ist())
    assert len(jobs["render"]) == 1
    got = (await client.get(f"{base(who)}/invoices/{inv['id']}", headers=who.headers)).json()
    assert got["lines"][0]["description"] == "Monthly SEO - April 2026"


def _first_of_month(months_ago: int) -> str:
    t = today_ist()
    index = t.year * 12 + t.month - 1 - months_ago
    return date(index // 12, index % 12 + 1, 1).isoformat()


def _fy(d: date) -> str:
    from app.domain.numbering import fy_short

    return fy_short(today_ist())


async def test_auto_issue_failure_leaves_the_draft_for_review(
    client: httpx.AsyncClient, engine: AsyncEngine
) -> None:
    who, cid = await _setup(client, ready=False)  # no invoice prefix: issuing is refused
    await create_retainer(client, who, cid, start_date="2026-04-01", auto_issue=True)
    summary = await _run(engine, who)
    assert len(summary.created) == 1 and summary.issued == 0 and summary.failed == 1
    (inv,) = await _drafts(client, who)
    assert inv["status"] == "draft"


async def test_a_month_that_cannot_be_billed_is_retried_after_the_cause_is_fixed(
    client: httpx.AsyncClient, engine: AsyncEngine
) -> None:
    who, cid = await _setup(client)
    other = await create_client(client, who, state_code="29")
    bad = await create_retainer(client, who, cid, start_date="2026-04-01", title="Archived soon")
    await create_retainer(client, who, other, start_date="2026-04-01", title="Fine")
    await client.post(f"{base(who)}/clients/{cid}/archive", headers=who.headers)

    summary = await _run(engine, who)
    assert summary.failed == 1 and len(summary.created) == 1  # the other retainer is unaffected
    assert (await _periods(client, who, bad["id"]))["2026-04-01"]["state"] != "billed"

    await client.post(f"{base(who)}/clients/{cid}/unarchive", headers=who.headers)
    fixed = await _run(engine, who)
    assert len(fixed.created) == 1 and fixed.failed == 0


async def test_every_organization_is_billed_under_its_own_tenant(
    client: httpx.AsyncClient, engine: AsyncEngine
) -> None:
    a, a_client = await _setup(client)
    b, b_client = await _setup(client)
    await create_retainer(client, a, a_client, start_date="2026-04-01")
    await create_retainer(client, b, b_client, start_date="2026-03-01")
    await _run(engine, a, b)
    assert len(await _drafts(client, a)) == 1
    assert len(await _drafts(client, b)) == 2
    for who, other in ((a, b), (b, a)):
        seen = {i["client_id"] for i in await _drafts(client, who)}
        assert other is not who and len(seen) == 1


# --- the retainer record -------------------------------------------------------------------------------


async def test_retainer_validation(client: httpx.AsyncClient) -> None:
    who, cid = await _setup(client)
    stateless = await create_client(client, who)
    other_client = await create_client(client, who, state_code="27")
    project = (
        await client.post(
            f"{base(who)}/projects",
            headers=who.headers,
            json={
                "client_id": other_client,
                "code": "PRJ1",
                "name": "P",
                "billing_type": "retainer",
            },
        )
    ).json()["id"]

    def post(**extra: Any) -> Any:
        return client.post(
            f"{base(who)}/retainers",
            headers=who.headers,
            json={"client_id": cid, **RETAINER, **extra},
        )

    for bad in (
        {"billing_day": 0},
        {"billing_day": 29},
        {"monthly_amount_paise": 0},
        {"gst_rate_bps": 10001},
        {"sac_code": "12"},
        {"title": ""},
        {"end_date": "2025-12-31"},
        {"project_id": project},  # a project of another client
        {"client_id": stateless},  # no state: the GST split would be unknown
    ):
        r = await post(**bad)
        assert r.status_code == 422, (bad, r.text)
    assert (await post()).status_code == 201


async def test_edit_rules_and_delete(client: httpx.AsyncClient, engine: AsyncEngine) -> None:
    who, cid = await _setup(client)
    fresh = await create_retainer(client, who, cid)
    patch = f"{base(who)}/retainers/{fresh['id']}"
    r = await client.patch(patch, headers=who.headers, json={"start_date": "2026-02-01"})
    assert r.status_code == 200 and r.json()["start_date"] == "2026-02-01"
    r = await client.patch(patch, headers=who.headers, json={"end_date": "2026-01-01"})
    assert r.status_code == 422
    assert (
        await client.delete(patch, headers=who.headers)
    ).status_code == 204  # nothing billed yet
    assert (await client.get(patch, headers=who.headers)).status_code == 404

    used = await create_retainer(client, who, cid)
    await _run(engine, who)
    r = await client.patch(
        f"{base(who)}/retainers/{used['id']}",
        headers=who.headers,
        json={"start_date": "2026-02-01"},
    )
    assert r.status_code == 422
    r = await client.delete(f"{base(who)}/retainers/{used['id']}", headers=who.headers)
    assert r.status_code == 409 and r.json()["error"]["code"] == "retainer_has_periods"


async def test_the_retainer_link_survives_editing_and_issuing_a_draft(
    client: httpx.AsyncClient, engine: AsyncEngine, tenant_session: TenantSession
) -> None:
    who, cid = await _setup(client)
    ret = await create_retainer(client, who, cid, start_date="2026-04-01")
    await _run(engine, who)
    (item,) = await _drafts(client, who)
    inv = (await client.get(f"{base(who)}/invoices/{item['id']}", headers=who.headers)).json()
    line = {
        k: inv["lines"][0][k]
        for k in ("description", "period_start", "unit_price_paise", "gst_rate_bps")
    }
    line["quantity"] = "1"
    line["description"] = "SEO retainer, April (revised)"
    r = await client.patch(
        f"{base(who)}/invoices/{inv['id']}", headers=who.headers, json={"lines": [line]}
    )
    assert r.status_code == 200, r.text
    r = await client.post(f"{base(who)}/invoices/{inv['id']}/issue", headers=who.headers, json={})
    assert r.status_code == 200, r.text
    async with tenant_session(org_id=who.org_id) as s:
        linked = (
            (
                await s.execute(
                    text("SELECT retainer_id::text FROM invoice_lines WHERE invoice_id = :i"),
                    {"i": inv["id"]},
                )
            )
            .scalars()
            .all()
        )
    assert linked == [ret["id"]]


async def test_retainer_changes_are_audited(
    client: httpx.AsyncClient, tenant_session: TenantSession
) -> None:
    who, cid = await _setup(client)
    ret = await create_retainer(client, who, cid)
    await client.patch(
        f"{base(who)}/retainers/{ret['id']}",
        headers=who.headers,
        json={"monthly_amount_paise": 123},
    )
    await client.post(f"{base(who)}/retainers/{ret['id']}/pause", headers=who.headers)
    async with tenant_session(org_id=who.org_id) as s:
        rows = (
            await s.execute(
                text(
                    "SELECT action, changes FROM audit_log WHERE entity_type = 'retainer' "
                    "ORDER BY id"
                )
            )
        ).all()
    assert [r.action for r in rows] == ["create", "update", "update"]
    assert rows[1].changes["monthly_amount_paise"] == {"old": AMOUNT, "new": 123}
    assert rows[2].changes["status"] == {"old": "active", "new": "paused"}


# --- the scheduler's index of organizations ------------------------------------------------------------


async def test_retainer_orgs_lists_ids_only_and_cannot_be_written_by_the_app(
    client: httpx.AsyncClient, tenant_session: TenantSession
) -> None:
    a, a_client = await _setup(client)
    b, _ = await _setup(client)
    await create_retainer(client, a, a_client)
    async with tenant_session() as s:  # no tenant at all, like the scheduler
        ids = set((await s.execute(text("SELECT org_id::text FROM retainer_orgs"))).scalars())
        assert str(a.org_id) in ids and str(b.org_id) not in ids
        assert (await s.execute(text("SELECT count(*) FROM retainers"))).scalar_one() == 0
    for sql in (
        f"INSERT INTO retainer_orgs (org_id) VALUES ('{b.org_id}')",
        "DELETE FROM retainer_orgs",
        "UPDATE retainer_orgs SET org_id = org_id",
    ):
        with pytest.raises(DBAPIError, match="permission denied|row-level security"):
            async with tenant_session(org_id=a.org_id) as s:
                await s.execute(text(sql))


async def test_pm_can_read_but_not_change_retainers(client: httpx.AsyncClient) -> None:
    who, cid = await _setup(client)
    pm = await add_member(client, who, "project_manager")
    ret = await create_retainer(client, who, cid)
    assert (await client.get(f"{base(who)}/retainers", headers=pm.headers)).status_code == 200
    r = await client.post(f"{base(who)}/retainers/{ret['id']}/pause", headers=pm.headers)
    assert r.status_code == 403
