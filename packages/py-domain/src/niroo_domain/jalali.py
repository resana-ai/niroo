from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

TEHRAN = ZoneInfo("Asia/Tehran")

WEEKDAYS_FA = ("شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه")
WEEKDAYS = ("Saturday", "Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday")
MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
FRIDAY = 6
WORKDAYS = (0, 1, 2, 3, 4, 5)


@dataclass(frozen=True, slots=True, order=True)
class JalaliDate:
    year: int
    month: int
    day: int

    def __str__(self) -> str:
        return f"{self.year:04d}/{self.month:02d}/{self.day:02d}"


def gregorian_to_jalali(value: date) -> JalaliDate:
    gy, gm, gd = value.year, value.month, value.day
    g_d_m = (0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334)
    gy2 = gy + 1 if gm > 2 else gy
    days = (
        355666
        + 365 * gy
        + (gy2 + 3) // 4
        - (gy2 + 99) // 100
        + (gy2 + 399) // 400
        + gd
        + g_d_m[gm - 1]
    )
    jy = -1595 + 33 * (days // 12053)
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        jm, jd = 1 + days // 31, 1 + days % 31
    else:
        jm, jd = 7 + (days - 186) // 30, 1 + (days - 186) % 30
    return JalaliDate(jy, jm, jd)


def jalali_to_gregorian(jy: int, jm: int, jd: int) -> date:
    jy += 1595
    days = -355668 + 365 * jy + (jy // 33) * 8 + ((jy % 33) + 3) // 4 + jd
    days += (jm - 1) * 31 if jm < 7 else (jm - 7) * 30 + 186
    gy = 400 * (days // 146097)
    days %= 146097
    if days > 36524:
        days -= 1
        gy += 100 * (days // 36524)
        days %= 36524
        if days >= 365:
            days += 1
    gy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        gy += (days - 1) // 365
        days = (days - 1) % 365
    gd = days + 1
    leap = (gy % 4 == 0 and gy % 100 != 0) or gy % 400 == 0
    month_days = (31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    gm = 0
    while gm < 12 and gd > month_days[gm]:
        gd -= month_days[gm]
        gm += 1
    return date(gy, gm + 1, gd)


def fa_weekday(value: date) -> int:
    return (value.weekday() + 2) % 7


def to_local(moment: datetime, tz: ZoneInfo = TEHRAN) -> datetime:
    if moment.tzinfo is None:
        raise ValueError("naive datetime: store and pass UTC-aware datetimes only")
    return moment.astimezone(tz)


def format_date(value: date, *, weekday: bool = True, year: bool = False) -> str:
    text = f"{value.day} {MONTHS[value.month - 1]}"
    if year:
        text += f" {value.year}"
    return f"{WEEKDAYS[fa_weekday(value)]}, {text}" if weekday else text


def format_time(moment: datetime) -> str:
    return f"{moment.hour:02d}:{moment.minute:02d}"


def format_datetime(moment: datetime, tz: ZoneInfo = TEHRAN, *, year: bool = False) -> str:
    local = to_local(moment, tz)
    return f"{format_date(local.date(), year=year)} at {format_time(local)}"


SOLAR_HOLIDAYS = (
    (1, 1),
    (1, 2),
    (1, 3),
    (1, 4),
    (1, 12),
    (1, 13),
    (3, 14),
    (3, 15),
    (11, 22),
    (12, 29),
)


@dataclass(frozen=True, slots=True)
class HolidayCalendar:
    dates: frozenset[date] = frozenset()
    weekend: frozenset[int] = frozenset({FRIDAY})

    @classmethod
    def with_solar_defaults(
        cls, years: range, extra: frozenset[date] = frozenset()
    ) -> HolidayCalendar:
        fixed = {jalali_to_gregorian(y, m, d) for y in years for (m, d) in SOLAR_HOLIDAYS}
        return cls(frozenset(fixed) | extra)

    def is_off(self, value: date) -> bool:
        return value in self.dates or fa_weekday(value) in self.weekend


def default_holidays(around: date) -> HolidayCalendar:
    jy = gregorian_to_jalali(around).year
    return HolidayCalendar.with_solar_defaults(range(jy - 1, jy + 2))


def local_midnight(value: date, tz: ZoneInfo = TEHRAN) -> datetime:
    return datetime(value.year, value.month, value.day, tzinfo=tz)


def next_weekday(today: date, weekday: int, *, include_today: bool = False) -> date:
    delta = (weekday - fa_weekday(today)) % 7
    if delta == 0 and not include_today:
        delta = 7
    return today + timedelta(days=delta)
