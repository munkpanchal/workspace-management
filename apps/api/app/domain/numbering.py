"""Financial year and document numbers. The year runs April to March and is not configurable."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
GST_NUMBER_MAX_LEN = 16


def today_ist() -> date:
    return datetime.now(IST).date()


def fy_start_year(d: date) -> int:
    return d.year if d.month >= 4 else d.year - 1


def fy_label(d: date) -> str:
    start = fy_start_year(d)
    return f"{start}-{(start + 1) % 100:02d}"


def fy_short(d: date) -> str:
    start = fy_start_year(d)
    return f"{start % 100:02d}-{(start + 1) % 100:02d}"


def _check(number: str) -> str:
    if len(number) > GST_NUMBER_MAX_LEN:
        # The counter outgrew its zero-padded width; a longer number would break the GST limit.
        raise ValueError(f"document number {number!r} exceeds {GST_NUMBER_MAX_LEN} characters")
    return number


def invoice_number(prefix: str, issue_date: date, seq: int) -> str:
    return _check(f"{prefix}/{fy_short(issue_date)}/{seq:05d}")


def credit_note_number(prefix: str, issue_date: date, seq: int) -> str:
    return _check(f"C{prefix}/{fy_short(issue_date)}/{seq:04d}")
