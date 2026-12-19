import re
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any

from niroo_domain import bias, disclosures
from niroo_domain.intake import HireNeeds
from niroo_domain.text import find_numbers, loose, parse_toman_amounts, rial_to_toman

MIN_QUESTIONS = 3
MAX_QUESTIONS = 6


class QType(StrEnum):
    YES_NO = "yes_no"
    CHOICE = "choice"
    NUMBER = "number"
    TEXT = "text"


@dataclass(slots=True)
class QuestionSpec:
    key: str
    order: int
    text: str
    type: QType
    criterion: str
    options: list[str] = field(default_factory=list)
    voice_allowed: bool = True
    weight: int = 1
    expect: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["type"] = self.type.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> QuestionSpec:
        known = set(cls.__dataclass_fields__)
        values = {k: v for k, v in data.items() if k in known}
        values["type"] = QType(values["type"])
        return cls(**values)


COMMUTE_OPTIONS = ["Under 15 minutes", "15–30 minutes", "30 minutes to an hour", "Over an hour"]
START_OPTIONS = ["This week", "Within two weeks", "More than two weeks"]


def _article(word: str) -> str:
    return "an" if word[:1].lower() in "aeiou" else "a"


def generate(needs: HireNeeds) -> list[QuestionSpec]:
    role = (needs.role_title or "this job").lower()
    specs: list[QuestionSpec] = []
    if needs.skill_key and needs.skill_question:
        specs.append(
            QuestionSpec(
                "skill",
                0,
                needs.skill_question,
                QType.YES_NO,
                f"skill:{needs.skill_key}",
                weight=2,
                expect={"yes": True},
            )
        )
    min_years = needs.experience_min_years or 0
    specs.append(
        QuestionSpec(
            "experience",
            0,
            f"How many years have you worked as {_article(role)} {role}?"
            if needs.role_title
            else "How many years of relevant work experience do you have?",
            QType.NUMBER,
            "experience",
            weight=2 if min_years else 1,
            expect={"min_years": min_years},
        )
    )
    if needs.schedule.label():
        specs.append(
            QuestionSpec(
                "schedule",
                0,
                f"Can you work {needs.schedule.label()}?",
                QType.YES_NO,
                "schedule",
                weight=3,
                expect={"yes": True},
            )
        )
    if needs.area or needs.city:
        place = needs.area or needs.city
        specs.append(
            QuestionSpec(
                "commute",
                0,
                f"About how long would it take you to get to {place}?",
                QType.CHOICE,
                "location",
                options=list(COMMUTE_OPTIONS),
                expect={"good": [0, 1], "partial": [2]},
            )
        )
    if needs.salary.min_rial is not None and not needs.salary.negotiable:
        top = needs.salary.max_rial or needs.salary.min_rial
        specs.append(
            QuestionSpec(
                "salary",
                0,
                "What monthly pay are you expecting? (e.g. 16 million toman)",
                QType.NUMBER,
                "salary",
                expect={"max_rial": top},
            )
        )
    specs.append(
        QuestionSpec(
            "start",
            0,
            "When could you start?",
            QType.CHOICE,
            "start",
            options=list(START_OPTIONS),
            expect={"good": [0, 1], "partial": [2]},
        )
    )
    specs = specs[:MAX_QUESTIONS]
    for index, spec in enumerate(specs, start=1):
        spec.order = index
    return specs


@dataclass(frozen=True, slots=True)
class QuestionProblem:
    code: str
    detail: str


def validate(specs: list[QuestionSpec]) -> list[QuestionProblem]:
    problems: list[QuestionProblem] = []
    if not MIN_QUESTIONS <= len(specs) <= MAX_QUESTIONS:
        problems.append(
            QuestionProblem(
                "question-count", f"between {MIN_QUESTIONS} and {MAX_QUESTIONS} questions"
            )
        )
    keys = [s.key for s in specs]
    if len(set(keys)) != len(keys):
        problems.append(QuestionProblem("duplicate-key", "question keys must be unique"))
    for spec in specs:
        flags = bias.check(spec.text + " " + " ".join(spec.options))
        if flags:
            problems.append(
                QuestionProblem("discriminatory-request", f"{spec.key}: {flags[0].span}")
            )
        if spec.type is QType.CHOICE and len(spec.options) < 2:
            problems.append(QuestionProblem("choice-options", f"{spec.key}: at least two options"))
    return problems


@dataclass(frozen=True, slots=True)
class Extraction:
    structured: Any
    confident: bool
    display: str

    @property
    def ambiguous(self) -> bool:
        return not self.confident


_YES = re.compile(
    r"(?<![\w])(بله|بلی|آره|اره|آری|هست|هستم|دارم|دارم|میتونم|می تونم|می توانم|میتوانم|حتما|حتماً|اوکی|ok|okay|yes|بلدم|کار کردم|کار کرده ام|آزادم|مشکلی نیست|مشکل ندارم|صد در صد|اوهوم|البته|چرا که نه|قبول"
    r"|yeah|yep|yup|sure|of course|definitely|absolutely|certainly|i can|i have|i do|i am|i'm free|correct|fine|alright)(?![\w])"
)
_NO = re.compile(
    r"(?<![\w])(نه|خیر|نخیر|ندارم|نمیتونم|نمی تونم|نمی توانم|نمیتوانم|بلد نیستم|کار نکردم|کار نکرده ام|آزاد نیستم|نیستم|no|nope|متاسفانه|نمیشه|نمی شه|نمی شود|هرگز"
    r"|not really|i can't|i cannot|i can not|i don't|i do not|i haven't|i have not|never|unfortunately|nah)(?![\w])"
)
_PARTIAL = re.compile(
    r"(?<![\w])(یه کم|یک کم|کمی|تا حدودی|بعضی روزها|بعضی وقتا|بعضی وقت ها|فقط بعضی|نیمه"
    r"|sometimes|some days|a bit|a little|partly|partially|kind of|sort of|not always)(?![\w])"
)
_ZERO = re.compile(
    r"(?<![\w])(ندارم|هیچ|هیچی|صفر|بدون سابقه|تازه کار|نه|خیر|اولین بارمه|اولین بار"
    r"|none|nothing|zero|no experience|first time|never|no)(?![\w])"
)
_HARMLESS_NO = re.compile(r"\b(?:no problem|not a problem|no worries|no issue)\b")
_ORDINALS = {
    "اول": 0,
    "اولی": 0,
    "یکم": 0,
    "دوم": 1,
    "دومی": 1,
    "سوم": 2,
    "سومی": 2,
    "چهارم": 3,
    "چهارمی": 3,
    "first": 0,
    "1st": 0,
    "second": 1,
    "2nd": 1,
    "third": 2,
    "3rd": 2,
    "fourth": 3,
    "4th": 3,
}


def extract(spec: QuestionSpec, text: str, *, withhold: bool = True) -> Extraction:
    norm = loose(disclosures.withhold(text) if withhold else text)
    if not norm:
        return Extraction(None, False, "")
    match spec.type:
        case QType.YES_NO:
            return _yes_no(norm)
        case QType.NUMBER:
            return _salary(norm) if spec.criterion == "salary" else _years(norm)
        case QType.CHOICE:
            return _choice(spec, norm)
        case _:
            return Extraction(norm[:500], True, norm[:500])


def from_model(spec: QuestionSpec, data: Mapping[str, Any]) -> Extraction | None:
    if data.get("confident") is not True or data.get("is_question") is True:
        return None
    match spec.type:
        case QType.YES_NO:
            value = data.get("value_bool")
            if isinstance(value, bool):
                return Extraction(value, True, "Yes" if value else "No")
        case QType.NUMBER:
            value = data.get("value_number")
            if isinstance(value, int | float) and not isinstance(value, bool):
                if spec.criterion == "salary" and 1_000_000 <= value <= 500_000_000:
                    toman = int(value)
                    return Extraction(toman * 10, True, f"{toman / 1_000_000:g}M toman")
                if spec.criterion != "salary" and 0 <= value <= 50:
                    return Extraction(float(value), True, _years_label(float(value)))
        case QType.CHOICE:
            choice = data.get("value_choice")
            if isinstance(choice, str) and choice in spec.options:
                return Extraction(spec.options.index(choice), True, choice)
        case _:
            text = str(data.get("value_text") or "").strip()
            if text and not bias.check(text):
                return Extraction(text[:500], True, text[:500])
    return None


def _yes_no(norm: str) -> Extraction:
    norm = _HARMLESS_NO.sub("ok", norm)
    if _PARTIAL.search(norm):
        return Extraction("partial", True, "Partly")
    no, yes = bool(_NO.search(norm)), bool(_YES.search(norm))
    if no and re.search(r"(?<![\w])(?:نه|no)\s*(?:،|,)?\s*(?:ولی|اما|but)(?![\w])", norm):
        return Extraction("partial", True, "Partly")
    if no and not yes:
        return Extraction(False, True, "No")
    if yes and not no:
        return Extraction(True, True, "Yes")
    return Extraction(None, False, norm[:120])


def _years(norm: str) -> Extraction:
    match = re.search(r"(\d+(?:\.\d+)?)\s*(سال|ماه|years?|yrs?|months?)\b", norm)
    if match:
        value = float(match.group(1))
        months = match.group(2) == "ماه" or match.group(2).startswith("month")
        years = round(value / 12, 2) if months else value
        return Extraction(years, True, _years_label(years))
    numbers = [n for n in find_numbers(norm) if n.value <= 50]
    if numbers:
        tail = norm[numbers[0].end : numbers[0].end + 8]
        unit_months = "ماه" in tail or "month" in tail
        years = round(numbers[0].value / 12, 2) if unit_months else numbers[0].value
        return Extraction(years, True, _years_label(years))
    if _ZERO.search(norm):
        return Extraction(0.0, True, "No experience")
    return Extraction(None, False, norm[:120])


def _years_label(years: float) -> str:
    if years == 0:
        return "No experience"
    if years < 1:
        months = round(years * 12)
        return f"{months} month{'s' if months != 1 else ''}"
    return f"{years:g} year{'s' if years != 1 else ''}"


def _salary(norm: str) -> Extraction:
    amounts = parse_toman_amounts(norm)
    if amounts:
        toman = amounts[0]
        return Extraction(toman * 10, True, f"{toman / 1_000_000:g}M toman")
    if re.search(
        r"توافقی|فرقی نمی ?کنه|هرچی|هر چی|مهم نیست|\b(?:negotiable|doesn'?t matter|whatever|flexible|open)\b",
        norm,
    ):
        return Extraction("negotiable", True, "Negotiable")
    return Extraction(None, False, norm[:120])


def _choice(spec: QuestionSpec, norm: str) -> Extraction:
    for index, option in enumerate(spec.options):
        if loose(option) in norm:
            return Extraction(index, True, option)
    digit = re.fullmatch(r"\s*(?:گزینه\s*|option\s*|number\s*)?(\d)\s*", norm)
    if digit and 1 <= int(digit.group(1)) <= len(spec.options):
        index = int(digit.group(1)) - 1
        return Extraction(index, True, spec.options[index])
    for word, index in _ORDINALS.items():
        if re.fullmatch(
            rf"(?:گزینه\s*|the\s+)?{word}(?:\s*(?:رو|را|گزینه|one|option))?", norm.strip()
        ) and index < len(spec.options):
            return Extraction(index, True, spec.options[index])
    if spec.key == "commute":
        return _commute(spec, norm)
    if spec.key == "start":
        return _start(spec, norm)
    return Extraction(None, False, norm[:120])


def _commute(spec: QuestionSpec, norm: str) -> Extraction:
    numbers = find_numbers(norm)
    if not numbers:
        if re.search(
            r"نزدیک|پیاده|همین اطراف|محله|کنار|\b(?:near|nearby|close|walking distance|around the corner|next door)\b",
            norm,
        ):
            return Extraction(0, True, spec.options[0])
        if re.search(r"دور|\bfar\b", norm):
            return Extraction(3, True, spec.options[3])
        return Extraction(None, False, norm[:120])
    value = numbers[0].value
    tail = norm[numbers[0].end : numbers[0].end + 8]
    minutes = value * 60 if "ساعت" in tail or "hour" in tail else value
    head = norm[max(0, numbers[0].start - 12) : numbers[0].start]
    if re.search(r"کمتر از|زیر|\b(?:under|less than|below)\s*$", head):
        index = 0 if minutes <= 15 else 1 if minutes <= 30 else 2 if minutes <= 60 else 3
        return Extraction(index, True, f"Under {round(minutes)} minutes")
    if re.search(r"بیشتر از|بالای|\b(?:over|more than|above)\s*$", head):
        index = 0 if minutes < 15 else 1 if minutes < 30 else 2 if minutes < 60 else 3
        return Extraction(index, True, f"Over {round(minutes)} minutes")
    index = 0 if minutes < 15 else 1 if minutes <= 30 else 2 if minutes <= 60 else 3
    return Extraction(index, True, f"About {round(minutes)} minutes")


def _start(spec: QuestionSpec, norm: str) -> Extraction:
    if re.search(
        r"فوری|همین الان|فردا|امروز|از شنبه|این هفته|همین هفته|هر وقت|هر زمان|آماده ام|آماده‌ام|آمادم|پس فردا"
        r"|\b(?:now|right away|immediately|today|tomorrow|this week|asap|any ?time|ready|straight away)\b",
        norm,
    ):
        return Extraction(0, True, spec.options[0])
    if re.search(r"(?:یک|یه|1|دو|2)\s*هفته", norm) or re.search(
        r"هفته ی? بعد|هفته دیگه|ده روز|\b(?:next week|in a week|in two weeks|1 week|2 weeks|two weeks|ten days)\b",
        norm,
    ):
        return Extraction(1, True, spec.options[1])
    if re.search(
        r"ماه|سه هفته|3 هفته|بعد از عید|بعدا|\b(?:month|three weeks|3 weeks|later)\b", norm
    ):
        return Extraction(2, True, spec.options[2])
    return Extraction(None, False, norm[:120])


def follow_up(spec: QuestionSpec) -> str:
    match spec.type:
        case QType.YES_NO:
            return "Please answer “yes” or “no”."
        case QType.NUMBER:
            return "Please just write a number (e.g. “2 years” or “16 million”)."
        case QType.CHOICE:
            numbered = ", ".join(f"{i}) {o}" for i, o in enumerate(spec.options, start=1))
            return f"Please pick one of these: {numbered}"
        case _:
            return "Could you tell me a bit more?"


def salary_label(rial: int) -> str:
    return f"{rial_to_toman(rial) / 1_000_000:g}M toman"
