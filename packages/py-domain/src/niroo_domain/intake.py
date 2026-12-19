import re
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any

from niroo_domain import bias
from niroo_domain.catalog import TEMPLATES, Industry, find_city, find_role
from niroo_domain.jalali import WEEKDAYS
from niroo_domain.text import (
    clean,
    find_numbers,
    format_toman,
    format_toman_range,
    loose,
    normalize,
    parse_number,
    parse_toman_amounts,
    toman_to_rial,
)
from niroo_domain.timeparse import TimeRange, hhmm, parse_days, parse_time_ranges

MAX_QUESTIONS = 5


@dataclass(slots=True)
class Schedule:
    days: list[int] = field(default_factory=list)
    start: str | None = None
    end: str | None = None
    shift: str | None = None
    employment_type: str | None = None

    @property
    def complete(self) -> bool:
        return bool(self.days) and self.start is not None and self.end is not None

    def label(self) -> str:
        parts: list[str] = []
        if self.days:
            parts.append(days_label(self.days))
        if self.start and self.end:
            parts.append(f"{self.start}–{self.end}")
        elif self.shift:
            parts.append(f"{SHIFT_LABELS[self.shift]} shift")
        if self.employment_type:
            parts.append(EMPLOYMENT_LABELS[self.employment_type])
        return ", ".join(parts)


SHIFT_LABELS = {"morning": "morning", "evening": "evening", "night": "night"}
EMPLOYMENT_LABELS = {"full_time": "full-time", "part_time": "part-time"}


def days_label(days: list[int]) -> str:
    ordered = sorted(set(days))
    if len(ordered) >= 3 and ordered == list(range(ordered[0], ordered[-1] + 1)):
        return f"{WEEKDAYS[ordered[0]]} to {WEEKDAYS[ordered[-1]]}"
    names = [WEEKDAYS[d] for d in ordered]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + f" and {names[-1]}"


@dataclass(slots=True)
class SalaryNeed:
    min_rial: int | None = None
    max_rial: int | None = None
    negotiable: bool = False
    insurance: bool | None = None
    source: str = "owner"

    @property
    def known(self) -> bool:
        return self.negotiable or self.min_rial is not None


@dataclass(slots=True)
class HireNeeds:
    role_title: str | None = None
    industry: str = Industry.OTHER.value
    headcount: int = 1
    city: str | None = None
    province: str | None = None
    area: str | None = None
    schedule: Schedule = field(default_factory=Schedule)
    salary: SalaryNeed = field(default_factory=SalaryNeed)
    experience_min_years: float | None = None
    experienced: bool = False
    start: str | None = None
    skill_key: str | None = None
    skill_requirement: str | None = None
    skill_question: str | None = None
    duties: list[str] = field(default_factory=list)
    must_have: list[str] = field(default_factory=list)
    nice_to_have: list[str] = field(default_factory=list)
    benefits: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> HireNeeds:
        data = dict(data)
        data["schedule"] = Schedule(**data.get("schedule") or {})
        data["salary"] = SalaryNeed(**data.get("salary") or {})
        known = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass(frozen=True, slots=True)
class Question:
    id: str
    text: str
    type: str = "text"


QUESTIONS: dict[str, Question] = {
    "role": Question(
        "role",
        "Which role are you hiring for? (for example a barista, a cashier or a receptionist)",
    ),
    "hours": Question("hours", "Which days, and from what time to what time?"),
    "salary": Question("salary", "What's the monthly pay, and is there insurance?"),
    "experience": Question(
        "experience",
        "How much experience is needed at minimum? (Say so if no experience is fine too.)",
    ),
    "area": Question(
        "area",
        "Which neighbourhood or street is the workplace in? The exact address only goes to people you invite.",
    ),
    "start": Question("start", "When should the new hire start?"),
}

FOLLOW_UPS: dict[str, str] = {
    "hours": "For example: “Saturday to Wednesday, 4 to 10 pm”.",
    "salary": "Give a number or a range, e.g. “15 to 18 million toman with insurance”, or say “negotiable”.",
    "experience": "How many years? E.g. “1 year” or “no experience needed”.",
    "area": "Just the neighbourhood or street is enough, e.g. “Zand Street”.",
    "start": "E.g. “from Saturday” or “as soon as possible”.",
    "role": "E.g. “sales associate” or “cook”.",
}
ASAP = "As soon as possible"


LOG_LIMIT = 80


@dataclass(slots=True)
class IntakeState:
    needs: HireNeeds = field(default_factory=HireNeeds)
    asked: list[str] = field(default_factory=list)
    current: str | None = None
    followed_up: list[str] = field(default_factory=list)
    refused: list[dict[str, str]] = field(default_factory=list)
    log: list[dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "needs": self.needs.to_dict(),
            "asked": self.asked,
            "current": self.current,
            "followed_up": self.followed_up,
            "refused": self.refused,
            "log": self.log,
        }

    def remember(self, author: str, text: str, tone: str = "") -> None:
        if not text.strip():
            return
        line = {"author": author, "text": text.strip()}
        if tone:
            line["tone"] = tone
        self.log = [*self.log, line][-LOG_LIMIT:]

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IntakeState:
        return cls(
            needs=HireNeeds.from_dict(data.get("needs") or {}),
            asked=list(data.get("asked") or []),
            current=data.get("current"),
            followed_up=list(data.get("followed_up") or []),
            refused=list(data.get("refused") or []),
            log=list(data.get("log") or []),
        )

    @property
    def questions_left(self) -> int:
        return len(plan(self))

    @property
    def done(self) -> bool:
        return self.current is None and not plan(self)


_AREA = re.compile(
    r"(?<![\w])((?:خیابان|خ|محله|میدان|بلوار|چهارراه|شهرک|کوچه|منطقه|فلکه|حوالی|نزدیک|بازار|پاساژ|سه راه|بزرگراه)(?:\u200c?ی)?\s+[^،,.\n؛!?؟]+)"
)
_AREA_EN = re.compile(
    r"((?:[\w'-]+\s+){1,3}(?:street|st|avenue|ave|boulevard|blvd|square|sq|road|rd|alley|lane|district|neighbou?rhood|bazaar|mall|highway|area))\b",
    re.IGNORECASE,
)
_NEAR_EN = re.compile(
    r"\b(near|around|close to)\s+([\w' -]{2,30}?)(?=\s*(?:[,.;!?]|$)|\s+(?:for|with|and|who|that|in)\b)",
    re.IGNORECASE,
)
_AREA_STOP = frozenset(
    {
        "in",
        "at",
        "on",
        "the",
        "a",
        "an",
        "of",
        "near",
        "around",
        "shift",
        "shifts",
        "and",
        "for",
        "job",
    }
    | {"work", "evening", "morning", "night", "is", "our", "my", "we", "are", "located", "based"}
)
_AREA_TAIL = re.compile(
    r"\s+(?:می ?خوام|میخوام|می خواهم|لازم دارم|نیاز دارم|هست|است|هستیم|کار کنه|کار کند|برای|با|که|و\s.*)$"
)
_SHIFTS = (
    (
        re.compile(
            r"(?<![\w])(?:شیفت\s*)?(?:عصر|بعد از ظهر|بعدازظهر)(?![\w])|\b(?:evening|afternoon)s?\b"
        ),
        "evening",
    ),
    (re.compile(r"(?<![\w])(?:شیفت\s*)?صبح(?![\w])|\bmornings?\b"), "morning"),
    (re.compile(r"(?<![\w])(?:شیفت\s*)?شب(?![\w])|\bnights?\b|\bovernight\b"), "night"),
)
_EMPLOYMENT = (
    (
        re.compile(r"پاره ?وقت|نیمه ?وقت|پارت ?تایم|چند ساعت در روز|\bpart[- ]?time\b"),
        "part_time",
    ),
    (re.compile(r"تمام ?وقت|فول ?تایم|\bfull[- ]?time\b"), "full_time"),
)
_SALARY_CONTEXT = re.compile(
    r"حقوق|دستمزد|ماهی|ماهانه|تومن|تومان|میلیون|ریال|توافقی|پرداخت|بیمه"
    r"|\b(?:salary|pay|paid|wage|wages|toman|tomans|million|millions|rials?|negotiable|per month|a month|monthly|insurance|insured)\b|\d\s*m\b"
)
_NEGOTIABLE = re.compile(
    r"توافقی|بستگی داره|بستگی دارد|حضوری|توافق|\b(?:negotiable|depends|to be discussed|tbd|open to discussion)\b"
)
_INSURANCE_YES = re.compile(
    r"با بیمه|بیمه دار|بیمه داره|بیمه دارد|بیمه میشه|بیمه می شود|بیمه داریم|بیمه تامین|بیمه هم|بیمه رد|\bبیمه\b(?!\s*(?:نداره|ندارد|نداریم|نمیشه))"
    r"|\b(?:with insurance|insured|insurance included|includes insurance|has insurance|plus insurance|and insurance|insurance yes|yes,? insurance)\b"
)
_INSURANCE_NO = re.compile(
    r"بدون بیمه|بیمه نداره|بیمه ندارد|بیمه نداریم|بیمه نمیشه|بیمه نمی شود|بیمه نه"
    r"|\b(?:no insurance|without insurance|uninsured|not insured|insurance no|no,? insurance)\b"
)
_EXPERIENCED = re.compile(
    r"با ?تجربه|حرفه ای|کاربلد|کار بلد|وارد|کاردرست|سابقه دار|\b(?:experienced|skilled|seasoned|professional)\b"
)
_NO_EXPERIENCE = re.compile(
    r"بدون سابقه|بی سابقه|تازه ?کار|کارآموز|کار آموز|سابقه لازم نیست|سابقه نمی خواد|سابقه مهم نیست|نیازی به سابقه نیست|لازم نیست|مهم نیست|نمی خواد|نداره|ندارد|^نه$|^خیر$"
    r"|\b(?:no experience|without experience|entry[- ]level|beginners? (?:welcome|ok|fine)|not required|not needed|doesn'?t matter|trainee|none)\b|^no\.?$"
)
_YEARS = re.compile(r"(\d+(?:\.\d+)?)\s*(سال|ماه|years?|yrs?|months?)\b")
_IMMEDIATE = re.compile(
    r"فوری|هر چه زودتر|هرچه زودتر|همین الان|از فردا|سریع|زودتر|امروز"
    r"|\b(?:asap|as soon as possible|immediately|right away|right now|urgent(?:ly)?|today|tomorrow)\b"
)


def _is_months(unit: str) -> bool:
    return unit == "ماه" or unit.startswith("month")


_MONEY = re.compile(
    r"\d+(?:\.\d+)?\s*(?:(?:-|–|to|تا|الی)\s*\d+(?:\.\d+)?\s*)?"
    r"(?:m\b|mil\b|million|millions|میلیون|ملیون|toman|tomans|تومان|تومن|rials?|ریال|k\b|هزار)"
)


def parse_schedule(text: str) -> Schedule:
    norm = _MONEY.sub(" ", loose(text))
    schedule = Schedule()
    schedule.days = parse_days(norm)
    ranges = parse_time_ranges(norm, part_of_day=False)
    if ranges:
        first: TimeRange = ranges[0]
        schedule.start, schedule.end = hhmm(first.start), hhmm(first.end % (24 * 60))
    if schedule.start is not None:
        start_hour = int(schedule.start[:2])
        schedule.shift = "morning" if start_hour < 12 else "evening" if start_hour < 19 else "night"
    else:
        schedule.shift = next((s for pattern, s in _SHIFTS if pattern.search(norm)), None)
    for pattern, employment in _EMPLOYMENT:
        if pattern.search(norm):
            schedule.employment_type = employment
            break
    return schedule


def parse_salary(text: str, *, require_context: bool = True) -> SalaryNeed | None:
    norm = loose(text)
    if require_context and not _SALARY_CONTEXT.search(norm):
        return None
    salary = SalaryNeed()
    if _INSURANCE_NO.search(norm):
        salary.insurance = False
    elif _INSURANCE_YES.search(norm):
        salary.insurance = True
    if _NEGOTIABLE.search(norm):
        salary.negotiable = True
    clauses = [c for c in re.split(r"[،,.؛\n]", norm) if _SALARY_CONTEXT.search(c)] or [norm]
    amounts = sorted(a for c in clauses for a in parse_toman_amounts(_strip_time_ranges(c)))
    if amounts:
        salary.min_rial = toman_to_rial(amounts[0])
        salary.max_rial = toman_to_rial(amounts[-1]) if len(amounts) > 1 else None
    if not salary.known and salary.insurance is None:
        return None
    return salary


def _strip_time_ranges(norm: str) -> str:
    norm = re.sub(r"ساعت\s*\d+(?::\d+)?(?:\s*تا\s*\d+(?::\d+)?)?", " ", norm)
    norm = re.sub(r"\d{1,2}(?::\d{2})?\s*(?:بعد از ظهر|صبح|عصر|شب|ظهر|[ap]\.?\s?m\b\.?)", " ", norm)
    return re.sub(r"\b\d{1,2}:\d{2}\b", " ", norm)


def parse_experience(text: str, *, answer: bool = False) -> tuple[float | None, bool]:
    norm = loose(text)
    experienced = bool(_EXPERIENCED.search(norm))
    match = _YEARS.search(norm)
    if match and (
        answer
        or re.search(
            r"سابقه|تجربه|کار|حداقل|\bexperience\b|\bworked\b|\bof work\b|\bat least\b|\bminimum\b|\bor more\b",
            norm,
        )
    ):
        value = float(match.group(1))
        return (round(value / 12, 2) if _is_months(match.group(2)) else value), experienced
    if answer:
        if _NO_EXPERIENCE.search(norm):
            return 0.0, experienced
        numbers = [n.value for n in find_numbers(norm) if n.value <= 40]
        if numbers:
            return numbers[0], experienced
    elif re.search(
        r"بدون سابقه|بی سابقه|تازه ?کار|کارآموز|سابقه لازم نیست|\bno experience\b|\bentry[- ]level\b",
        norm,
    ):
        return 0.0, experienced
    return None, experienced


def _english_area(norm: str) -> str | None:
    match = _AREA_EN.search(norm)
    if match:
        words = match.group(1).split()
        while words[:-1] and words[0].lower() in _AREA_STOP:
            words = words[1:]
        if len(words) > 1 or words[0].lower() not in {"area", "street", "district"}:
            return " ".join(w if w[:1].isupper() else w.capitalize() for w in words)[:60]
    near = _NEAR_EN.search(norm)
    if near:
        return f"near {near.group(2).strip()}"[:60]
    return None


def parse_area(text: str, *, answer: bool = False) -> str | None:
    norm = normalize(text)
    match = _AREA.search(norm)
    if match:
        area = _AREA_TAIL.sub("", match.group(1)).strip()
        return area[:60] or None
    english = _english_area(norm)
    if english:
        return english
    if answer:
        cleaned = norm
        city = find_city(norm)
        if city:
            for name in (city.name, *city.aliases):
                cleaned = re.sub(re.escape(name), "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"^(?:در|تو|توی)\s+", "", cleaned.strip(" ،,."))
        cleaned = re.sub(
            r"^(?:in|at|on|near|around)\s+(?:the\s+)?", "", cleaned, flags=re.IGNORECASE
        )
        cleaned = cleaned.strip(" ،,.")
        return cleaned[:60] or None
    return None


def parse_headcount(text: str, role_start: int | None) -> int | None:
    norm = loose(text)
    if role_start is not None:
        window = norm[max(0, role_start - 16) : role_start]
        match = re.search(r"(\S+)\s+(?:تا|نفر)\s+$", window)
        if match:
            value = parse_number(match.group(1))
            if value is not None and 1 < value <= 50:
                return int(value)
    if role_start is not None:
        before = re.search(r"(\S+)\s+$", norm[max(0, role_start - 12) : role_start])
        if before and re.fullmatch(r"\d+|[a-z]+", before.group(1)):
            value = parse_number(before.group(1))
            if value is not None and 1 < value <= 50:
                return int(value)
    match = re.search(r"(\S+)\s*(?:نفر|people|persons|staff members|new staff)(?![\w])", norm)
    if match:
        value = parse_number(match.group(1))
        if value is not None and 0 < value <= 50:
            return int(value)
    return None


@dataclass(slots=True)
class Understanding:
    needs: HireNeeds
    flags: list[bias.BiasFlag]

    def understood(self) -> dict[str, Any]:
        n = self.needs
        out: dict[str, Any] = {}
        if n.role_title:
            out["role_title"] = n.role_title
        if n.schedule.shift:
            out["shift"] = SHIFT_LABELS[n.schedule.shift]
        if n.schedule.days or n.schedule.start:
            out["schedule"] = n.schedule.label()
        if n.city:
            out["city"] = n.city
        if n.area:
            out["area"] = n.area
        if n.headcount > 1:
            out["headcount"] = n.headcount
        if n.salary.known:
            out["salary"] = salary_label(n.salary)
        if n.experience_min_years is not None:
            out["experience_min_years"] = n.experience_min_years
        if n.experienced:
            out["experienced"] = True
        return out


def understand(
    text: str, *, business_city: str | None = None, industry: str | None = None
) -> Understanding:
    flags = bias.check(text)
    clean = _remove_flagged(text, flags)
    needs = HireNeeds()
    role = find_role(clean)
    anchor = role.start if role is not None else None
    if role is None or role.role is None:
        whole = find_role(text)
        if whole is not None and whole.role is not None:
            role, anchor = whole, None
    if role is not None:
        needs.role_title = role.title
        if role.role is not None:
            needs.industry = role.role.industry.value
            needs.duties = list(role.role.duties)
            if role.role.skill:
                needs.skill_key = role.role.skill.key
                needs.skill_requirement = role.role.skill.requirement
                needs.skill_question = role.role.skill.question
    if industry and needs.industry == Industry.OTHER.value:
        needs.industry = industry
    city = find_city(clean) or (find_city(business_city) if business_city else None)
    if city is not None:
        needs.city, needs.province = city.name, city.province
    needs.area = parse_area(clean)
    needs.schedule = parse_schedule(clean)
    salary = parse_salary(clean)
    if salary is not None:
        needs.salary = salary
    years, experienced = parse_experience(clean)
    needs.experience_min_years, needs.experienced = years, experienced
    headcount = parse_headcount(clean, anchor)
    if headcount:
        needs.headcount = headcount
    if _IMMEDIATE.search(loose(clean)):
        needs.start = ASAP
    template = TEMPLATES[Industry(needs.industry)]
    needs.benefits = (
        list(template.default_benefits) if needs.industry == Industry.CAFE_RESTAURANT.value else []
    )
    return Understanding(needs, flags)


def _remove_flagged(text: str, flags: list[bias.BiasFlag]) -> str:
    out = normalize(text)
    for flag in flags:
        pattern = r"[\s\u200c]+".join(re.escape(part) for part in flag.span.split())
        out = re.sub(pattern, " ", out, flags=re.IGNORECASE)
    return out


def missing_fields(needs: HireNeeds) -> list[str]:
    missing: list[str] = []
    if not needs.role_title:
        missing.append("role")
    if not (needs.schedule.days and needs.schedule.start):
        missing.append("hours")
    if not needs.salary.known:
        missing.append("salary")
    if needs.experience_min_years is None:
        missing.append("experience")
    if not needs.area:
        missing.append("area")
    if not needs.start:
        missing.append("start")
    return missing


def plan(state: IntakeState) -> list[str]:
    missing = missing_fields(state.needs)
    order = ("role", *TEMPLATES[Industry(state.needs.industry)].question_order)
    remaining = [q for q in order if q in missing and q not in state.asked]
    if state.current and state.current not in remaining:
        remaining.insert(0, state.current)
    budget = MAX_QUESTIONS - len([q for q in state.asked if q != state.current])
    return remaining[: max(budget, 0)]


def start(
    text: str,
    *,
    business_city: str | None = None,
    industry: str | None = None,
    extraction: Mapping[str, Any] | None = None,
) -> tuple[IntakeState, Understanding]:
    understanding = understand(text, business_city=business_city, industry=industry)
    state = IntakeState(
        needs=understanding.needs, refused=[_flag_dict(f) for f in understanding.flags]
    )
    if extraction:
        apply_extraction(state, extraction)
    advance(state)
    return state, Understanding(state.needs, understanding.flags)


def advance(state: IntakeState) -> Question | None:
    nxt = next((q for q in plan(state) if q not in state.asked), None)
    state.current = nxt
    if nxt is None:
        _apply_defaults(state.needs)
        return None
    state.asked.append(nxt)
    return QUESTIONS[nxt]


def _apply_defaults(needs: HireNeeds) -> None:
    if not needs.start:
        needs.start = ASAP
    if needs.experience_min_years is None:
        needs.experience_min_years = 1.0 if needs.experienced else 0.0
    if not needs.schedule.employment_type:
        needs.schedule.employment_type = "full_time"


@dataclass(slots=True)
class AnswerOutcome:
    accepted: bool
    follow_up: str | None
    flags: list[bias.BiasFlag]
    next_question: Question | None


def answer(
    state: IntakeState,
    text: str,
    *,
    today: date | None = None,
    extraction: Mapping[str, Any] | None = None,
) -> AnswerOutcome:
    del today
    question = state.current
    flags = [f for f in bias.check(text) if not _experience_context(question, f)]
    state.refused.extend(_flag_dict(f) for f in flags)
    clean = _remove_flagged(text, flags)
    accepted = _apply_answer(state.needs, question, clean) if question else False
    _fill_extra(state.needs, clean, skip=question)
    if extraction:
        filled = apply_extraction(state, extraction)
        accepted = accepted or (question in filled)
    if question and not accepted:
        if question not in state.followed_up:
            state.followed_up.append(question)
            return AnswerOutcome(False, FOLLOW_UPS[question], flags, QUESTIONS[question])
        _accept_raw(state.needs, question, clean)
    state.current = None
    nxt = advance(state)
    return AnswerOutcome(True, None, flags, nxt)


def _experience_context(question: str | None, flag: bias.BiasFlag) -> bool:
    return (
        question == "experience"
        and flag.attribute is bias.Attribute.AGE
        and re.fullmatch(r"(?:حداقل|بیشتر از|بالای|بین)\s*\d+\s*(?:تا\s*\d+\s*)?سال", flag.span)
        is not None
    )


def _apply_answer(needs: HireNeeds, question: str, text: str) -> bool:
    if question == "role":
        role = find_role(text) or find_role(f"یه {text} میخوام") or find_role(f"need a {text}")
        if role is None:
            return False
        needs.role_title = role.title
        if role.role is not None:
            needs.industry = role.role.industry.value
            needs.duties = list(role.role.duties)
        return True
    if question == "hours":
        schedule = parse_schedule(text)
        if not schedule.start and not schedule.days:
            return False
        if not schedule.days:
            schedule.days = needs.schedule.days or [0, 1, 2, 3, 4]
        if not schedule.start:
            needs.schedule.days = schedule.days
            return bool(needs.schedule.start)
        schedule.employment_type = schedule.employment_type or needs.schedule.employment_type
        schedule.shift = schedule.shift or needs.schedule.shift
        needs.schedule = schedule
        return True
    if question == "salary":
        salary = parse_salary(text, require_context=False)
        if salary is None:
            return False
        if salary.insurance is None:
            salary.insurance = needs.salary.insurance
        needs.salary = salary
        return salary.known
    if question == "experience":
        years, experienced = parse_experience(text, answer=True)
        if years is None:
            return False
        needs.experience_min_years = years
        needs.experienced = needs.experienced or experienced
        return True
    if question == "area":
        city = find_city(text)
        if city:
            needs.city, needs.province = city.name, city.province
        area = parse_area(text, answer=True)
        if not area:
            return bool(city and needs.area)
        needs.area = area
        return True
    if question == "start":
        stripped = normalize(text).strip(" .،")
        if not stripped:
            return False
        needs.start = ASAP if _IMMEDIATE.search(loose(stripped)) else stripped[:60]
        return True
    return False


def _accept_raw(needs: HireNeeds, question: str, text: str) -> None:
    raw = clean(text)[:80]
    if question == "role":
        needs.role_title = raw or "New hire"
    elif question == "start":
        needs.start = raw or ASAP
    elif question == "area":
        needs.area = raw or None
    elif question == "experience":
        needs.experience_min_years = 0.0
    elif question == "salary":
        needs.salary.negotiable = True
    elif question == "hours" and not needs.schedule.days:
        needs.schedule.days = [0, 1, 2, 3, 4, 5]


def _fill_extra(needs: HireNeeds, text: str, *, skip: str | None) -> None:
    if skip != "salary" and not needs.salary.known:
        salary = parse_salary(text)
        if salary is not None and salary.known:
            needs.salary = salary
    if skip != "salary" and needs.salary.insurance is None:
        salary = parse_salary(text)
        if salary is not None and salary.insurance is not None:
            needs.salary.insurance = salary.insurance
    if skip != "start" and not needs.start and _IMMEDIATE.search(loose(text)):
        needs.start = ASAP
    if not needs.city:
        city = find_city(text)
        if city:
            needs.city, needs.province = city.name, city.province


def _flag_dict(flag: bias.BiasFlag) -> dict[str, str]:
    return {
        "attribute": flag.attribute.value,
        "span": flag.span,
        "alternative": flag.alternative,
    }


SALARY_NOT_STATED = "Not stated"


def salary_label(salary: SalaryNeed) -> str:
    if salary.negotiable and salary.min_rial is None:
        text = "Negotiable"
    elif salary.min_rial is not None and salary.max_rial:
        text = format_toman_range(salary.min_rial, salary.max_rial)
    elif salary.min_rial is not None:
        text = format_toman(salary.min_rial)
    else:
        text = SALARY_NOT_STATED
    if salary.insurance is True:
        text += ", with insurance"
    elif salary.insurance is False:
        text += ", no insurance"
    return text


def experience_label(years: float | None) -> str:
    if years is None or years == 0:
        return "No experience needed"
    if years < 1:
        months = round(years * 12)
        return f"At least {months} month{'s' if months != 1 else ''} of experience"
    return f"At least {years:g} year{'s' if years != 1 else ''} of experience"


def summary(needs: HireNeeds) -> list[tuple[str, str]]:
    rows = [("Role", needs.role_title or "—")]
    if needs.headcount > 1:
        rows.append(("Headcount", str(needs.headcount)))
    rows.append(("Days and hours", needs.schedule.label() or "—"))
    rows.append(("Pay", salary_label(needs.salary)))
    rows.append(("Experience", experience_label(needs.experience_min_years)))
    rows.append(("Location", ", ".join(x for x in (needs.city, needs.area) if x) or "—"))
    rows.append(("Start", needs.start or "—"))
    return rows


_HHMM = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
MAX_SALARY_TOMAN = 2_000_000_000


def _clean_time(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    match = _HHMM.match(value.strip())
    return f"{int(match.group(1)):02d}:{match.group(2)}" if match else None


def _short(value: Any, limit: int = 80) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = clean(value)[:limit]
    return cleaned or None


def apply_extraction(state: IntakeState, data: Mapping[str, Any]) -> set[str]:
    needs = state.needs
    filled: set[str] = set()
    for item in data.get("sensitive_requests") or []:
        try:
            attribute = bias.Attribute(str(item.get("attribute")))
        except ValueError:
            continue
        span = _short(item.get("span"), 60) or attribute.value
        if not any(r["attribute"] == attribute.value and r["span"] == span for r in state.refused):
            state.refused.append(
                {
                    "attribute": attribute.value,
                    "span": span,
                    "alternative": bias.ALTERNATIVES[attribute],
                }
            )
    role_title = _short(data.get("role_title"), 60)
    if role_title and not bias.check(role_title) and not needs.role_title:
        role = find_role(role_title)
        needs.role_title = role.title if role is not None else role_title
        if role is not None and role.role is not None:
            needs.industry = role.role.industry.value
            needs.duties = list(role.role.duties)
        filled.add("role")
    headcount = data.get("headcount")
    if isinstance(headcount, int) and 1 <= headcount <= 50:
        needs.headcount = headcount
    city = _short(data.get("city"), 40)
    if city and not needs.city:
        known = find_city(city)
        needs.city, needs.province = (
            (known.name, known.province) if known else (city, needs.province)
        )
    area = _short(data.get("area"), 80)
    persian = re.compile(r"[\u0600-\u06ff]")
    replaces = bool(needs.area and persian.search(needs.area) and area and not persian.search(area))
    if area and not bias.check(area) and (not needs.area or replaces):
        needs.area = area
        filled.add("area")
    days = sorted({d for d in data.get("days") or [] if isinstance(d, int) and 0 <= d <= 6})
    start_time, end_time = _clean_time(data.get("start_time")), _clean_time(data.get("end_time"))
    schedule = needs.schedule
    if days and not schedule.days:
        schedule.days = days
    if start_time and end_time and start_time != end_time and not schedule.start:
        schedule.start, schedule.end = start_time, end_time
    if data.get("shift") in SHIFT_LABELS and not schedule.shift:
        schedule.shift = str(data["shift"])
    if data.get("employment") in EMPLOYMENT_LABELS and not schedule.employment_type:
        schedule.employment_type = str(data["employment"])
    if schedule.days and schedule.start:
        filled.add("hours")
    low, high = data.get("salary_min_toman"), data.get("salary_max_toman")
    if not needs.salary.known:
        amounts = sorted(v for v in (low, high) if isinstance(v, int) and 0 < v <= MAX_SALARY_TOMAN)
        if amounts:
            needs.salary.min_rial = toman_to_rial(amounts[0])
            needs.salary.max_rial = toman_to_rial(amounts[-1])
            needs.salary.source = "owner"
            filled.add("salary")
        elif data.get("salary_negotiable") is True:
            needs.salary.negotiable = True
            filled.add("salary")
    if isinstance(data.get("insurance"), bool) and needs.salary.insurance is None:
        needs.salary.insurance = bool(data["insurance"])
    years = data.get("experience_min_years")
    if isinstance(years, int | float) and 0 <= years <= 40 and needs.experience_min_years is None:
        needs.experience_min_years = float(years)
        needs.experienced = years > 0
        filled.add("experience")
    begin = _short(data.get("start"), 60)
    if begin and not needs.start:
        needs.start = begin
        filled.add("start")
    for key, target in (("must_have", needs.must_have), ("nice_to_have", needs.nice_to_have)):
        for raw in data.get(key) or []:
            item = _short(raw)
            if item and not bias.check(item) and item not in target and len(target) < 6:
                target.append(item)
    return filled
