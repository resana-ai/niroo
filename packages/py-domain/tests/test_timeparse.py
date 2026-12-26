from datetime import date

import pytest

from niroo_domain import timeparse
from niroo_domain.timeparse import TimeRange, WeeklySlot

THURSDAY = date(2026, 10, 8)


@pytest.mark.parametrize(
    ("phrase", "expected"),
    [
        ("۴ تا ۷", [TimeRange(16 * 60, 19 * 60)]),
        ("از ۹ صبح تا ۵ عصر", [TimeRange(9 * 60, 17 * 60)]),
        ("۱۰ تا ۱۲ صبح", [TimeRange(10 * 60, 12 * 60)]),
        ("۸ تا ۱۲", [TimeRange(8 * 60, 12 * 60)]),
        ("۱۶:۳۰ تا ۲۰", [TimeRange(16 * 60 + 30, 20 * 60)]),
        ("11 تا 3", [TimeRange(11 * 60, 15 * 60)]),
        ("چهار تا هفت", [TimeRange(16 * 60, 19 * 60)]),
        ("عصرها", [TimeRange(16 * 60, 20 * 60)]),
        ("۶ تا ۱۰ شب", [TimeRange(18 * 60, 22 * 60)]),
        ("ساعت ۱ تا ۳ ظهر", [TimeRange(13 * 60, 15 * 60)]),
    ],
)
def test_time_ranges(phrase: str, expected: list[TimeRange]) -> None:
    assert timeparse.parse_time_ranges(phrase) == expected


def test_time_ranges_without_part_of_day() -> None:
    assert timeparse.parse_time_ranges("شیفت عصر", part_of_day=False) == []
    assert timeparse.parse_time_ranges("هیچی") == []


def test_labels() -> None:
    assert TimeRange(16 * 60, 19 * 60).label == "16:00–19:00"
    assert WeeklySlot(0, "16:00", "19:00").label == "Saturday 16:00–19:00"
    assert timeparse.parse_hhmm("7") == 420


@pytest.mark.parametrize(
    ("phrase", "days"),
    [
        ("شنبه و یکشنبه", [0, 1]),
        ("سه‌شنبه", [3]),
        ("سه شنبه ها", [3]),
        ("شنبه تا چهارشنبه", [0, 1, 2, 3, 4]),
        ("پنجشنبه تا یکشنبه", [5, 6, 0, 1]),
        ("روزهای زوج", [0, 2, 4]),
        ("روزهای فرد", [1, 3, 5]),
        ("هر روز", [0, 1, 2, 3, 4, 5]),
        ("آخر هفته", [5]),
        ("وسط هفته", [2, 3]),
        ("یکشنبه و یکشنبه", [1]),
        ("Saturday and Sunday", [0, 1]),
        ("Tuesdays", [3]),
        ("Saturday to Wednesday", [0, 1, 2, 3, 4]),
        ("every day", [0, 1, 2, 3, 4, 5]),
    ],
)
def test_days(phrase: str, days: list[int]) -> None:
    assert timeparse.parse_days(phrase) == days


def test_availability_from_the_story() -> None:
    result = timeparse.parse_availability("شنبه و یکشنبه ۴ تا ۷", THURSDAY)
    assert result.weekly_slots == [WeeklySlot(0, "16:00", "19:00"), WeeklySlot(1, "16:00", "19:00")]
    assert result.exceptions == []
    assert not result.empty


def test_availability_with_this_week_exception() -> None:
    result = timeparse.parse_availability(
        "شنبه و یکشنبه ۴ تا ۷، این پنجشنبه نیستم", date(2026, 10, 3)
    )
    assert result.exceptions == [date(2026, 10, 8)]
    assert result.summary() == (
        "Saturday 16:00–19:00; Sunday 16:00–19:00; except Thursday, 8 October"
    )
    english = timeparse.parse_availability(
        "Saturday and Sunday 4 to 7 pm, but not this Thursday", date(2026, 10, 3)
    )
    assert english.exceptions == [date(2026, 10, 8)]
    assert english.summary() == result.summary()


def test_availability_removes_weekly_day() -> None:
    result = timeparse.parse_availability("هر روز ۵ تا ۸ ولی پنجشنبه ها نیستم", THURSDAY)
    assert {s.weekday for s in result.weekly_slots} == {0, 1, 2, 3, 4}


def test_availability_days_then_time_in_next_clause() -> None:
    result = timeparse.parse_availability("دوشنبه و سه‌شنبه، از ۱۰ تا ۱۲ صبح", THURSDAY)
    assert result.weekly_slots == [WeeklySlot(2, "10:00", "12:00"), WeeklySlot(3, "10:00", "12:00")]


def test_availability_time_only_defaults_to_workdays() -> None:
    result = timeparse.parse_availability("۱۰ تا ۱۱", THURSDAY)
    assert {s.weekday for s in result.weekly_slots} == {0, 1, 2, 3, 4, 5}


def test_availability_relative_exception() -> None:
    result = timeparse.parse_availability("شنبه ۴ تا ۶، فردا نیستم", THURSDAY)
    assert result.exceptions == [date(2026, 10, 9)]


def test_empty_availability() -> None:
    result = timeparse.parse_availability("نمی‌دونم", THURSDAY)
    assert result.empty
    assert result.summary() == ""


@pytest.mark.parametrize(
    ("phrase", "expected"),
    [
        ("فردا", date(2026, 10, 9)),
        ("پس‌فردا", date(2026, 10, 10)),
        ("امروز", THURSDAY),
        ("شنبه بعد", date(2026, 10, 10)),
        ("این پنجشنبه", THURSDAY),
        ("سلام", None),
    ],
)
def test_relative_dates(phrase: str, expected: date | None) -> None:
    assert timeparse.parse_relative_date(phrase, THURSDAY) == expected


def test_when() -> None:
    when = timeparse.parse_when("پس‌فردا عصر", THURSDAY)
    assert when is not None
    assert when.day == date(2026, 10, 10)
    assert when.window == TimeRange(16 * 60, 20 * 60)
    at = timeparse.parse_when("شنبه ساعت ۵", THURSDAY)
    assert at is not None
    assert at.window == TimeRange(17 * 60, 17 * 60)
    bare = timeparse.parse_when("یکشنبه", THURSDAY)
    assert bare is not None
    assert bare.window is None
    assert bare.day == date(2026, 10, 11)
    assert timeparse.parse_when("شنبه و یکشنبه", THURSDAY) is None


@pytest.mark.parametrize(
    ("phrase", "slots"),
    [
        (
            "Sunday 2 pm to 4 pm and Monday 10 am to noon",
            {(1, "14:00", "16:00"), (2, "10:00", "12:00")},
        ),
        ("I can do interviews on Saturday between 3 and 5 pm", {(0, "15:00", "17:00")}),
        ("Fridays are off, but Saturday 10 am to 2 pm works", {(0, "10:00", "14:00")}),
        ("every day but Fridays 9 to 5", {(d, "09:00", "17:00") for d in range(6)}),
    ],
)
def test_english_clauses_and_contrasts(phrase: str, slots: set[tuple[int, str, str]]) -> None:
    result = timeparse.parse_availability(phrase, date(2026, 10, 10))
    assert {(s.weekday, s.start, s.end) for s in result.weekly_slots} == slots
