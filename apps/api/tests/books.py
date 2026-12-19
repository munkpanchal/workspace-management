"""A small set of books with hand-calculated results, shared by the report and export suites.

All dates are fixed and in the past so the figures never depend on when the suite runs.

Client A (intra-state, 18% GST):
  P1, P2 belong to A. Invoice 1 (issued 2026-01-15): P1 5,000,000 + P1 2 x 1,000,000 +
  P2 3,000,000 + a line with no project 500,000 = 10,500,000 taxable.
  Invoice 2 (issued 2026-02-10): P1 1,500,000. A void invoice (P1 9,000,000) and a draft
  (P1 7,000,000) must change nothing.
  Credit note on invoice 1 tagged to P1: 1,000,000 taxable (2026-02-05).
  Credit note on invoice 1 with no project: 200,000 taxable (2026-03-01).
Client B:
  P3 and P4 belong to B. Invoice 3 (issued 2026-02-20): P3 4,000,000.

Costs: P1 2,500,000 + 800,000. P2 4,000,000. P3 100,000. P4 50,000 (no revenue).

Project revenue and margin (paise):
  P1  7,500,000 - 3,300,000 =  4,200,000  56.00%
  P2  3,000,000 - 4,000,000 = -1,000,000  -33.33%
  P3  4,000,000 -   100,000 =  3,900,000  97.50%
  P4          0 -    50,000 =    -50,000  null
  all 14,500,000 - 7,450,000 = 7,050,000  48.62%
Client revenue by month (net of credit notes by their own month):
  A: Jan 10,500,000  Feb 1,500,000 - 1,000,000 = 500,000  Mar -200,000  = 10,800,000
  B: Feb 4,000,000
"""

from dataclasses import dataclass

import httpx

from tests.conftest import Account
from tests.invoicing import base, ready_org
from tests.world import create_client, create_cost, create_project


@dataclass
class Books:
    who: Account
    client_a: str
    client_b: str
    p1: str
    p2: str
    p3: str
    p4: str
    inv1: str
    inv2: str
    inv3: str


def line(amount: int, project_id: str | None = None, qty: str = "1") -> dict[str, object]:
    unit = amount // int(qty)
    out: dict[str, object] = {
        "description": "Work",
        "quantity": qty,
        "unit_price_paise": unit,
        "gst_rate_bps": 1800,
    }
    if project_id:
        out["project_id"] = project_id
    return out


async def _issue(
    c: httpx.AsyncClient, who: Account, client_id: str, lines: list[dict[str, object]], on: str
) -> str:
    r = await c.post(
        f"{base(who)}/invoices",
        headers=who.headers,
        json={"client_id": client_id, "place_of_supply_state_code": "27", "lines": lines},
    )
    assert r.status_code == 201, r.text
    inv = str(r.json()["id"])
    r = await c.post(
        f"{base(who)}/invoices/{inv}/issue", headers=who.headers, json={"issue_date": on}
    )
    assert r.status_code == 200, r.text
    return inv


async def _credit(
    c: httpx.AsyncClient, who: Account, inv: str, taxable: int, on: str, project: str | None
) -> None:
    r = await c.post(
        f"{base(who)}/invoices/{inv}/credit-notes",
        headers=who.headers,
        json={
            "taxable_paise": taxable,
            "gst_rate_bps": 1800,
            "reason": "Scope reduced",
            "issue_date": on,
            "project_id": project,
        },
    )
    assert r.status_code == 201, r.text


async def build_books(c: httpx.AsyncClient, who: Account) -> Books:
    await ready_org(c, who)
    a = await create_client(c, who, state_code="27")
    b = await create_client(c, who, state_code="29")
    p1, p2 = await create_project(c, who, a), await create_project(c, who, a)
    p3, p4 = await create_project(c, who, b), await create_project(c, who, b)

    inv1 = await _issue(
        c,
        who,
        a,
        [line(5_000_000, p1), line(2_000_000, p1, qty="2"), line(3_000_000, p2), line(500_000)],
        "2026-01-15",
    )
    inv2 = await _issue(c, who, a, [line(1_500_000, p1)], "2026-02-10")
    inv3 = await _issue(c, who, b, [line(4_000_000, p3)], "2026-02-20")

    void = await _issue(c, who, a, [line(9_000_000, p1)], "2026-01-20")
    r = await c.post(
        f"{base(who)}/invoices/{void}/void", headers=who.headers, json={"reason": "Entered twice"}
    )
    assert r.status_code == 200, r.text
    r = await c.post(
        f"{base(who)}/invoices",
        headers=who.headers,
        json={
            "client_id": a,
            "place_of_supply_state_code": "27",
            "lines": [line(7_000_000, p1)],
        },
    )
    assert r.status_code == 201, r.text  # stays a draft

    await _credit(c, who, inv1, 1_000_000, "2026-02-05", p1)
    await _credit(c, who, inv1, 200_000, "2026-03-01", None)

    for project, amount in (
        (p1, 2_500_000),
        (p1, 800_000),
        (p2, 4_000_000),
        (p3, 100_000),
        (p4, 50_000),
    ):
        await create_cost(c, who, project, amount_paise=amount)
    return Books(who, a, b, p1, p2, p3, p4, inv1, inv2, inv3)
