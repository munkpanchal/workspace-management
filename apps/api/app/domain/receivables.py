"""Outstanding balance, payment status, aging and TDS suggestions as pure functions."""

from datetime import date
from decimal import Decimal
from typing import Literal

from app.domain.gst import round_paise

PaymentStatus = Literal["unpaid", "partial", "paid"]
Bucket = Literal["current", "d1_30", "d31_60", "d61_90", "d90_plus"]
BUCKETS: tuple[Bucket, ...] = ("current", "d1_30", "d31_60", "d61_90", "d90_plus")


def outstanding(total: int, credited: int, cash: int, tds: int) -> int:
    return total - credited - cash - tds


def payment_status(total: int, credited: int, cash: int, tds: int) -> PaymentStatus:
    """Fully credited counts as paid: nothing remains to collect."""
    if outstanding(total, credited, cash, tds) <= 0:
        return "paid"
    return "partial" if credited + cash + tds > 0 else "unpaid"


def days_overdue(due: date, today: date, outstanding_paise: int) -> int:
    """Whole days past the due date; zero on the due date itself and once nothing is owed."""
    if outstanding_paise <= 0:
        return 0
    return max(0, (today - due).days)


def aging_bucket(overdue_days: int) -> Bucket:
    if overdue_days <= 0:
        return "current"
    if overdue_days <= 30:
        return "d1_30"
    if overdue_days <= 60:
        return "d31_60"
    if overdue_days <= 90:
        return "d61_90"
    return "d90_plus"


def suggested_tds(taxable_paise: int, rate_bps: int) -> int:
    """TDS is on the taxable value, never on GST: round half up of taxable x rate / 10000."""
    return round_paise(Decimal(taxable_paise) * rate_bps / 10000)
