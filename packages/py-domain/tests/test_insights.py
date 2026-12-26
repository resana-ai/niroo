from datetime import date

import pytest

from niroo_domain import insights


@pytest.mark.parametrize(
    ("days", "count", "first"),
    [(30, 30, date(2026, 9, 23)), (90, 13, date(2026, 7, 24)), (365, 13, date(2025, 10, 24))],
)
def test_periods_end_today_in_equal_buckets(days: int, count: int, first: date) -> None:
    starts = insights.buckets(date(2026, 10, 22), days)
    assert len(starts) == count
    assert starts[0] == first
    size = insights.PERIODS[days][0]
    assert (date(2026, 10, 22) - starts[-1]).days == size - 1


def test_days_fall_in_the_bucket_that_started_on_or_before_them() -> None:
    starts = insights.buckets(date(2026, 10, 22), 90)
    assert insights.bucket_index(starts, starts[0]) == 0
    assert insights.bucket_index(starts, date(2026, 10, 22)) == 12
    assert insights.bucket_index(starts, starts[3]) == 3
    assert insights.bucket_index(starts, date(2026, 1, 1)) is None
    assert insights.bucket_index([], date(2026, 1, 1)) is None


def test_medians_and_rates_handle_empty_input() -> None:
    assert insights.median([]) is None
    assert insights.median([5.0, 1.0, 3.0]) == 3.0
    assert insights.median([1.0, 2.0]) == 1.5
    assert insights.rate(1, 0) is None
    assert insights.rate(1, 3) == 0.333
