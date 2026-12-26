from datetime import UTC, date, datetime, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from niroo_domain import jalali


@pytest.mark.parametrize(
    ("gregorian", "expected"),
    [
        (date(2026, 10, 2), (1405, 7, 10)),
        (date(2026, 3, 21), (1405, 1, 1)),
        (date(2025, 3, 20), (1403, 12, 30)),
        (date(2000, 1, 1), (1378, 10, 11)),
        (date(2026, 9, 22), (1405, 6, 31)),
    ],
)
def test_gregorian_to_jalali(gregorian: date, expected: tuple[int, int, int]) -> None:
    j = jalali.gregorian_to_jalali(gregorian)
    assert (j.year, j.month, j.day) == expected


@given(st.dates(min_value=date(1950, 1, 1), max_value=date(2100, 12, 31)))
def test_round_trip(value: date) -> None:
    j = jalali.gregorian_to_jalali(value)
    assert jalali.jalali_to_gregorian(j.year, j.month, j.day) == value


@given(st.dates(min_value=date(1990, 1, 1), max_value=date(2090, 1, 1)))
def test_consecutive_days_are_consecutive(value: date) -> None:
    a = jalali.gregorian_to_jalali(value)
    b = jalali.gregorian_to_jalali(value + timedelta(days=1))
    assert b > a


def test_weekdays() -> None:
    assert jalali.fa_weekday(date(2026, 10, 10)) == 0
    assert jalali.fa_weekday(date(2026, 10, 9)) == jalali.FRIDAY
    assert jalali.next_weekday(date(2026, 10, 8), 0) == date(2026, 10, 10)
    assert jalali.next_weekday(date(2026, 10, 10), 0) == date(2026, 10, 17)
    assert jalali.next_weekday(date(2026, 10, 10), 0, include_today=True) == date(2026, 10, 10)


def test_formatting() -> None:
    moment = datetime(2026, 10, 10, 13, 0, tzinfo=UTC)
    assert jalali.format_datetime(moment) == "Saturday, 10 October at 16:30"
    assert jalali.format_datetime(moment, year=True) == "Saturday, 10 October 2026 at 16:30"
    assert jalali.format_date(date(2026, 10, 10), year=True) == "Saturday, 10 October 2026"
    assert jalali.format_date(date(2026, 10, 10), weekday=False) == "10 October"
    assert str(jalali.JalaliDate(1405, 7, 1)) == "1405/07/01"
    assert jalali.format_time(moment) == "13:00"


def test_naive_datetimes_are_rejected() -> None:
    with pytest.raises(ValueError, match="naive"):
        jalali.to_local(datetime(2026, 1, 1))


def test_holidays() -> None:
    calendar = jalali.default_holidays(date(2026, 10, 1))
    assert calendar.is_off(date(2027, 3, 21))
    assert calendar.is_off(date(2026, 10, 9))
    assert not calendar.is_off(date(2026, 10, 10))
    extra = jalali.HolidayCalendar.with_solar_defaults(
        range(1405, 1406), frozenset({date(2026, 10, 11)})
    )
    assert extra.is_off(date(2026, 10, 11))
    assert jalali.local_midnight(date(2026, 10, 10)).utcoffset() == timedelta(hours=3, minutes=30)
