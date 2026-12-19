"""Retainer billing periods as pure functions: no clock, no I/O."""

from datetime import date

BACKFILL_CAP = 3


def month_start(d: date) -> date:
    return d.replace(day=1)


def next_month(d: date) -> date:
    return date(d.year + (d.month == 12), d.month % 12 + 1, 1)


def eligible_periods(start: date, end: date | None, billing_day: int, today: date) -> list[date]:
    """First days of the months that may be billed today, oldest first.

    A month counts when it lies between the start and end months (inclusive) and today is on or
    after the billing day of that month. billing_day is 1 to 28, so every month has that day.
    """
    out: list[date] = []
    period = month_start(start)
    last = month_start(end) if end else None
    while period <= month_start(today) and (last is None or period <= last):
        if today >= period.replace(day=billing_day):
            out.append(period)
        period = next_month(period)
    return out


def plan_backfill(
    eligible: list[date], taken: set[date], cap: int = BACKFILL_CAP
) -> tuple[list[date], list[date]]:
    """Split the unbilled months into (to create, missed). Oldest first.

    Only the newest `cap` eligible months may be drafted, whether or not they are already billed.
    The window must not shrink as months get billed: otherwise each run would see a smaller
    backlog and draft the next older month, and the cap would never hold. Older unbilled months
    are only listed, because silently drafting a year of invoices after an outage would be worse
    than asking.
    """
    window = eligible[-cap:] if cap > 0 else []
    in_window = set(window)
    return (
        [p for p in window if p not in taken],
        [p for p in eligible if p not in in_window and p not in taken],
    )


def period_label(period: date) -> str:
    return period.strftime("%B %Y")


def line_description(title: str, period: date) -> str:
    # The spec's "{title} - {Month YYYY}", with a plain hyphen.
    return f"{title} - {period_label(period)}"
