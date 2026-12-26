from datetime import date, timedelta

import pytest

from app.aging import aging_bucket, days_overdue

TODAY = date(2026, 12, 26)


@pytest.mark.parametrize(
    "days, bucket",
    [
        (0, "not_due"),
        (1, "1-30"),
        (30, "1-30"),
        (31, "31-60"),
        (60, "31-60"),
        (61, "61-90"),
        (90, "61-90"),
        (91, "90+"),
    ],
)
def test_boundaries(days, bucket):
    due = TODAY - timedelta(days=days)
    assert days_overdue(due, TODAY) == days
    assert aging_bucket(days) == bucket


def test_future_due_date_is_not_overdue():
    assert days_overdue(TODAY + timedelta(days=5), TODAY) == 0
