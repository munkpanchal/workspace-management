import asyncio
import uuid
from datetime import timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.domain.numbering import today_ist
from tests.conftest import Account, TenantSession, add_member, signup
from tests.invoicing import base, issue, new_invoice, ready_org
from tests.world import create_client

# One line of 1000.00 at 18%: taxable 100000, GST 18000, total 118000 paise.
LINE = {
    "description": "Retainer",
    "quantity": "1",
    "unit_price_paise": 100000,
    "gst_rate_bps": 1800,
}
TOTAL, TAXABLE = 118000, 100000


async def _setup(c: httpx.AsyncClient) -> tuple[Account, str]:
    who = await signup(c)
    await ready_org(c, who)
    return who, await create_client(c, who, state_code="27")


async def _issued(
    c: httpx.AsyncClient, who: Account, client_id: str, **issue_body: Any
) -> dict[str, Any]:
    inv = await new_invoice(c, who, client_id=client_id, lines=[LINE])
    r = await issue(c, who, inv["id"], **issue_body)
    assert r.status_code == 200, r.text
    return r.json()  # type: ignore[no-any-return]


def _pay_body(client_id: str, amount: int, allocations: list[dict[str, Any]] | None = None) -> Any:
    return {
        "client_id": client_id,
        "received_on": "2026-04-10",
        "method": "bank_transfer",
        "amount_paise": amount,
        "allocations": allocations or [],
    }


async def _pay(
    c: httpx.AsyncClient,
    who: Account,
    client_id: str,
    amount: int,
    allocations: list[dict[str, Any]] | None = None,
    headers: dict[str, str] | None = None,
) -> httpx.Response:
    return await c.post(
        f"{base(who)}/payments",
        headers={**who.headers, **(headers or {})},
        json=_pay_body(client_id, amount, allocations),
    )


async def _get_invoice(c: httpx.AsyncClient, who: Account, invoice_id: str) -> dict[str, Any]:
    r = await c.get(f"{base(who)}/invoices/{invoice_id}", headers=who.headers)
    assert r.status_code == 200, r.text
    return r.json()  # type: ignore[no-any-return]


def _alloc(invoice_id: str, cash: int, tds: int = 0) -> dict[str, Any]:
    return {"invoice_id": invoice_id, "cash_paise": cash, "tds_paise": tds}


# --- outstanding matches hand-calculated fixtures ------------------------------------------


async def test_cash_plus_tds_settles_an_invoice_and_matches_the_hand_calculation(
    client: httpx.AsyncClient,
) -> None:
    who, cid = await _setup(client)
    inv = await _issued(client, who, cid)
    before = await _get_invoice(client, who, inv["id"])
    assert (before["outstanding_paise"], before["payment_status"]) == (TOTAL, "unpaid")

    # 10% TDS on the taxable value (not on GST): 10000. Cash is the remaining 108000.
    r = await _pay(client, who, cid, 108000, [_alloc(inv["id"], 108000, 10000)])
    assert r.status_code == 201, r.text
    body = r.json()
    assert (body["allocated_paise"], body["unapplied_paise"]) == (108000, 0)

    after = await _get_invoice(client, who, inv["id"])
    assert after["paid_cash_paise"] == 108000
    assert after["tds_settled_paise"] == 10000
    assert (after["outstanding_paise"], after["payment_status"]) == (0, "paid")


async def test_partial_payment_and_unapplied_credit(client: httpx.AsyncClient) -> None:
    who, cid = await _setup(client)
    inv = await _issued(client, who, cid)
    r = await _pay(client, who, cid, 70000, [_alloc(inv["id"], 50000)])
    assert r.status_code == 201
    assert r.json()["unapplied_paise"] == 20000
    got = await _get_invoice(client, who, inv["id"])
    assert (got["outstanding_paise"], got["payment_status"]) == (68000, "partial")

    summary = (await client.get(f"{base(who)}/clients/{cid}/summary", headers=who.headers)).json()
    assert summary == {
        "billed_paise": TOTAL,
        "credited_paise": 0,
        "paid_cash_paise": 50000,
        "tds_settled_paise": 0,
        "outstanding_paise": 68000,
        "unapplied_paise": 20000,
    }
    # Applying the unapplied cash later, to another invoice, uses up the credit.
    pid = r.json()["id"]
    second = await _issued(client, who, cid)
    r = await client.post(
        f"{base(who)}/payments/{pid}/allocations",
        headers=who.headers,
        json=_alloc(second["id"], 20000),
    )
    assert r.status_code == 201 and r.json()["unapplied_paise"] == 0


async def test_payment_status_filter(client: httpx.AsyncClient) -> None:
    who, cid = await _setup(client)
    unpaid, partial, paid = [await _issued(client, who, cid) for _ in range(3)]
    await _pay(client, who, cid, 1000, [_alloc(partial["id"], 1000)])
    await _pay(client, who, cid, TOTAL, [_alloc(paid["id"], TOTAL)])
    draft = await new_invoice(client, who, client_id=cid, lines=[LINE])

    async def ids(status: str) -> set[str]:
        r = await client.get(
            f"{base(who)}/invoices", headers=who.headers, params={"payment_status": status}
        )
        assert r.status_code == 200, r.text
        return {i["id"] for i in r.json()["items"]}

    assert await ids("unpaid") == {unpaid["id"]}
    assert await ids("partial") == {partial["id"]}
    assert await ids("paid") == {paid["id"]}
    assert draft["id"] not in await ids("unpaid")


# --- rules the database cannot express ------------------------------------------------------


@pytest.mark.parametrize(
    ("cash", "tds"), [(TOTAL + 1, 0), (0, TOTAL + 1), (TOTAL, 1), (100000, 18001)]
)
async def test_cannot_allocate_more_than_the_invoice_outstanding(
    client: httpx.AsyncClient, cash: int, tds: int
) -> None:
    who, cid = await _setup(client)
    inv = await _issued(client, who, cid)
    r = await _pay(client, who, cid, 500000, [_alloc(inv["id"], cash, tds)])
    assert r.status_code == 409 and r.json()["error"]["code"] == "over_allocated"
    # The failed request must leave nothing behind, not even the payment.
    listed = (await client.get(f"{base(who)}/payments", headers=who.headers)).json()
    assert listed["items"] == []


async def test_cannot_allocate_more_cash_than_the_payment_holds(client: httpx.AsyncClient) -> None:
    who, cid = await _setup(client)
    a, b = await _issued(client, who, cid), await _issued(client, who, cid)
    r = await _pay(client, who, cid, 100000, [_alloc(a["id"], 60000), _alloc(b["id"], 60000)])
    assert r.status_code == 422  # the request itself is inconsistent

    pid = (await _pay(client, who, cid, 100000, [_alloc(a["id"], 60000)])).json()["id"]
    r = await client.post(
        f"{base(who)}/payments/{pid}/allocations", headers=who.headers, json=_alloc(b["id"], 40001)
    )
    assert r.status_code == 409 and r.json()["error"]["code"] == "over_allocated"
    ok = await client.post(
        f"{base(who)}/payments/{pid}/allocations", headers=who.headers, json=_alloc(b["id"], 40000)
    )
    assert ok.status_code == 201


async def test_tds_does_not_consume_payment_cash(client: httpx.AsyncClient) -> None:
    who, cid = await _setup(client)
    inv = await _issued(client, who, cid)
    r = await _pay(client, who, cid, 1000, [_alloc(inv["id"], 1000, 10000)])
    assert r.status_code == 201 and r.json()["unapplied_paise"] == 0


async def test_cannot_pay_another_clients_invoice(
    client: httpx.AsyncClient, tenant_session: TenantSession
) -> None:
    who, cid = await _setup(client)
    other = await create_client(client, who, state_code="27")
    theirs = await _issued(client, who, other)
    r = await _pay(client, who, cid, 1000, [_alloc(theirs["id"], 1000)])
    assert r.status_code == 422 and "different client" in r.text
    pid = (await _pay(client, who, cid, 1000)).json()["id"]
    r = await client.post(
        f"{base(who)}/payments/{pid}/allocations", headers=who.headers, json=_alloc(theirs["id"], 1)
    )
    assert r.status_code == 422

    # Even with the application bypassed, the composite foreign keys refuse the pairing.
    with pytest.raises(DBAPIError, match="violates foreign key"):
        async with tenant_session(org_id=who.org_id, user_id=who.user_id) as s:
            await s.execute(
                text(
                    "INSERT INTO payment_allocations "
                    "(org_id, payment_id, invoice_id, client_id, cash_paise, created_by) "
                    "VALUES (:o, :p, :i, :c, 1, :u)"
                ),
                {"o": who.org_id, "p": pid, "i": theirs["id"], "c": cid, "u": who.user_id},
            )


async def test_only_issued_invoices_take_payments(client: httpx.AsyncClient) -> None:
    who, cid = await _setup(client)
    draft = await new_invoice(client, who, client_id=cid, lines=[LINE])
    r = await _pay(client, who, cid, 1000, [_alloc(draft["id"], 1000)])
    assert r.status_code == 422
    voided = await _issued(client, who, cid)
    await client.post(
        f"{base(who)}/invoices/{voided['id']}/void", headers=who.headers, json={"reason": "oops"}
    )
    assert (await _pay(client, who, cid, 1000, [_alloc(voided["id"], 1000)])).status_code == 422


async def test_duplicate_allocation_and_future_date_are_rejected(
    client: httpx.AsyncClient,
) -> None:
    who, cid = await _setup(client)
    inv = await _issued(client, who, cid)
    pid = (await _pay(client, who, cid, 5000, [_alloc(inv["id"], 100)])).json()["id"]
    r = await client.post(
        f"{base(who)}/payments/{pid}/allocations", headers=who.headers, json=_alloc(inv["id"], 100)
    )
    assert r.status_code == 409 and r.json()["error"]["code"] == "allocation_exists"
    future = {**_pay_body(cid, 100), "received_on": str(today_ist() + timedelta(days=1))}
    r = await client.post(f"{base(who)}/payments", headers=who.headers, json=future)
    assert r.status_code == 422
    for bad in (0, -5):
        assert (await _pay(client, who, cid, bad)).status_code == 422


# --- concurrency ----------------------------------------------------------------------------


async def test_concurrent_allocations_cannot_overdraw_one_payment(
    client: httpx.AsyncClient,
) -> None:
    who, cid = await _setup(client)
    invoices = [await _issued(client, who, cid) for _ in range(10)]
    pid = (await _pay(client, who, cid, 100000)).json()["id"]

    async def go(inv: dict[str, Any]) -> int:
        r = await client.post(
            f"{base(who)}/payments/{pid}/allocations",
            headers=who.headers,
            json=_alloc(inv["id"], 30000),
        )
        return r.status_code

    codes = await asyncio.gather(*(go(i) for i in invoices))
    assert sorted(codes) == [201] * 3 + [409] * 7
    got = (await client.get(f"{base(who)}/payments/{pid}", headers=who.headers)).json()
    assert got["allocated_paise"] == 90000 and got["unapplied_paise"] == 10000


async def test_concurrent_payments_cannot_overpay_one_invoice(client: httpx.AsyncClient) -> None:
    who, cid = await _setup(client)
    inv = await _issued(client, who, cid)
    pids = [(await _pay(client, who, cid, 50000)).json()["id"] for _ in range(10)]

    async def go(pid: str) -> int:
        r = await client.post(
            f"{base(who)}/payments/{pid}/allocations",
            headers=who.headers,
            json=_alloc(inv["id"], 30000),
        )
        return r.status_code

    codes = await asyncio.gather(*(go(p) for p in pids))
    assert sorted(codes) == [201] * 3 + [409] * 7  # 3 x 30000 = 90000 <= 118000 < 4 x 30000
    got = await _get_invoice(client, who, inv["id"])
    assert (got["paid_cash_paise"], got["outstanding_paise"]) == (90000, 28000)


async def test_concurrent_payment_and_credit_note_cannot_overdraw_an_invoice(
    client: httpx.AsyncClient,
) -> None:
    who, cid = await _setup(client)
    inv = await _issued(client, who, cid)
    pids = [(await _pay(client, who, cid, 100000)).json()["id"] for _ in range(4)]

    async def alloc(pid: str) -> int:
        r = await client.post(
            f"{base(who)}/payments/{pid}/allocations",
            headers=who.headers,
            json=_alloc(inv["id"], 60000),
        )
        return r.status_code

    async def credit() -> int:
        r = await client.post(
            f"{base(who)}/invoices/{inv['id']}/credit-notes",
            headers=who.headers,
            json={"taxable_paise": 50000, "gst_rate_bps": 0, "reason": "Goodwill"},
        )
        return r.status_code

    await asyncio.gather(*(alloc(p) for p in pids), credit(), credit())
    got = await _get_invoice(client, who, inv["id"])
    assert got["outstanding_paise"] >= 0, got


# --- deletion and audit ---------------------------------------------------------------------


async def test_deleting_allocations_and_payments_restores_balances_and_is_audited(
    client: httpx.AsyncClient, tenant_session: TenantSession
) -> None:
    who, cid = await _setup(client)
    inv = await _issued(client, who, cid)
    pay = (await _pay(client, who, cid, TOTAL, [_alloc(inv["id"], 100000, 18000)])).json()
    r = await client.delete(
        f"{base(who)}/payments/{pay['id']}/allocations/{pay['allocations'][0]['id']}",
        headers=who.headers,
    )
    assert r.status_code == 204
    assert (await _get_invoice(client, who, inv["id"]))["payment_status"] == "unpaid"

    await client.post(
        f"{base(who)}/payments/{pay['id']}/allocations",
        headers=who.headers,
        json=_alloc(inv["id"], 5),
    )
    assert (
        await client.delete(f"{base(who)}/payments/{pay['id']}", headers=who.headers)
    ).status_code == 204
    assert (
        await client.get(f"{base(who)}/payments/{pay['id']}", headers=who.headers)
    ).status_code == 404
    assert (await _get_invoice(client, who, inv["id"]))["outstanding_paise"] == TOTAL

    async with tenant_session(org_id=who.org_id) as sess:
        rows = (
            await sess.execute(
                text(
                    "SELECT entity_type, action, changes FROM audit_log WHERE entity_type LIKE 'payment%'"
                )
            )
        ).all()
    assert {(r.entity_type, r.action) for r in rows} >= {
        ("payment", "create"),
        ("payment", "delete"),
        ("payment_allocation", "create"),
        ("payment_allocation", "delete"),
    }
    gone = next(r for r in rows if r.entity_type == "payment" and r.action == "delete")
    assert gone.changes["amount_paise"]["old"] == TOTAL


# --- credit notes ---------------------------------------------------------------------------


async def _credit(
    c: httpx.AsyncClient, who: Account, invoice_id: str, taxable: int, rate: int = 1800, **x: Any
) -> httpx.Response:
    return await c.post(
        f"{base(who)}/invoices/{invoice_id}/credit-notes",
        headers=who.headers,
        json={"taxable_paise": taxable, "gst_rate_bps": rate, "reason": "Scope reduced", **x},
    )


async def test_credit_note_uses_the_invoice_tax_mode_and_its_own_number_series(
    client: httpx.AsyncClient,
) -> None:
    who, cid = await _setup(client)
    intra = await _issued(client, who, cid)
    inter_client = await create_client(client, who, state_code="29")
    inter = await _issued(client, who, inter_client)

    r = await _credit(client, who, intra["id"], 25003)  # 18% of 25003 = 4500.54 -> 4501 total GST
    assert r.status_code == 201, r.text
    n = r.json()
    assert (n["cgst_paise"], n["sgst_paise"], n["igst_paise"]) == (2250, 2250, 0)
    assert n["total_paise"] == 25003 + 4500 and n["number"].startswith("CDSG/")
    assert n["number"].endswith("/0001") and len(n["number"]) <= 16

    n2 = (await _credit(client, who, inter["id"], 25003)).json()
    assert (n2["cgst_paise"], n2["sgst_paise"], n2["igst_paise"]) == (0, 0, 4501)
    assert n2["number"].endswith("/0002")

    got = await _get_invoice(client, who, intra["id"])
    assert got["credited_paise"] == n["total_paise"]
    assert got["outstanding_paise"] == TOTAL - n["total_paise"]
    listed = (
        await client.get(f"{base(who)}/invoices/{intra['id']}/credit-notes", headers=who.headers)
    ).json()
    assert [x["id"] for x in listed] == [n["id"]]


async def test_credit_notes_cannot_exceed_the_invoice(client: httpx.AsyncClient) -> None:
    who, cid = await _setup(client)
    inv = await _issued(client, who, cid)
    assert (await _credit(client, who, inv["id"], TAXABLE + 1)).json()["error"]["code"] == (
        "credit_exceeds_invoice"
    )
    assert (await _credit(client, who, inv["id"], 60000)).status_code == 201  # 70800
    r = await _credit(client, who, inv["id"], 40001)  # 47201 against the 47200 that is left
    assert r.status_code == 409 and r.json()["error"]["code"] == "credit_exceeds_invoice"
    assert (await _credit(client, who, inv["id"], 40000)).status_code == 201  # exactly 47200
    got = await _get_invoice(client, who, inv["id"])
    assert (got["outstanding_paise"], got["payment_status"]) == (0, "paid")


async def test_credit_cannot_exceed_what_is_still_owed(client: httpx.AsyncClient) -> None:
    who, cid = await _setup(client)
    inv = await _issued(client, who, cid)
    await _pay(client, who, cid, 100000, [_alloc(inv["id"], 100000)])
    r = await _credit(client, who, inv["id"], 20000, 0)  # 20000 > 18000 owed
    assert r.status_code == 409 and r.json()["error"]["code"] == "credit_exceeds_outstanding"
    assert (await _credit(client, who, inv["id"], 18000, 0)).status_code == 201
    got = await _get_invoice(client, who, inv["id"])
    assert (got["outstanding_paise"], got["payment_status"]) == (0, "paid")


async def test_full_credit_marks_the_invoice_paid(client: httpx.AsyncClient) -> None:
    who, cid = await _setup(client)
    inv = await _issued(client, who, cid)
    assert (await _credit(client, who, inv["id"], TAXABLE)).status_code == 201
    got = await _get_invoice(client, who, inv["id"])
    assert (got["outstanding_paise"], got["payment_status"]) == (0, "paid")


async def test_credit_note_rules(client: httpx.AsyncClient) -> None:
    who, cid = await _setup(client)
    draft = await new_invoice(client, who, client_id=cid, lines=[LINE])
    assert (await _credit(client, who, draft["id"], 100)).status_code == 409
    inv = await _issued(client, who, cid)
    tomorrow = str(today_ist() + timedelta(days=1))
    assert (await _credit(client, who, inv["id"], 100, issue_date=tomorrow)).status_code == 422
    assert (await _credit(client, who, inv["id"], 100, issue_date="2000-01-01")).status_code == 422
    assert (
        await _credit(client, who, inv["id"], 100, project_id=str(uuid.uuid4()))
    ).status_code == 422
    assert (await _credit(client, who, inv["id"], 100, reason="x")).status_code == 422


async def test_concurrent_credit_notes_get_distinct_numbers_and_respect_the_cap(
    client: httpx.AsyncClient,
) -> None:
    who, cid = await _setup(client)
    inv = await _issued(client, who, cid)
    results = await asyncio.gather(*(_credit(client, who, inv["id"], 30000, 0) for _ in range(8)))
    ok = [r.json() for r in results if r.status_code == 201]
    assert len(ok) == 3  # 3 x 30000 <= 118000 < 4 x 30000
    assert sorted(n["number"][-4:] for n in ok) == ["0001", "0002", "0003"]
    assert {r.status_code for r in results} == {201, 409}


async def test_credit_notes_are_immutable_in_the_database(
    client: httpx.AsyncClient, tenant_session: TenantSession
) -> None:
    who, cid = await _setup(client)
    inv = await _issued(client, who, cid)
    note = (await _credit(client, who, inv["id"], 1000)).json()
    for sql, message in (
        ("UPDATE credit_notes SET taxable_paise = 1", "cannot be edited"),
        ("UPDATE credit_notes SET reason = 'changed'", "cannot be edited"),
        ("DELETE FROM credit_notes", "cannot be deleted"),
    ):
        with pytest.raises(DBAPIError, match=message):
            async with tenant_session(org_id=who.org_id) as s:
                await s.execute(text(sql + f" WHERE id = '{note['id']}'"))


async def test_void_is_blocked_by_payments_and_credit_notes(client: httpx.AsyncClient) -> None:
    who, cid = await _setup(client)
    paid, credited, clean = [await _issued(client, who, cid) for _ in range(3)]
    pay = (await _pay(client, who, cid, 100, [_alloc(paid["id"], 100)])).json()
    await _credit(client, who, credited["id"], 100)

    async def void(i: dict[str, Any]) -> httpx.Response:
        return await client.post(
            f"{base(who)}/invoices/{i['id']}/void",
            headers=who.headers,
            json={"reason": "entered twice"},
        )

    for blocked in (paid, credited):
        r = await void(blocked)
        assert r.status_code == 409 and r.json()["error"]["code"] == "invoice_has_activity"
    assert (await void(clean)).status_code == 200
    # Removing the allocation unblocks the invoice that only had a payment.
    await client.delete(
        f"{base(who)}/payments/{pay['id']}/allocations/{pay['allocations'][0]['id']}",
        headers=who.headers,
    )
    assert (await void(paid)).status_code == 200


# --- idempotency ----------------------------------------------------------------------------


async def test_payment_idempotency_key_replays_instead_of_duplicating(
    client: httpx.AsyncClient,
) -> None:
    who, cid = await _setup(client)
    inv = await _issued(client, who, cid)
    key = {"Idempotency-Key": "pay-" + uuid.uuid4().hex}
    first = await _pay(client, who, cid, 5000, [_alloc(inv["id"], 5000)], headers=key)
    second = await _pay(client, who, cid, 5000, [_alloc(inv["id"], 5000)], headers=key)
    assert first.status_code == second.status_code == 201
    assert first.json() == second.json()
    listed = (await client.get(f"{base(who)}/payments", headers=who.headers)).json()["items"]
    assert len(listed) == 1
    assert (await _get_invoice(client, who, inv["id"]))["paid_cash_paise"] == 5000

    changed = await _pay(client, who, cid, 6000, headers=key)
    assert (
        changed.status_code == 422 and changed.json()["error"]["code"] == "idempotency_key_reused"
    )
    assert (
        await _pay(client, who, cid, 5000, headers={"Idempotency-Key": "short"})
    ).status_code == 422


async def test_parallel_duplicate_requests_with_one_key_create_one_payment(
    client: httpx.AsyncClient,
) -> None:
    who, cid = await _setup(client)
    key = {"Idempotency-Key": "par-" + uuid.uuid4().hex}
    rs = await asyncio.gather(*(_pay(client, who, cid, 700, headers=key) for _ in range(6)))
    assert {r.status_code for r in rs} == {201}
    assert len({r.json()["id"] for r in rs}) == 1
    assert (
        len((await client.get(f"{base(who)}/payments", headers=who.headers)).json()["items"]) == 1
    )


async def test_a_failed_request_does_not_burn_its_key(client: httpx.AsyncClient) -> None:
    who, cid = await _setup(client)
    inv = await _issued(client, who, cid)
    key = {"Idempotency-Key": "fail-" + uuid.uuid4().hex}
    bad = await _pay(client, who, cid, 500000, [_alloc(inv["id"], TOTAL + 1)], headers=key)
    assert bad.status_code == 409
    good = await _pay(client, who, cid, 500000, [_alloc(inv["id"], TOTAL + 1)], headers=key)
    assert good.status_code == 409  # same request, same answer, and no phantom payment
    assert (await client.get(f"{base(who)}/payments", headers=who.headers)).json()["items"] == []


async def test_invoice_creation_idempotency_key(client: httpx.AsyncClient) -> None:
    who, cid = await _setup(client)
    key = {"Idempotency-Key": "inv-" + uuid.uuid4().hex}
    body = {"client_id": cid, "lines": [LINE]}
    rs = [
        await client.post(f"{base(who)}/invoices", headers={**who.headers, **key}, json=body)
        for _ in range(3)
    ]
    assert {r.status_code for r in rs} == {201} and len({r.json()["id"] for r in rs}) == 1
    listed = (await client.get(f"{base(who)}/invoices", headers=who.headers)).json()["items"]
    assert len(listed) == 1


async def test_idempotency_keys_are_per_organization(client: httpx.AsyncClient) -> None:
    a, a_client = await _setup(client)
    b, b_client = await _setup(client)
    key = {"Idempotency-Key": "shared-" + uuid.uuid4().hex}
    ra = await _pay(client, a, a_client, 100, headers=key)
    rb = await _pay(client, b, b_client, 100, headers=key)
    assert ra.status_code == rb.status_code == 201 and ra.json()["id"] != rb.json()["id"]


# --- permissions and visibility -------------------------------------------------------------


async def test_payment_fields_are_absent_for_roles_without_payment_read(
    client: httpx.AsyncClient,
) -> None:
    who, cid = await _setup(client)
    inv = await _issued(client, who, cid)
    pm = await add_member(client, who, "project_manager")
    viewer = await add_member(client, who, "viewer")
    finance = await add_member(client, who, "finance")

    for member, sees in ((pm, False), (viewer, False), (finance, True)):
        one = (await client.get(f"{base(who)}/invoices/{inv['id']}", headers=member.headers)).json()
        row = (await client.get(f"{base(who)}/invoices", headers=member.headers)).json()["items"][0]
        for body in (one, row):
            assert ("outstanding_paise" in body) is sees, (member.email, sorted(body))
            assert ("payment_status" in body) is sees
        denied = await client.get(
            f"{base(who)}/invoices", headers=member.headers, params={"payment_status": "unpaid"}
        )
        assert (denied.status_code == 200) is sees


# --- aging ----------------------------------------------------------------------------------


async def test_aging_report_buckets_and_totals(client: httpx.AsyncClient) -> None:
    who, cid = await _setup(client)
    other = await create_client(client, who, state_code="27")
    today = today_ist()
    made: dict[int, dict[str, Any]] = {}
    # Issue dates chosen so due dates land at these ages (the org's default terms are applied).
    for age, client_id in ((0, cid), (10, cid), (45, cid), (75, other), (200, other)):
        probe = await _issued(
            client, who, client_id, issue_date=str(today - timedelta(days=age + 60))
        )
        made[age] = probe
    # Due date = issue date + terms; recompute the real overdue days from what the API returned.
    expected: dict[str, int] = {}
    for inv in made.values():
        days = max(0, (today - _date(inv["due_date"])).days)
        expected[inv["id"]] = days

    report = (await client.get(f"{base(who)}/reports/aging", headers=who.headers)).json()
    assert report["as_of"] == str(today)
    flat = {i["invoice_id"]: i for c in report["clients"] for i in c["invoices"]}
    assert set(flat) == set(expected)
    for inv_id, days in expected.items():
        assert flat[inv_id]["days_overdue"] == days
        assert flat[inv_id]["outstanding_paise"] == TOTAL
    assert report["totals"]["total"] == TOTAL * 5
    assert (
        sum(report["totals"][k] for k in ("current", "d1_30", "d31_60", "d61_90", "d90_plus"))
        == (report["totals"]["total"])
    )
    for c in report["clients"]:
        assert c["total"] == sum(i["outstanding_paise"] for i in c["invoices"])

    # Settled invoices drop out; the client filter narrows the report.
    first = made[0]
    await _pay(client, who, cid, TOTAL, [_alloc(first["id"], TOTAL)])
    narrowed = (
        await client.get(
            f"{base(who)}/reports/aging", headers=who.headers, params={"client_id": cid}
        )
    ).json()
    assert {i["invoice_id"] for c in narrowed["clients"] for i in c["invoices"]} == {
        made[10]["id"],
        made[45]["id"],
    }


def _date(value: str) -> Any:
    from datetime import date

    return date.fromisoformat(value)


async def test_aging_requires_report_read(client: httpx.AsyncClient) -> None:
    who, _ = await _setup(client)
    pm = await add_member(client, who, "project_manager")
    r = await client.get(f"{base(who)}/reports/aging", headers=pm.headers)
    assert r.status_code == 403
