import csv
import io

import httpx
import pytest

from app.domain.numbering import today_ist
from app.services import exports
from tests.books import build_books
from tests.conftest import add_member, signup
from tests.invoicing import base
from tests.world import create_client, create_payment


def _rows(r: httpx.Response) -> list[dict[str, str]]:
    assert r.status_code == 200, r.text
    return list(csv.DictReader(io.StringIO(r.content.decode("utf-8-sig"))))


@pytest.mark.parametrize(
    ("paise", "text"),
    [(0, "0.00"), (5, "0.05"), (100, "1.00"), (123456789, "1234567.89"), (-250, "-2.50")],
)
def test_rupees_uses_integer_math(paise: int, text: str) -> None:
    assert exports.rupees(paise) == text


@pytest.mark.parametrize("danger", ["=1+1", "+91 98765", "-5", "@SUM(A1)", "\tx", "\rx"])
def test_text_cells_that_could_run_as_formulas_are_quoted(danger: str) -> None:
    assert exports.text_cell(danger) == "'" + danger


@pytest.mark.parametrize("fine", ["Acme", "A-B", "1+1", "", None])
def test_ordinary_text_is_left_alone(fine: str | None) -> None:
    assert exports.text_cell(fine) == (fine or "")


async def test_invoice_export_has_the_right_shape_and_figures(client: httpx.AsyncClient) -> None:
    who = await signup(client)
    books = await build_books(client, who)
    r = await client.get(f"{base(who)}/exports/invoices.csv", headers=who.headers)
    assert r.headers["content-type"] == "text/csv; charset=utf-8"
    assert r.headers["cache-control"] == "no-store"
    assert r.headers["content-disposition"] == (
        f'attachment; filename="invoices-{today_ist().isoformat()}.csv"'
    )
    assert r.content.startswith(b"\xef\xbb\xbf")  # UTF-8 BOM so Excel reads rupee text correctly
    rows = _rows(r)
    assert len(rows) == 5  # three issued, one void, one draft
    assert list(rows[0]) == list(exports.INVOICE_HEADER)

    inv1 = next(x for x in rows if x["issue_date"] == "2026-01-15")
    assert (inv1["taxable_inr"], inv1["cgst_inr"], inv1["sgst_inr"], inv1["igst_inr"]) == (
        "105000.00",
        "9450.00",
        "9450.00",
        "0.00",
    )
    assert inv1["total_inr"] == "123900.00"
    assert inv1["credited_inr"] == "14160.00"  # (1,000,000 + 200,000) taxable plus 18% GST
    assert inv1["outstanding_inr"] == "109740.00"
    assert inv1["payment_status"] == "partial"

    draft = next(x for x in rows if x["status"] == "draft")
    assert draft["number"] == "" and draft["payment_status"] == "" and draft["credited_inr"] == ""
    void = next(x for x in rows if x["status"] == "void")
    assert void["void_reason"] == "Entered twice"

    only = await client.get(
        f"{base(who)}/exports/invoices.csv",
        headers=who.headers,
        params={"status": "issued", "client_id": books.client_b},
    )
    assert [x["issue_date"] for x in _rows(only)] == ["2026-02-20"]
    window = await client.get(
        f"{base(who)}/exports/invoices.csv",
        headers=who.headers,
        params={"issued_from": "2026-02-01", "issued_to": "2026-02-28"},
    )
    assert sorted(x["issue_date"] for x in _rows(window)) == ["2026-02-10", "2026-02-20"]


async def test_cells_that_start_like_formulas_are_neutralized(client: httpx.AsyncClient) -> None:
    who = await signup(client)
    names = ['=HYPERLINK("http://x")', "+1-555", "-2+3", "@cmd", "Plain Name"]
    for n in names:
        await create_client(client, who, name=n, email="=evil@example.com")
    rows = _rows(await client.get(f"{base(who)}/exports/clients.csv", headers=who.headers))
    got = {x["name"] for x in rows}
    assert got == {"'" + n if n[0] in "=+-@" else n for n in names}
    assert all(x["email"] == "'=evil@example.com" for x in rows)


async def test_a_large_export_streams_every_row_once_across_partitions(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(exports, "PARTITION", 2)
    who = await signup(client)
    for i in range(7):
        await create_client(client, who, name=f"Studio {i:02d}")
    rows = _rows(await client.get(f"{base(who)}/exports/clients.csv", headers=who.headers))
    assert [x["name"] for x in rows] == [f"Studio {i:02d}" for i in range(7)]


async def test_payment_export_splits_cash_tds_and_unallocated(client: httpx.AsyncClient) -> None:
    who = await signup(client)
    books = await build_books(client, who)
    await create_payment(
        client,
        who,
        books.client_b,
        amount_paise=1_000_000,
        allocations=[{"invoice_id": books.inv3, "cash_paise": 700_000, "tds_paise": 100_000}],
        reference="UTR=1",
    )
    rows = _rows(await client.get(f"{base(who)}/exports/payments.csv", headers=who.headers))
    assert len(rows) == 1
    p = rows[0]
    assert (p["amount_inr"], p["allocated_cash_inr"], p["tds_inr"]) == (
        "10000.00",
        "7000.00",
        "1000.00",
    )
    assert p["unallocated_inr"] == "3000.00"
    assert p["reference"] == "UTR=1"  # a formula character in the middle is harmless
    assert list(p) == list(exports.PAYMENT_HEADER)


async def test_client_export_can_be_filtered_by_status(client: httpx.AsyncClient) -> None:
    who = await signup(client)
    await create_client(client, who, name="Keep Me")
    gone = await create_client(client, who, name="Archive Me")
    r = await client.post(f"{base(who)}/clients/{gone}/archive", headers=who.headers)
    assert r.status_code in (200, 204), r.text
    active = _rows(
        await client.get(
            f"{base(who)}/exports/clients.csv", headers=who.headers, params={"status": "active"}
        )
    )
    assert [x["name"] for x in active] == ["Keep Me"]


async def test_exports_contain_only_the_callers_organization(client: httpx.AsyncClient) -> None:
    a, b = await signup(client), await signup(client)
    await build_books(client, a)
    await create_client(client, b, name="Only B")
    for kind in ("invoices", "payments", "clients"):
        r = await client.get(f"{base(b)}/exports/{kind}.csv", headers=b.headers)
        assert r.status_code == 200
        assert "Client " not in r.text.replace("Only B", ""), kind
    assert [
        x["name"]
        for x in _rows(await client.get(f"{base(b)}/exports/clients.csv", headers=b.headers))
    ] == ["Only B"]


async def test_exports_need_the_export_permission(client: httpx.AsyncClient) -> None:
    owner = await signup(client)
    for role, allowed in (
        ("finance", True),
        ("admin", True),
        ("project_manager", False),
        ("viewer", False),
    ):
        who = await add_member(client, owner, role)
        for kind in ("invoices", "payments", "clients"):
            r = await client.get(f"{base(owner)}/exports/{kind}.csv", headers=who.headers)
            assert (r.status_code == 200) is allowed, (role, kind, r.status_code)
