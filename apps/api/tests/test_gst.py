from datetime import date
from decimal import Decimal

import pytest

from app.domain.gst import (
    Gst,
    gst_split,
    is_intra_state,
    line_amounts,
    line_taxable,
    round_paise,
    sum_lines,
)
from app.domain.numbering import (
    credit_note_number,
    fy_label,
    fy_short,
    invoice_number,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("0.4999", 0),
        ("0.5", 1),
        ("1.5", 2),
        ("2.5", 3),  # half goes up, not to even
        ("0.49", 0),
        ("99.5", 100),
        ("1000", 1000),
    ],
)
def test_round_half_up(value: str, expected: int) -> None:
    assert round_paise(Decimal(value)) == expected


@pytest.mark.parametrize(
    ("qty", "price", "expected"),
    [
        ("1", 150000, 150000),
        ("2.5", 10001, 25003),  # 25002.5 rounds up
        ("0.333", 100, 33),  # 33.3
        ("0.335", 100, 34),  # 33.5 exactly
        ("1.001", 999, 1000),  # 999.999
        ("12", 0, 0),
    ],
)
def test_line_taxable(qty: str, price: int, expected: int) -> None:
    assert line_taxable(Decimal(qty), price) == expected


@pytest.mark.parametrize("rate", [0, 500, 1200, 1800])
@pytest.mark.parametrize("taxable", [0, 1, 3, 99, 100, 101, 12345, 999999, 10_000_001])
def test_split_matches_exact_rational_rounding(taxable: int, rate: int) -> None:
    intra = gst_split(taxable, rate, intra=True)
    inter = gst_split(taxable, rate, intra=False)
    # Independent integer implementation of round-half-up(taxable * rate / d).
    half_exact = (2 * taxable * rate + 20000) // 40000
    full_exact = (2 * taxable * rate + 10000) // 20000
    assert intra == Gst(cgst_paise=half_exact, sgst_paise=half_exact)
    assert inter == Gst(igst_paise=full_exact)
    assert intra.igst_paise == 0 and inter.cgst_paise == inter.sgst_paise == 0


@pytest.mark.parametrize(
    ("taxable", "rate", "cgst", "igst"),
    [
        (100000, 1800, 9000, 18000),
        (101, 1800, 9, 18),  # 9.09 -> 9 each side; IGST 18.18 -> 18
        (50, 1800, 5, 9),  # 4.5 -> 5 each side (a half paise rounds up); IGST 9
        (1, 1800, 0, 0),
        (3, 500, 0, 0),  # 0.075 -> 0
        (10, 500, 0, 1),  # intra 0.25 -> 0; inter 0.5 -> 1
        (10000, 0, 0, 0),
        (12345, 1200, 741, 1481),  # 740.7 -> 741; 1481.4 -> 1481
    ],
)
def test_split_known_values(taxable: int, rate: int, cgst: int, igst: int) -> None:
    assert gst_split(taxable, rate, intra=True).cgst_paise == cgst
    assert gst_split(taxable, rate, intra=True).sgst_paise == cgst
    assert gst_split(taxable, rate, intra=False).igst_paise == igst


def test_cgst_and_sgst_are_always_equal_even_when_the_sum_differs_from_igst() -> None:
    # Two rounded halves (9 + 9) can differ from one rounded whole; that is expected and legal.
    intra = gst_split(101, 1800, intra=True)
    assert intra.cgst_paise == intra.sgst_paise
    assert intra.total_paise == 18


def test_invoice_total_is_the_sum_of_lines_with_no_roundoff() -> None:
    lines = [
        line_amounts(Decimal("1"), 101, 1800, intra=True),
        line_amounts(Decimal("1"), 101, 1800, intra=True),
        line_amounts(Decimal("2.5"), 10001, 500, intra=True),
    ]
    t = sum_lines(lines)
    assert t.subtotal_paise == 101 + 101 + 25003
    assert t.cgst_paise == 9 + 9 + 625  # 25003*500/20000 = 625.075
    assert t.sgst_paise == t.cgst_paise
    assert t.igst_paise == 0
    assert t.total_paise == t.subtotal_paise + t.cgst_paise + t.sgst_paise


def test_tax_mode() -> None:
    assert is_intra_state("27", "27")
    assert not is_intra_state("27", "29")


@pytest.mark.parametrize(
    ("d", "label", "short"),
    [
        (date(2026, 3, 31), "2025-26", "25-26"),
        (date(2026, 4, 1), "2026-27", "26-27"),
        (date(2026, 12, 31), "2026-27", "26-27"),
        (date(2027, 1, 1), "2026-27", "26-27"),
        (date(2099, 4, 1), "2099-00", "99-00"),
        (date(2000, 1, 1), "1999-00", "99-00"),
    ],
)
def test_financial_year(d: date, label: str, short: str) -> None:
    assert (fy_label(d), fy_short(d)) == (label, short)


def test_numbers_fit_the_gst_limit() -> None:
    assert invoice_number("DSG", date(2026, 5, 1), 1) == "DSG/26-27/00001"
    assert credit_note_number("DSG", date(2026, 5, 1), 1) == "CDSG/26-27/0001"
    assert len(invoice_number("ABCD", date(2026, 5, 1), 99999)) == 16
    assert len(credit_note_number("ABCD", date(2026, 5, 1), 9999)) == 16
    with pytest.raises(ValueError, match="exceeds"):
        invoice_number("ABCD", date(2026, 5, 1), 100000)
    with pytest.raises(ValueError, match="exceeds"):
        credit_note_number("ABCD", date(2026, 5, 1), 10000)
