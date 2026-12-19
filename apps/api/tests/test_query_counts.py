"""List and report endpoints must run the same number of SQL statements for 3 rows or 30.

A count that grows with the data is an N+1. Each path is measured on a small set of books, then
again after adding more of every kind of record, and the two counts must match.
"""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import httpx
import pytest
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine

from tests.books import Books, build_books, line
from tests.conftest import Account, signup
from tests.invoicing import base
from tests.world import (
    create_client,
    create_contact,
    create_cost,
    create_payment,
    create_project,
    create_retainer,
)


@contextmanager
def counted(engine: AsyncEngine) -> Iterator[list[str]]:
    seen: list[str] = []

    def on_execute(conn: Any, cursor: Any, statement: str, *_: Any) -> None:
        seen.append(statement)

    event.listen(engine.sync_engine, "before_cursor_execute", on_execute)
    try:
        yield seen
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", on_execute)


def _paths(who: Account, b: Books) -> list[str]:
    o = base(who)
    return [
        f"{o}/clients",
        f"{o}/clients/{b.client_a}/contacts",
        f"{o}/clients/{b.client_a}/summary",
        f"{o}/projects",
        f"{o}/projects/{b.p1}/costs",
        f"{o}/invoices",
        f"{o}/invoices?status=issued&payment_status=unpaid",
        f"{o}/invoices/{b.inv1}/credit-notes",
        f"{o}/payments",
        f"{o}/retainers",
        f"{o}/retainers/missed",
        f"{o}/members",
        f"{o}/audit-log",
        f"{o}/reports/aging",
        f"{o}/reports/revenue",
        f"{o}/reports/margin",
        f"{o}/reports/retainers",
        f"{o}/exports/invoices.csv",
        f"{o}/exports/payments.csv",
        f"{o}/exports/clients.csv",
    ]


async def _measure(
    c: httpx.AsyncClient, engine: AsyncEngine, who: Account, paths: list[str]
) -> dict[str, int]:
    out: dict[str, int] = {}
    for path in paths:
        with counted(engine) as seen:
            r = await c.get(path, headers=who.headers)
        assert r.status_code == 200, (path, r.status_code, r.text[:200])
        out[path] = len(seen)
    return out


async def _more(c: httpx.AsyncClient, who: Account, rounds: int) -> None:
    for _ in range(rounds):
        cid = await create_client(c, who, state_code="29")
        await create_contact(c, who, cid)
        pid = await create_project(c, who, cid)
        await create_cost(c, who, pid)
        await create_retainer(c, who, cid, title=f"R {uuid.uuid4().hex[:6]}")
        r = await c.post(
            f"{base(who)}/invoices",
            headers=who.headers,
            json={
                "client_id": cid,
                "place_of_supply_state_code": "27",
                "lines": [line(1_000_000, pid)],
            },
        )
        inv = r.json()["id"]
        r = await c.post(f"{base(who)}/invoices/{inv}/issue", headers=who.headers, json={})
        assert r.status_code == 200, r.text
        await create_payment(
            c, who, cid, allocations=[{"invoice_id": inv, "cash_paise": 5000}], amount_paise=5000
        )


@pytest.mark.parametrize("extra_rounds", [4])
async def test_no_list_endpoint_runs_more_queries_as_data_grows(
    client: httpx.AsyncClient, engine: AsyncEngine, extra_rounds: int
) -> None:
    who = await signup(client)
    books = await build_books(client, who)
    paths = _paths(who, books)
    await _measure(client, engine, who, paths)  # warm-up: first request may prepare statements
    before = await _measure(client, engine, who, paths)
    await _more(client, who, extra_rounds)
    after = await _measure(client, engine, who, paths)
    grew = {
        p.split("/orgs/")[1][37:]: (before[p], after[p]) for p in paths if before[p] != after[p]
    }
    assert not grew, f"query count grew with the data (before, after): {grew}"
    # A sanity bound too: nothing should need dozens of statements.
    assert max(after.values()) < 25, after
