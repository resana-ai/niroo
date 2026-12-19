from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from niroo_domain.jalali import TEHRAN, HolidayCalendar, fa_weekday, format_datetime
from niroo_domain.timeparse import Availability, parse_hhmm

DEFAULT_DURATION = 20
DEFAULT_GAP = 10
SLOTS_PER_CANDIDATE = 3
HORIZON_DAYS = 14
MIN_LEAD = timedelta(hours=12)
CANDIDATE_RESCHEDULE_LIMIT = 2
PICK_REMINDER_AFTER = timedelta(hours=24)
PICK_EXPIRES_AFTER = timedelta(hours=48)
OUTCOME_CHECK_AFTER = timedelta(minutes=30)


@dataclass(frozen=True, slots=True, order=True)
class Slot:
    start: datetime
    end: datetime

    def overlaps(self, other: Slot, gap: timedelta = timedelta(0)) -> bool:
        return self.start < other.end + gap and other.start < self.end + gap

    def label(self, tz: ZoneInfo = TEHRAN) -> str:
        return format_datetime(self.start, tz)

    def to_dict(self) -> dict[str, str]:
        return {"starts_at": self.start.isoformat(), "ends_at": self.end.isoformat()}

    @classmethod
    def from_dict(cls, data: dict[str, str]) -> Slot:
        return cls(
            datetime.fromisoformat(data["starts_at"]), datetime.fromisoformat(data["ends_at"])
        )


def day_slots(
    availability: Availability,
    day: date,
    *,
    tz: ZoneInfo = TEHRAN,
    duration: int = DEFAULT_DURATION,
    gap: int = DEFAULT_GAP,
) -> list[Slot]:
    out: list[Slot] = []
    weekday = fa_weekday(day)
    for window in availability.weekly_slots:
        if window.weekday != weekday:
            continue
        cursor = parse_hhmm(window.start)
        end = parse_hhmm(window.end)
        while cursor + duration <= end:
            start_local = datetime.combine(day, time(cursor // 60, cursor % 60), tzinfo=tz)
            start = start_local.astimezone(UTC)
            out.append(Slot(start, start + timedelta(minutes=duration)))
            cursor += duration + gap
    return out


def free_slots(
    availability: Availability,
    *,
    now: datetime,
    busy: list[Slot],
    holidays: HolidayCalendar,
    tz: ZoneInfo = TEHRAN,
    duration: int = DEFAULT_DURATION,
    gap: int = DEFAULT_GAP,
    horizon_days: int = HORIZON_DAYS,
) -> list[Slot]:
    earliest = now + MIN_LEAD
    today = now.astimezone(tz).date()
    exceptions = set(availability.exceptions)
    pool: list[Slot] = []
    padding = timedelta(minutes=gap)
    for offset in range(horizon_days + 1):
        day = today + timedelta(days=offset)
        if holidays.is_off(day) or day in exceptions:
            continue
        for slot in day_slots(availability, day, tz=tz, duration=duration, gap=gap):
            if slot.start < earliest:
                continue
            if any(slot.overlaps(b, padding) for b in busy):
                continue
            pool.append(slot)
    return sorted(pool)


def propose(
    availability: Availability,
    *,
    candidates: int,
    now: datetime,
    busy: list[Slot],
    holidays: HolidayCalendar,
    tz: ZoneInfo = TEHRAN,
    duration: int = DEFAULT_DURATION,
    gap: int = DEFAULT_GAP,
    per_candidate: int = SLOTS_PER_CANDIDATE,
) -> list[list[Slot]]:
    pool = free_slots(
        availability, now=now, busy=busy, holidays=holidays, tz=tz, duration=duration, gap=gap
    )
    if not pool or candidates <= 0:
        return [[] for _ in range(max(candidates, 0))]
    per = min(per_candidate, len(pool))
    proposals: list[list[Slot]] = []
    for index in range(candidates):
        if len(pool) >= candidates * per:
            chosen = [pool[index + k * candidates] for k in range(per)]
        else:
            chosen = [pool[(index + k * candidates) % len(pool)] for k in range(per)]
        proposals.append(sorted(set(chosen)))
    return proposals


def slot_allowed(
    slot: Slot,
    availability: Availability,
    *,
    holidays: HolidayCalendar,
    busy: list[Slot],
    tz: ZoneInfo = TEHRAN,
    gap: int = DEFAULT_GAP,
) -> bool:
    local = slot.start.astimezone(tz)
    if holidays.is_off(local.date()) or local.date() in availability.exceptions:
        return False
    minutes = local.hour * 60 + local.minute
    length = int((slot.end - slot.start).total_seconds() // 60)
    inside = any(
        w.weekday == fa_weekday(local.date())
        and parse_hhmm(w.start) <= minutes
        and minutes + length <= parse_hhmm(w.end)
        for w in availability.weekly_slots
    )
    return inside and not any(slot.overlaps(b, timedelta(minutes=gap)) for b in busy)


def reminder_times(start: datetime, *, now: datetime, tz: ZoneInfo = TEHRAN) -> list[datetime]:
    local = start.astimezone(tz)
    day_before = datetime.combine(
        local.date() - timedelta(days=1), time(18, 0), tzinfo=tz
    ).astimezone(UTC)
    hour_before = start - timedelta(hours=1)
    return [t for t in (day_before, hour_before) if t > now]


def in_quiet_hours(
    moment: datetime, *, start: str = "21:00", end: str = "08:00", tz: ZoneInfo = TEHRAN
) -> bool:
    local = moment.astimezone(tz)
    minutes = local.hour * 60 + local.minute
    begin, finish = parse_hhmm(start), parse_hhmm(end)
    if begin <= finish:
        return begin <= minutes < finish
    return minutes >= begin or minutes < finish


def next_allowed(
    moment: datetime, *, start: str = "21:00", end: str = "08:00", tz: ZoneInfo = TEHRAN
) -> datetime:
    if not in_quiet_hours(moment, start=start, end=end, tz=tz):
        return moment
    local = moment.astimezone(tz)
    finish = parse_hhmm(end)
    target_day = (
        local.date()
        if local.hour * 60 + local.minute < finish
        else local.date() + timedelta(days=1)
    )
    return datetime.combine(target_day, time(finish // 60, finish % 60), tzinfo=tz).astimezone(UTC)


def _ics_time(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def _ics_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def build_ics(
    *, uid: str, slot: Slot, summary: str, description: str, location: str, stamp: datetime
) -> str:
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Resana AI//Niroo//FA",
        "CALSCALE:GREGORIAN",
        "METHOD:REQUEST",
        "BEGIN:VEVENT",
        f"UID:{uid}@niroo.resana.ai",
        f"DTSTAMP:{_ics_time(stamp)}",
        f"DTSTART:{_ics_time(slot.start)}",
        f"DTEND:{_ics_time(slot.end)}",
        f"SUMMARY:{_ics_escape(summary)}",
        f"DESCRIPTION:{_ics_escape(description)}",
        f"LOCATION:{_ics_escape(location)}",
        "BEGIN:VALARM",
        "TRIGGER:-PT1H",
        "ACTION:DISPLAY",
        f"DESCRIPTION:{_ics_escape(summary)}",
        "END:VALARM",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "\r\n".join(lines) + "\r\n"
