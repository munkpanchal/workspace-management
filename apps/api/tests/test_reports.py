import httpx

from app.domain.numbering import today_ist
from tests.books import build_books
from tests.conftest import add_member, signup
from tests.invoicing import base, ready_org
from tests.world import create_client, create_retainer

JAN_MAR = {"from_month": "2026-01-01", "to_month": "2026-03-31"}


async def test_margin_matches_the_hand_calculated_books(client: httpx.AsyncClient) -> None:
    who = await signup(client)
    books = await build_books(client, who)
    r = await client.get(f"{base(who)}/reports/margin", headers=who.headers)
    assert r.status_code == 200, r.text
    body = r.json()
    got = {p["project_id"]: p for p in body["projects"]}
    expected = {
        books.p1: (7_500_000, 3_300_000, 4_200_000, 56.0),
        books.p2: (3_000_000, 4_000_000, -1_000_000, -33.33),
        books.p3: (4_000_000, 100_000, 3_900_000, 97.5),
        books.p4: (0, 50_000, -50_000, None),
    }
    assert set(got) == set(expected)
    for pid, (rev, cost, margin, pct) in expected.items():
        p = got[pid]
        assert (p["revenue_taxable_paise"], p["cost_paise"], p["margin_paise"]) == (
            rev,
            cost,
            margin,
        ), pid
        assert p["margin_pct"] == pct, pid
    assert body["totals"] == {
        "revenue_taxable_paise": 14_500_000,
        "cost_paise": 7_450_000,
        "margin_paise": 7_050_000,
        "margin_pct": 48.62,
    }
    # Biggest revenue first.
    assert [p["project_id"] for p in body["projects"]] == [
        books.p1,
        books.p3,
        books.p2,
        books.p4,
    ]


async def test_margin_can_be_narrowed_to_one_client(client: httpx.AsyncClient) -> None:
    who = await signup(client)
    books = await build_books(client, who)
    r = await client.get(
        f"{base(who)}/reports/margin", headers=who.headers, params={"client_id": books.client_b}
    )
    assert {p["project_id"] for p in r.json()["projects"]} == {books.p3, books.p4}
    assert r.json()["totals"]["revenue_taxable_paise"] == 4_000_000


async def test_revenue_by_client_and_month_is_net_of_credit_notes(
    client: httpx.AsyncClient,
) -> None:
    who = await signup(client)
    books = await build_books(client, who)
    r = await client.get(f"{base(who)}/reports/revenue", headers=who.headers, params=JAN_MAR)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["months"] == ["2026-01-01", "2026-02-01", "2026-03-01"]
    rows = {c["client_id"]: c for c in body["clients"]}
    assert rows[books.client_a]["by_month"] == [10_500_000, 500_000, -200_000]
    assert rows[books.client_a]["total_paise"] == 10_800_000
    assert rows[books.client_b]["by_month"] == [0, 4_000_000, 0]
    assert body["totals_by_month"] == [10_500_000, 4_500_000, -200_000]
    assert body["total_paise"] == 14_800_000
    # Largest client first. GST is never revenue, void and draft invoices change nothing.
    assert [c["client_id"] for c in body["clients"]] == [books.client_a, books.client_b]


async def test_revenue_uses_the_issue_month_at_its_boundaries(client: httpx.AsyncClient) -> None:
    who = await signup(client)
    await ready_org(client, who)
    cid = await create_client(client, who, state_code="27")
    for day, amount in (("2026-01-31", 100_000), ("2026-02-01", 200_000)):
        r = await client.post(
            f"{base(who)}/invoices",
            headers=who.headers,
            json={
                "client_id": cid,
                "place_of_supply_state_code": "27",
                "lines": [
                    {
                        "description": "x",
                        "quantity": "1",
                        "unit_price_paise": amount,
                        "gst_rate_bps": 1800,
                    }
                ],
            },
        )
        inv = r.json()["id"]
        issued = await client.post(
            f"{base(who)}/invoices/{inv}/issue", headers=who.headers, json={"issue_date": day}
        )
        assert issued.status_code == 200, issued.text
    r = await client.get(
        f"{base(who)}/reports/revenue",
        headers=who.headers,
        params={"from_month": "2026-01-15", "to_month": "2026-02-10"},
    )
    assert r.json()["clients"][0]["by_month"] == [100_000, 200_000]


async def test_revenue_defaults_to_the_last_twelve_months_and_validates_the_range(
    client: httpx.AsyncClient,
) -> None:
    who = await signup(client)
    r = await client.get(f"{base(who)}/reports/revenue", headers=who.headers)
    months = r.json()["months"]
    assert len(months) == 12
    assert months[-1] == today_ist().replace(day=1).isoformat()
    assert r.json()["clients"] == []

    backwards = await client.get(
        f"{base(who)}/reports/revenue",
        headers=who.headers,
        params={"from_month": "2026-05-01", "to_month": "2026-01-01"},
    )
    assert backwards.status_code == 422
    too_long = await client.get(
        f"{base(who)}/reports/revenue",
        headers=who.headers,
        params={"from_month": "2020-01-01", "to_month": "2026-01-01"},
    )
    assert too_long.status_code == 422
    edge = await client.get(
        f"{base(who)}/reports/revenue",
        headers=who.headers,
        params={"from_month": "2023-02-01", "to_month": "2026-01-01"},
    )
    assert edge.status_code == 200 and len(edge.json()["months"]) == 36


async def test_retainer_mrr_counts_active_retainers_only(client: httpx.AsyncClient) -> None:
    who = await signup(client)
    cid = await create_client(client, who, state_code="27")
    a = await create_retainer(client, who, cid, title="A", monthly_amount_paise=5_000_000)
    await create_retainer(client, who, cid, title="B", monthly_amount_paise=2_000_000)
    paused = await create_retainer(client, who, cid, title="C", monthly_amount_paise=9_000_000)
    ended = await create_retainer(client, who, cid, title="D", monthly_amount_paise=1_000_000)
    for rid, action in ((paused["id"], "pause"), (ended["id"], "end")):
        r = await client.post(f"{base(who)}/retainers/{rid}/{action}", headers=who.headers)
        assert r.status_code == 200, r.text
    r = await client.get(f"{base(who)}/reports/retainers", headers=who.headers)
    body = r.json()
    assert body["mrr_paise"] == 7_000_000
    assert (body["active_count"], body["paused_count"]) == (2, 1)
    assert [i["title"] for i in body["items"]] == ["A", "B"]
    assert body["items"][0]["retainer_id"] == a["id"]

    # An amount change applies to the report straight away (future months only for billing).
    r = await client.patch(
        f"{base(who)}/retainers/{a['id']}",
        headers=who.headers,
        json={"monthly_amount_paise": 6_000_000},
    )
    assert r.status_code == 200, r.text
    again = await client.get(f"{base(who)}/reports/retainers", headers=who.headers)
    assert again.json()["mrr_paise"] == 8_000_000


async def test_reports_are_limited_to_roles_that_may_read_them(client: httpx.AsyncClient) -> None:
    owner = await signup(client)
    await build_books(client, owner)
    for role in ("project_manager", "viewer"):
        who = await add_member(client, owner, role)
        for path in ("revenue", "margin", "retainers", "aging"):
            r = await client.get(f"{base(owner)}/reports/{path}", headers=who.headers)
            assert r.status_code == 403, (role, path)
    finance = await add_member(client, owner, "finance")
    for path in ("revenue", "margin", "retainers", "aging"):
        r = await client.get(f"{base(owner)}/reports/{path}", headers=finance.headers)
        assert r.status_code == 200, path


async def test_other_organizations_figures_never_appear(client: httpx.AsyncClient) -> None:
    a, b = await signup(client), await signup(client)
    books = await build_books(client, a)
    for path in ("revenue", "margin", "retainers"):
        r = await client.get(f"{base(b)}/reports/{path}", headers=b.headers)
        assert r.status_code == 200
        assert books.client_a not in r.text and books.p1 not in r.text
    assert (await client.get(f"{base(b)}/reports/margin", headers=b.headers)).json()[
        "projects"
    ] == []
