import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from itertools import pairwise

from niroo_domain.jalali import WEEKDAYS, WORKDAYS, fa_weekday, format_date, next_weekday
from niroo_domain.text import find_numbers, loose

_ENGLISH: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(pattern), replacement)
    for pattern, replacement in (
        (
            r"\b(?:but\s+not|except(?:\s+for)?|not)\s+(?:on\s+)?this\s+((?:sat|sun|mon|tue|wed|thu|fri)[a-z]*)\b",
            r"، این \1 نیستم",
        ),
        (
            r"(?:(?<=\d)|(?<=عصر)|(?<=صبح)|(?<=ظهر)|(?<=شب)|(?<=\bnoon)|(?<=\bmidday))\s+and\s+(?=(?:on\s+)?(?:sat|sun|mon|tue|wed|thu|fri)[a-z]*\b)",
            "، ",
        ),
        (r"\b(?:12\s*)?midnight\b", "24:00"),
        (r"\bday after tomorrow\b", "پس فردا"),
        (r"\btomorrow\b", "فردا"),
        (r"\btoday\b", "امروز"),
        (r"\b(?:every ?day|daily|all week|weekdays|every weekday)\b", "هر روز"),
        (r"\bweekends?\b", "آخر هفته"),
        (r"\b(?:except(?: for)?|excluding|but not|other than|apart from)\b", "به جز"),
        (
            r"(هر روز[^,،.;]*?)\s+but\s+(?=(?:on\s+)?(?:sat|sun|mon|tue|wed|thu|fri)[a-z]*\b)",
            r"\1 به جز ",
        ),
        (r"\bsat(?:urday)?s?\b", "شنبه"),
        (r"\bsun(?:day)?s?\b", "یک شنبه"),
        (r"\bmon(?:day)?s?\b", "دو شنبه"),
        (r"\btue(?:s|sday)?s?\b", "سه شنبه"),
        (r"\bwed(?:nesday)?s?\b", "چهار شنبه"),
        (r"\bthu(?:r|rs|rsday)?s?\b", "پنج شنبه"),
        (r"\bfri(?:day)?s?\b", "جمعه"),
        (r"\b(?:in the )?mornings?\b", "صبح"),
        (r"\b(?:noon|midday)\b", "ظهر"),
        (r"\b(?:in the )?afternoons?\b", "بعد از ظهر"),
        (r"\b(?:in the )?evenings?\b", "عصر"),
        (r"\b(?:at )?nights?\b", "شب"),
        (r"\b(?:to|until|till|through|thru)\b", "تا"),
        (r"\bfrom\b", "از"),
        (
            r"\b(?:not available|unavailable|can't|cannot|can not|busy|closed|off|not free|no time)\b",
            "نیستم",
        ),
        (r"\bthis\b", "این"),
        (r"\bnext\b", "بعد"),
        (r"\bat\s+(?=\d)", "ساعت "),
        (r"\band\b", "و"),
        (r"\bbut\b", "ولی"),
    )
)
_MERIDIEM = re.compile(r"\b(\d{1,2})(?::(\d{2}))?\s*([ap])\.?\s?m\b\.?")


def _meridiem(match: re.Match[str]) -> str:
    hour, minutes, half = int(match.group(1)), match.group(2), match.group(3)
    clock = f"{hour % 12 if half == 'a' and hour == 12 else hour}" + (
        f":{minutes}" if minutes else ""
    )
    if half == "a":
        return f"{clock} صبح"
    return f"{clock} {'ظهر' if hour == 12 else 'عصر'}"


_BETWEEN = re.compile(r"\bbetween\s+(\d{1,2}(?::\d{2})?)\s*((?:[ap]\.?\s?m\b\.?)?)\s+and\s+(?=\d)")


def english(norm: str) -> str:
    out = _BETWEEN.sub(lambda m: f"{m.group(1)} {m.group(2)} to ".replace("  ", " "), norm)
    out = _MERIDIEM.sub(_meridiem, out)
    for pattern, replacement in _ENGLISH:
        out = pattern.sub(replacement, out)
    return out


_DAY_PATTERNS: tuple[tuple[str, int], ...] = (
    (r"یک ?شنبه", 1),
    (r"دو ?شنبه", 2),
    (r"سه ?شنبه", 3),
    (r"چهار ?شنبه", 4),
    (r"پنج ?شنبه", 5),
    (r"شنبه", 0),
    (r"جمعه", 6),
)
_DAY_RE = re.compile(r"(?<![\w])(" + "|".join(p for p, _ in _DAY_PATTERNS) + r")(?:ها)?(?![\w])")
_DAY_GROUPS: tuple[tuple[re.Pattern[str], tuple[int, ...]], ...] = (
    (re.compile(r"روزهای زوج|روز های زوج|زوج ها"), (0, 2, 4)),
    (re.compile(r"روزهای فرد|روز های فرد|فرد ها"), (1, 3, 5)),
    (re.compile(r"هر روز|همه روزه|همه ی روزها|کل هفته|تمام روزها|همه روز"), WORKDAYS),
    (re.compile(r"آخر هفته"), (5,)),
    (re.compile(r"وسط هفته"), (2, 3)),
)
_DAY_ALT = "|".join(p for p, _ in _DAY_PATTERNS)
_EXCEPT = re.compile(
    rf"(?<![\w])(?:به ?جز|بجز|جز|غیر از|الا|منهای|except)\s+"
    rf"((?:{_DAY_ALT})(?:ها)?(?:\s*(?:و|،|,)\s*(?:{_DAY_ALT})(?:ها)?)*)"
)
_NOON_ENDPOINT = re.compile(r"(?<!بعد از )(?<=(?:از|تا) )ظهر(?!\s*\d)")
_NEGATION = re.compile(r"نیستم|نیستیم|نمی ?تونم|نمی ?توانم|تعطیل|نمیام|نمی ?آیم|نه نیستم|وقت ندارم")
_THIS = re.compile(r"(?<![\w])(این|همین)(?![\w])")
_RANGE_SEP = re.compile(r"\s*(?:تا|الی|-|–|الا)\s*")

PART_OF_DAY: dict[str, tuple[int, int]] = {
    "صبح": (8 * 60, 12 * 60),
    "ظهر": (12 * 60, 15 * 60),
    "بعد از ظهر": (14 * 60, 17 * 60),
    "بعدازظهر": (14 * 60, 17 * 60),
    "عصر": (16 * 60, 20 * 60),
    "شب": (19 * 60, 22 * 60),
}


def _day_index(token: str) -> int:
    for pattern, index in _DAY_PATTERNS:
        if re.fullmatch(pattern, token):
            return index
    raise ValueError(token)


@dataclass(frozen=True, slots=True, order=True)
class TimeRange:
    start: int
    end: int

    @property
    def label(self) -> str:
        return f"{hhmm(self.start)}–{hhmm(self.end)}"


def hhmm(minutes: int) -> str:
    if minutes > 24 * 60:
        minutes -= 24 * 60
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def parse_hhmm(value: str) -> int:
    hours, _, minutes = value.partition(":")
    return int(hours) * 60 + int(minutes or 0)


@dataclass(frozen=True, slots=True, order=True)
class WeeklySlot:
    weekday: int
    start: str
    end: str

    @property
    def label(self) -> str:
        return f"{WEEKDAYS[self.weekday]} {self.start}–{self.end}"


@dataclass(slots=True)
class Availability:
    weekly_slots: list[WeeklySlot] = field(default_factory=list)
    exceptions: list[date] = field(default_factory=list)

    @property
    def empty(self) -> bool:
        return not self.weekly_slots

    def summary(self) -> str:
        parts = [s.label for s in sorted(self.weekly_slots)]
        if self.exceptions:
            parts.append("except " + ", ".join(format_date(d) for d in sorted(self.exceptions)))
        return "; ".join(parts)


_TIME_TOKEN = re.compile(r"(\d{1,2})(?::(\d{2}))?")


def _part_qualifier(text: str) -> str | None:
    for word in ("بعد از ظهر", "بعدازظهر", "صبح", "ظهر", "عصر", "شب"):
        if word in text:
            return word
    return None


def _to_minutes(hour: float, qualifier: str | None, *, pm_default: bool) -> int:
    whole = int(hour)
    minutes = round((hour - whole) * 60)
    if (
        (qualifier in {"عصر", "شب", "بعد از ظهر", "بعدازظهر"} and whole < 12)
        or (qualifier == "ظهر" and whole < 6)
        or (qualifier is None and pm_default and whole <= 7)
    ):
        whole += 12
    return min(whole * 60 + minutes, 24 * 60)


def _digitize(norm: str) -> str:
    out = norm
    for match in sorted(find_numbers(norm), key=lambda m: m.start, reverse=True):
        spelled = norm[match.start : match.end]
        if re.fullmatch(r"[\d.:/\s]+", spelled) or re.match(r"\s*شنبه", norm[match.end :]):
            continue
        if match.value <= 24 and match.value == int(match.value):
            out = out[: match.start] + str(int(match.value)) + out[match.end :]
    return out


def parse_time_ranges(text: str, *, part_of_day: bool = True) -> list[TimeRange]:
    norm = _digitize(english(loose(text)))
    norm = re.sub(r"(?<![\w])ساعت\s+(?=\d)", "", norm)
    norm = _NOON_ENDPOINT.sub("12 ظهر", norm)
    ranges: list[TimeRange] = []
    clock = re.finditer(
        r"(\d{1,2})(?::(\d{2}))?\s*(صبح|ظهر|عصر|شب|بعد از ظهر)?\s*(?:تا|الی|-|–)\s*"
        r"(\d{1,2})(?::(\d{2}))?\s*(صبح|ظهر|عصر|شب|بعد از ظهر)?",
        norm,
    )
    for m in clock:
        start_q, end_q = m.group(3), m.group(6)
        context = norm[max(0, m.start() - 12) : m.end() + 12]
        shared = end_q or start_q or _part_qualifier(context)
        start_h = int(m.group(1)) + int(m.group(2) or 0) / 60
        end_h = int(m.group(4)) + int(m.group(5) or 0) / 60
        start = _to_minutes(
            start_h,
            start_q or (shared if not end_q else None) or _part_qualifier(context),
            pm_default=True,
        )
        end = _to_minutes(end_h, end_q or shared, pm_default=True)
        overnight = end_q == "صبح" and start >= 18 * 60 and end < start
        if overnight:
            end += 24 * 60
        elif end <= start:
            end = _to_minutes(end_h, "عصر", pm_default=True)
        if 0 <= start < end <= (36 if overnight else 24) * 60:
            ranges.append(TimeRange(start, end))
    if ranges:
        return ranges
    numbers = [n for n in find_numbers(norm) if n.value <= 24]
    for first, second in pairwise(numbers):
        between = norm[first.end : second.start]
        if _RANGE_SEP.fullmatch(between) or between.strip() in {"تا", "الی", "-"}:
            qualifier = _part_qualifier(norm)
            start = _to_minutes(first.value, qualifier, pm_default=True)
            end = _to_minutes(second.value, qualifier, pm_default=True)
            if end <= start:
                end = _to_minutes(second.value, "عصر", pm_default=True)
            if start < end:
                ranges.append(TimeRange(start, end))
    if not ranges and part_of_day:
        qualifier = _part_qualifier(norm)
        if qualifier:
            ranges.append(TimeRange(*PART_OF_DAY[qualifier]))
    return ranges


def parse_days(text: str) -> list[int]:
    norm = english(loose(text))
    days: list[int] = []
    for pattern, group in _DAY_GROUPS:
        if pattern.search(norm):
            days.extend(group)
    matches = list(_DAY_RE.finditer(norm))
    i = 0
    while i < len(matches):
        current = _day_index(matches[i].group(1))
        if i + 1 < len(matches):
            between = norm[matches[i].end() : matches[i + 1].start()]
            if re.fullmatch(r"\s*(?:تا|الی|-|–)\s*", between):
                end = _day_index(matches[i + 1].group(1))
                days.extend(
                    range(current, end + 1)
                    if end >= current
                    else [*range(current, 7), *range(end + 1)]
                )
                i += 2
                continue
        days.append(current)
        i += 1
    excluded = {
        _day_index(day.group(1))
        for clause in _EXCEPT.finditer(norm)
        for day in _DAY_RE.finditer(clause.group(1))
    }
    if excluded and not [d for d in days if d not in excluded]:
        days = list(WORKDAYS)
    seen: list[int] = []
    for d in days:
        if d not in seen and d not in excluded:
            seen.append(d)
    return seen


def _clauses(text: str) -> list[str]:
    return [
        c
        for c in re.split(r"[،,;؛\n.]|(?:\s+ولی\s+)|(?:\s+اما\s+)", english(loose(text)))
        if c.strip()
    ]


def parse_availability(text: str, today: date) -> Availability:
    result = Availability()
    pending_days: list[int] = []
    removed: set[int] = set()
    for clause in _clauses(text):
        days = parse_days(clause)
        if _NEGATION.search(clause):
            relative = parse_relative_date(clause, today)
            if relative is not None:
                result.exceptions.append(relative)
            elif days and _THIS.search(clause):
                result.exceptions.extend(next_weekday(today, d, include_today=True) for d in days)
            else:
                removed.update(days)
            continue
        ranges = parse_time_ranges(clause)
        if days and not ranges:
            pending_days.extend(days)
            continue
        target = days or pending_days or list(WORKDAYS)
        for time_range in (r for r in ranges if r.end <= 24 * 60):
            for day in target:
                result.weekly_slots.append(
                    WeeklySlot(day, hhmm(time_range.start), hhmm(time_range.end))
                )
        pending_days = []
    result.weekly_slots = sorted({s for s in result.weekly_slots if s.weekday not in removed})
    result.exceptions = sorted(set(result.exceptions))
    return result


_RELATIVE: tuple[tuple[re.Pattern[str], int], ...] = (
    (re.compile(r"پس ?فردا"), 2),
    (re.compile(r"(?<![\w])فردا(?![\w])"), 1),
    (re.compile(r"(?<![\w])امروز(?![\w])"), 0),
)


def parse_relative_date(text: str, today: date) -> date | None:
    norm = english(loose(text))
    for pattern, offset in _RELATIVE:
        if pattern.search(norm):
            return today + timedelta(days=offset)
    days = parse_days(norm)
    if len(days) == 1 and re.search(r"(?<![\w])(این|همین|بعد|آینده|دیگه|دیگر)(?![\w])", norm):
        include_today = bool(_THIS.search(norm))
        return next_weekday(today, days[0], include_today=include_today)
    return None


@dataclass(frozen=True, slots=True)
class When:
    day: date
    window: TimeRange | None


def parse_when(text: str, today: date) -> When | None:
    day = parse_relative_date(text, today)
    if day is None:
        days = parse_days(text)
        if len(days) != 1:
            return None
        day = next_weekday(today, days[0], include_today=fa_weekday(today) != days[0])
    ranges = parse_time_ranges(text)
    if ranges:
        return When(day, ranges[0])
    norm = english(loose(text))
    at = re.search(r"ساعت\s*(\d{1,2})(?::(\d{2}))?", norm)
    if at:
        minute = _to_minutes(
            int(at.group(1)) + int(at.group(2) or 0) / 60, _part_qualifier(norm), pm_default=True
        )
        return When(day, TimeRange(minute, minute))
    return When(day, None)
