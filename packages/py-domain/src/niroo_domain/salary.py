from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum

from niroo_domain.text import format_toman_range

MIN_SAMPLE = 15
WINDOW_DAYS = 90
ROUND_TO_RIAL = 5_000_000


class Scope(StrEnum):
    CITY = "city"
    PROVINCE = "province"


class Source(StrEnum):
    RESANA_ADS = "resana_ads"
    NIROO_ADS = "niroo_ads"
    SHAFAF = "shafaf"


@dataclass(frozen=True, slots=True)
class ComparableAd:
    city: str
    province: str | None
    min_rial: int | None
    max_rial: int | None
    posted_on: date

    @property
    def midpoint(self) -> float | None:
        values = [v for v in (self.min_rial, self.max_rial) if v]
        return sum(values) / len(values) if values else None


@dataclass(frozen=True, slots=True)
class SalarySuggestion:
    sufficient: bool
    min_rial: int | None
    max_rial: int | None
    scope: Scope | None
    place: str
    sample_size: int
    source: Source = Source.RESANA_ADS
    window_days: int = WINDOW_DAYS

    def text(self, role_title: str) -> str:
        if not self.sufficient or self.min_rial is None or self.max_rial is None:
            return (
                f"We don't have enough data for “{role_title}” in {self.place} "
                f"(fewer than {MIN_SAMPLE} similar ads in the last {self.window_days} days), "
                "so please tell me the pay yourself."
            )
        where = (
            self.place
            if self.scope is Scope.CITY
            else f"{self.place} province (there wasn't enough data for the city)"
        )
        return (
            f"Similar ads in {where} over the last {self.window_days} days offered "
            f"{format_toman_range(self.min_rial, self.max_rial)} "
            f"(based on {self.sample_size} ads)."
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "sufficient": self.sufficient,
            "min": self.min_rial,
            "max": self.max_rial,
            "currency": "IRR",
            "period": "monthly",
            "source": self.source.value,
            "scope": self.scope.value if self.scope else None,
            "place": self.place,
            "window_days": self.window_days,
            "sample_size": self.sample_size,
        }


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    if not ordered:
        raise ValueError("no values")
    position = (len(ordered) - 1) * fraction
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def _round(value: float) -> int:
    return int(round(value / ROUND_TO_RIAL) * ROUND_TO_RIAL)


def suggest(
    ads: list[ComparableAd],
    *,
    city: str,
    province: str | None,
    today: date,
    source: Source = Source.RESANA_ADS,
) -> SalarySuggestion:
    since = today - timedelta(days=WINDOW_DAYS)
    recent = [a for a in ads if a.posted_on >= since and a.midpoint is not None]
    in_city = [a for a in recent if a.city == city]
    candidates: list[tuple[Scope, str, list[ComparableAd]]] = [(Scope.CITY, city, in_city)]
    if province:
        candidates.append((Scope.PROVINCE, province, [a for a in recent if a.province == province]))
    for scope, place, sample in candidates:
        if len(sample) >= MIN_SAMPLE:
            mids = [a.midpoint for a in sample if a.midpoint is not None]
            low, high = _round(percentile(mids, 0.25)), _round(percentile(mids, 0.75))
            if high <= low:
                high = low + ROUND_TO_RIAL
            return SalarySuggestion(True, low, high, scope, place, len(sample), source)
    best = max(candidates, key=lambda c: len(c[2]))
    return SalarySuggestion(False, None, None, None, city, len(best[2]), source)
