from bisect import bisect_right
from collections.abc import Iterable
from datetime import date, timedelta
from statistics import median as _median

PERIODS: dict[int, tuple[int, int]] = {30: (1, 30), 90: (7, 13), 365: (28, 13)}


def buckets(today: date, days: int) -> list[date]:
    size, count = PERIODS[days]
    first = today - timedelta(days=size * count - 1)
    return [first + timedelta(days=size * index) for index in range(count)]


def bucket_index(starts: list[date], day: date) -> int | None:
    if not starts or day < starts[0]:
        return None
    return bisect_right(starts, day) - 1


def median(values: Iterable[float]) -> float | None:
    found = sorted(values)
    return round(_median(found), 1) if found else None


def rate(part: int, whole: int) -> float | None:
    return round(part / whole, 3) if whole else None
