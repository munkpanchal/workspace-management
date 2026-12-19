from datetime import date

import pytest

from app.domain.receivables import (
    aging_bucket,
    days_overdue,
    outstanding,
    payment_status,
    suggested_tds,
)


@pytest.mark.parametrize(
    ("total", "credited", "cash", "tds", "owed", "status"),
    [
        (118000, 0, 0, 0, 118000, "unpaid"),
        (118000, 0, 50000, 0, 68000, "partial"),
        (118000, 0, 106200, 11800, 0, "paid"),  # 10% TDS on 100000 taxable, rest in cash
        (118000, 118000, 0, 0, 0, "paid"),  # fully credited
        (118000, 18000, 0, 0, 100000, "partial"),  # a credit alone makes it partial
        (118000, 0, 0, 1, 117999, "partial"),
    ],
)
def test_outstanding_and_status(
    total: int, credited: int, cash: int, tds: int, owed: int, status: str
) -> None:
    assert outstanding(total, credited, cash, tds) == owed
    assert payment_status(total, credited, cash, tds) == status


@pytest.mark.parametrize(
    ("days", "bucket"),
    [
        (-5, "current"),
        (0, "current"),
        (1, "d1_30"),
        (30, "d1_30"),
        (31, "d31_60"),
        (60, "d31_60"),
        (61, "d61_90"),
        (90, "d61_90"),
        (91, "d90_plus"),
        (400, "d90_plus"),
    ],
)
def test_aging_buckets_at_every_boundary(days: int, bucket: str) -> None:
    assert aging_bucket(days) == bucket


def test_days_overdue() -> None:
    due, today = date(2026, 4, 30), date(2026, 5, 10)
    assert days_overdue(due, today, 100) == 10
    assert days_overdue(due, due, 100) == 0
    assert days_overdue(today, due, 100) == 0  # not yet due
    assert days_overdue(due, today, 0) == 0  # nothing owed, nothing overdue


@pytest.mark.parametrize(
    ("taxable", "rate", "tds"),
    [
        (100000, 1000, 10000),
        (25003, 1000, 2500),
        (25005, 1000, 2501),
        (101, 200, 2),
        (50, 100, 1),
        (0, 1000, 0),
        (100000, 0, 0),
    ],
)
def test_suggested_tds_is_on_the_taxable_value(taxable: int, rate: int, tds: int) -> None:
    assert suggested_tds(taxable, rate) == tds
