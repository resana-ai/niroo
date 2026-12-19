import re
from dataclasses import asdict, dataclass, field
from typing import Any

from niroo_domain import abuse, bias
from niroo_domain.intake import (
    EMPLOYMENT_LABELS,
    SALARY_NOT_STATED,
    HireNeeds,
    experience_label,
    salary_label,
)
from niroo_domain.text import loose, similarity, to_ascii_digits

SIMILAR_QUESTION = 0.5


@dataclass(slots=True)
class ExtraFact:
    question: str
    answer: str


@dataclass(slots=True)
class FactSheet:
    business_name: str
    role_title: str
    headcount: int = 1
    duties: list[str] = field(default_factory=list)
    days_hours: str = ""
    employment_type: str | None = None
    salary_text: str = ""
    salary_min_rial: int | None = None
    salary_max_rial: int | None = None
    salary_negotiable: bool = False
    insurance: bool | None = None
    show_salary: bool = True
    city: str | None = None
    area: str | None = None
    requirements: list[str] = field(default_factory=list)
    nice_to_have: list[str] = field(default_factory=list)
    benefits: list[str] = field(default_factory=list)
    start: str | None = None
    extra: list[ExtraFact] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> FactSheet:
        data = dict(data)
        data["extra"] = [ExtraFact(**e) for e in data.get("extra") or []]
        known = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in data.items() if k in known})

    @property
    def location_text(self) -> str:
        return ", ".join(x for x in (self.area, self.city) if x)

    def lines(self) -> list[str]:
        out = [
            self.role_title,
            *self.duties,
            self.days_hours,
            self.location_text,
            *self.requirements,
        ]
        out.extend(self.nice_to_have)
        out.extend(self.benefits)
        if self.show_salary:
            out.append(self.salary_text)
        if self.start:
            out.append(self.start)
        out.extend(f"{e.question} {e.answer}" for e in self.extra)
        return [line for line in out if line]

    def text(self) -> str:
        return "\n".join(self.lines())

    def with_extra(self, question: str, answer: str) -> FactSheet:
        clone = FactSheet.from_dict(self.to_dict())
        clone.extra.append(ExtraFact(question.strip(), answer.strip()))
        return clone


def build(needs: HireNeeds, *, business_name: str, show_salary: bool = True) -> FactSheet:
    requirements: list[str] = []
    if needs.experience_min_years:
        requirements.append(experience_label(needs.experience_min_years))
    if needs.skill_requirement:
        requirements.append(needs.skill_requirement)
    if needs.schedule.label():
        requirements.append(f"Available {needs.schedule.label()}")
    requirements.extend(r for r in needs.must_have if r not in requirements)
    nice = list(needs.nice_to_have)
    if not needs.experience_min_years:
        nice.append("No experience needed")
    return FactSheet(
        business_name=business_name,
        role_title=needs.role_title or "New hire",
        headcount=needs.headcount,
        duties=list(needs.duties),
        days_hours=needs.schedule.label(),
        employment_type=needs.schedule.employment_type,
        salary_text=salary_label(needs.salary),
        salary_min_rial=needs.salary.min_rial,
        salary_max_rial=needs.salary.max_rial,
        salary_negotiable=needs.salary.negotiable,
        insurance=needs.salary.insurance,
        show_salary=show_salary,
        city=needs.city,
        area=needs.area,
        requirements=requirements,
        nice_to_have=nice,
        benefits=list(needs.benefits),
        start=needs.start,
    )


@dataclass(frozen=True, slots=True)
class FaqAnswer:
    found: bool
    topic: str | None
    text: str


_TOPICS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "address",
        re.compile(
            r"آدرس دقیق|نشانی دقیق|لوکیشن|پلاک|\b(?:exact address|full address|street number|location pin)\b"
        ),
    ),
    ("insurance", re.compile(r"بیمه|\binsur(?:ance|ed)\b")),
    (
        "salary",
        re.compile(
            r"حقوق|دستمزد|چقدر می ?دید|چقدر میدن|چقدر پرداخت|پرداختی|ماهی چند|حقوقش"
            r"|\b(?:salary|pay|paid|wage|wages|how much)\b"
        ),
    ),
    (
        "hours",
        re.compile(
            r"ساعت|شیفت|چه روز|روزها|چند روز|تایم|زمان کار|ساعات"
            r"|\b(?:hours?|shifts?|which days|what days|schedule|working time|weekends?)\b"
        ),
    ),
    (
        "location",
        re.compile(
            r"کجا|آدرس|محل|مکان|نزدیک|کدوم محله|کدام محله|خیابان"
            r"|\b(?:where|address|location|located|neighbou?rhood|area|street)\b"
        ),
    ),
    (
        "start",
        re.compile(
            r"از کی|کی شروع|زمان شروع|شروع کار|چه زمانی شروع|\b(?:start|starting|begin|when can i)\b"
        ),
    ),
    (
        "duties",
        re.compile(
            r"چه کار|چیکار|وظایف|وظیفه|شرح کار|کارش چیه|چه کاری"
            r"|\b(?:duties|tasks|responsibilities|what would i do|what will i do|job involve)\b"
        ),
    ),
    (
        "employment",
        re.compile(
            r"پاره ?وقت|تمام ?وقت|نیمه ?وقت|دورکاری|ریموت|\b(?:part[- ]?time|full[- ]?time|remote)\b"
        ),
    ),
    (
        "requirements",
        re.compile(
            r"سابقه|مدرک|شرایط|تجربه|لازمه|نیاز"
            r"|\b(?:experience|requirements?|qualifications?|degree|certificate|need to have)\b"
        ),
    ),
    (
        "benefits",
        re.compile(
            r"ناهار|نهار|غذا|سرویس|پاداش|مزایا|عیدی|اضافه کار|بن"
            r"|\b(?:lunch|meals?|food|shuttle|bonus|benefits?|perks?|overtime)\b"
        ),
    ),
    (
        "headcount",
        re.compile(
            r"چند نفر|چند تا نیرو|ظرفیت|\b(?:how many people|how many positions|openings)\b"
        ),
    ),
)
_QUESTION_WORDS = re.compile(
    r"(?<![\w])(آیا|چند|چقدر|کجا|کی|کجاست|چه|چی|چطور|چرا|چگونه|چیه|چیست|کدوم|کدام|میشه بگید|می شه بگید|بپرسم|سوال)(?:ه|یه)?(?![\w])"
    r"|^(?:is|are|do|does|did|can|could|will|would|what|when|where|which|who|how|why)\b"
)


def is_question(text: str) -> bool:
    norm = loose(text)
    return "؟" in text or "?" in text or bool(_QUESTION_WORDS.search(norm))


def topic_of(question: str) -> str | None:
    norm = loose(question)
    for topic, pattern in _TOPICS:
        if pattern.search(norm):
            return topic
    return None


def answer(sheet: FactSheet, question: str) -> FaqAnswer:
    best = max(sheet.extra, key=lambda e: similarity(e.question, question), default=None)
    if best is not None and similarity(best.question, question) >= SIMILAR_QUESTION:
        return FaqAnswer(True, "extra", best.answer)
    topic = topic_of(question)
    text = _from_facts(sheet, topic)
    return FaqAnswer(text is not None, topic, text or "")


def _from_facts(sheet: FactSheet, topic: str | None) -> str | None:
    match topic:
        case "address":
            where = sheet.location_text or "the workplace"
            return (
                "The exact address is only shared with people invited to an interview. "
                f"Location: {where}."
            )
        case "insurance":
            if sheet.insurance is None:
                return None
            return (
                "Yes, it includes insurance."
                if sheet.insurance
                else "This job doesn't include insurance."
            )
        case "salary":
            if not sheet.show_salary:
                return "The pay is discussed at the interview."
            if sheet.salary_text and not sheet.salary_text.startswith(SALARY_NOT_STATED):
                return f"Pay: {sheet.salary_text}."
            return None
        case "hours":
            return f"Days and hours: {sheet.days_hours}." if sheet.days_hours else None
        case "location":
            return f"Location: {sheet.location_text}." if sheet.location_text else None
        case "start":
            return f"Start: {sheet.start}." if sheet.start else None
        case "duties":
            return "Duties: " + "; ".join(sheet.duties) + "." if sheet.duties else None
        case "employment":
            if not sheet.employment_type:
                return None
            return f"This is a {EMPLOYMENT_LABELS[sheet.employment_type]} job."
        case "requirements":
            return (
                "Requirements: " + "; ".join(sheet.requirements) + "."
                if sheet.requirements
                else None
            )
        case "benefits":
            return "Benefits: " + "; ".join(sheet.benefits) + "." if sheet.benefits else None
        case "headcount":
            return f"Openings: {sheet.headcount}."
        case _:
            return None


ASK_OWNER = "That isn't in the job details yet; I'll ask the employer and let you know."


def grounded(sheet: FactSheet, reply: str) -> bool:
    text = reply.strip()
    if not text or len(text) > 400:
        return False
    known = set(re.findall(r"\d+", to_ascii_digits(sheet.text()))) | {str(sheet.headcount)}
    if not set(re.findall(r"\d+", to_ascii_digits(text))) <= known:
        return False
    return not bias.check(text) and not abuse.detect(text).blocked
