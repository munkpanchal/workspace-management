from datetime import date

import pytest

from app.domain.retainers import eligible_periods, line_description, plan_backfill

D = date


@pytest.mark.parametrize(
    ("start", "end", "day", "today", "expected"),
    [
        # Before the billing day of the first month: nothing yet.
        (D(2026, 4, 1), None, 5, D(2026, 4, 4), []),
        (D(2026, 4, 1), None, 5, D(2026, 4, 5), [D(2026, 4, 1)]),
        (D(2026, 4, 17), None, 5, D(2026, 4, 30), [D(2026, 4, 1)]),  # start month counts whole
        (D(2026, 4, 1), None, 28, D(2026, 6, 27), [D(2026, 4, 1), D(2026, 5, 1)]),
        (D(2026, 4, 1), None, 28, D(2026, 6, 28), [D(2026, 4, 1), D(2026, 5, 1), D(2026, 6, 1)]),
        # End month is inclusive, later months are not eligible.
        (D(2026, 4, 1), D(2026, 5, 10), 1, D(2026, 9, 1), [D(2026, 4, 1), D(2026, 5, 1)]),
        # Starts in the future.
        (D(2026, 8, 1), None, 1, D(2026, 7, 31), []),
        # Year boundary.
        (
            D(2025, 11, 1),
            None,
            1,
            D(2026, 2, 1),
            [D(2025, 11, 1), D(2025, 12, 1), D(2026, 1, 1), D(2026, 2, 1)],
        ),
        # February with the largest billing day.
        (D(2026, 2, 1), None, 28, D(2026, 2, 28), [D(2026, 2, 1)]),
        (D(2026, 2, 1), None, 28, D(2026, 2, 27), []),
        (D(2024, 2, 1), D(2024, 2, 1), 28, D(2024, 3, 1), [D(2024, 2, 1)]),  # leap year
    ],
)
def test_eligible_periods(
    start: date, end: date | None, day: int, today: date, expected: list[date]
) -> None:
    assert eligible_periods(start, end, day, today) == expected


def test_plan_backfill_creates_the_newest_three_and_lists_the_rest() -> None:
    months = [D(2026, m, 1) for m in range(1, 8)]
    create, missed = plan_backfill(months, set())
    assert create == months[-3:] and missed == months[:-3]
    assert plan_backfill(months[:3], set()) == (months[:3], [])
    assert plan_backfill([], set()) == ([], [])
    assert plan_backfill(months, set(), cap=0) == ([], months)


def test_the_backfill_window_does_not_shrink_as_months_are_billed() -> None:
    """The bug this guards: billing the newest 3 must not make the next run draft the 4th."""
    months = [D(2026, m, 1) for m in range(1, 8)]
    billed = set(months[-3:])
    assert plan_backfill(months, billed) == ([], months[:-3])
    # A gap inside the window is still filled, an older one is still only listed.
    assert plan_backfill(months, billed - {months[-2]}) == ([months[-2]], months[:-3])
    # Months already billed or skipped never come back as missed.
    assert plan_backfill(months, set(months[:2]) | billed) == ([], months[2:-3])


def test_line_description() -> None:
    assert line_description("SEO retainer", D(2026, 4, 1)) == "SEO retainer - April 2026"
