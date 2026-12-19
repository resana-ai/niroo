import re
from dataclasses import dataclass
from enum import StrEnum

from niroo_domain.text import loose


class Attribute(StrEnum):
    GENDER = "gender"
    AGE = "age"
    MARITAL = "marital"
    ETHNICITY = "ethnicity"
    RELIGION = "religion"
    APPEARANCE = "appearance"
    DISABILITY = "disability"


@dataclass(frozen=True, slots=True)
class BiasFlag:
    attribute: Attribute
    span: str
    reason: str
    alternative: str


_G = r"(?:آقا|آقایان|خانم|خانما|خانم ها|بانوان|بانو|مرد|زن|پسر|دختر|مذکر|مونث|اقا|آقایون)"
_ROLE_WORDS = (
    r"(?:نیروی|نیرو|همکار|فروشنده|منشی|کارمند|گارسون|کارگر|صندوقدار|صندوق دار|باریستا|آشپز|"
    r"پیک|راننده|حسابدار|کارشناس|اپراتور|نظافتچی|مربی|پرسنل|کادر|ویزیتور|انباردار)"
)
_W = r"(?<![\w])"
_E = r"(?![\w])"

_GENDER_EN = r"(?:male|female|men|women|man|woman|guys?|girls?|boys?|lad(?:y|ies)|gentlemen)"
_ENGLISH: tuple[tuple[Attribute, str], ...] = (
    (
        Attribute.GENDER,
        rf"\b(?:only|preferably|must be|ideally|strictly)\s+(?:an?\s+)?(?:[a-z]+\s+)?{_GENDER_EN}\b",
    ),
    (
        Attribute.GENDER,
        r"\b(?:male|female|men|women|ladies|girls|guys|boys)\s+(?:only|preferred|candidates?|applicants?|staff|workers?)\b",
    ),
    (Attribute.GENDER, r"\bno\s+(?:women|men|girls|boys|ladies|guys)\b"),
    (
        Attribute.GENDER,
        r"(?<!\bor )(?<!\band )(?<!/)\b(?:male|female)\b(?!\s*(?:or|and|/)\s*(?:male|female)\b)",
    ),
    (Attribute.GENDER, r"\bgender\b"),
    (Attribute.GENDER, rf"\bare you (?:an?\s+)?{_GENDER_EN}\b"),
    (Attribute.MARITAL, r"\bare you (?:married|single)\b"),
    (
        Attribute.AGE,
        r"\bhow old are you\b|\bwhat(?:'s| is) your age\b|\byour (?:age|date of birth)\b",
    ),
    (
        Attribute.AGE,
        r"\b(?:under|below|over|above|younger than|older than|max(?:imum)?(?: age)?|at least|between|aged)\s*\d+\s*(?:(?:-|to|and)\s*\d+\s*)?(?:years? old|yrs? old|yo|y/o)\b",
    ),
    (Attribute.AGE, r"\b\d+\s*(?:-|to)\s*\d+\s*(?:years? old|yrs? old)\b"),
    (
        Attribute.AGE,
        r"\b(?:under|below|over|above|younger than|older than|no older than|not older than|no younger than|max(?:imum)? age|age limit of|aged?(?: between)?)\s+\d{2}"
        r"(?:\s*(?:-|to|and)\s*\d{2})?\b"
        r"(?!\s*(?:-|to|and)?\s*\d*\s*(?:minutes?|mins?|hours?|hrs?|km|kilomet(?:er|re)s?|meters?|metres?|million|mil|m\b|k\b|thousand|toman|tomans|rial|rials|%|percent|people|candidates|applicants|years? of|days?|weeks?|months?|kg|kilos?|am\b|pm\b|o'?clock|:\d|customers?|guests?|orders?|tables?|cups?|items?|dishes|deliveries|products?|sales|calls?|units?|seats?|shifts?|liters?|litres?))",
    ),
    (Attribute.AGE, r"\b(?:age limit|age range|maximum age|minimum age|age requirement)\b"),
    (
        Attribute.AGE,
        r"\b(?:young|youthful|teenagers?|middle-aged|elderly|recent graduates? only)\b",
    ),
    (
        Attribute.MARITAL,
        r"\b(?:(?:must be|only|preferably)\s+(?:single|married|unmarried)|marital status|(?:no|without) (?:kids|children)|(?:single|married|unmarried) (?:candidates?|applicants?|people|women|men|preferred|only))\b",
    ),
    (
        Attribute.ETHNICITY,
        r"\b(?:no|not)\s+(?:afghans?|foreigners?|immigrants?|refugees?|arabs?|turks?|kurds?|baluchis?)\b",
    ),
    (Attribute.ETHNICITY, r"\b(?:only|preferably)\s+(?:iranians?|locals?|natives?|persians?)\b"),
    (Attribute.ETHNICITY, r"\b(?:ethnicity|nationality|race)\b"),
    (
        Attribute.RELIGION,
        r"\b(?:muslims?|shia|sunni|christians?|armenians?|zoroastrians?|jewish|jews|bahai|baha'i|religious|religion|hijab|chador|devout|prays?)\b",
    ),
    (
        Attribute.APPEARANCE,
        r"\b(?:good[- ]looking|attractive|beautiful|handsome|pretty|slim|overweight|weight limit|minimum height|height requirement|no tattoos?|send (?:a |your )?(?:photo|picture|selfie)|with (?:a )?photo|(?<!neat )(?<!tidy )(?<!clean )(?<!professional )(?<!smart )appearance)\b",
    ),
    (
        Attribute.DISABILITY,
        r"\b(?:no disabilit(?:y|ies)|able[- ]bodied|no handicap(?:ped)?|without disabilit(?:y|ies)|(?:no|not)\s+(?:disabled|handicapped)(?:\s+(?:people|applicants|candidates|persons))?|wheelchair users? (?:can't|cannot|need not))\b",
    ),
)

_RULES: tuple[tuple[Attribute, re.Pattern[str]], ...] = (
    (
        Attribute.GENDER,
        re.compile(rf"{_W}(?:فقط|صرفا|ترجیحا|ترجیحاً|حتما|حتماً|ترجیح با)\s*(?:از\s*)?{_G}{_E}"),
    ),
    (
        Attribute.GENDER,
        re.compile(
            rf"{_W}{_G}\s*(?:باشد|باشه|باشن|باشند|باشید|باشی|میخوام|می خوام|میخواهیم|لازم|نیاز|استخدام|ترجیح){_E}"
        ),
    ),
    (Attribute.GENDER, re.compile(rf"{_W}{_ROLE_WORDS}(?:ی)?\s+{_G}{_E}")),
    (Attribute.GENDER, re.compile(rf"{_W}جنسیت{_E}")),
    (
        Attribute.GENDER,
        re.compile(rf"{_W}(?:خانم ها|آقایان|بانوان)\s+(?:نیایند|تماس نگیرند|مراجعه نکنند){_E}"),
    ),
    (
        Attribute.AGE,
        re.compile(
            rf"{_W}(?:زیر|کمتر از|حداکثر|بالای|بیشتر از|حداقل|بین)\s*\d+\s*(?:تا\s*\d+\s*)?سال(?:ه)?(?!\s*(?:سابقه|تجربه|کار|سابقه ی|کارکرد)){_E}"
        ),
    ),
    (Attribute.AGE, re.compile(rf"{_W}(?:سن|سنی|رده سنی|محدوده سنی|سقف سن|سن حداکثر){_E}")),
    (Attribute.AGE, re.compile(rf"{_W}\d+\s*تا\s*\d+\s*ساله{_E}")),
    (
        Attribute.AGE,
        re.compile(
            rf"{_W}(?:جوان|نوجوان|میانسال|مسن|متولد|دهه هفتادی|دهه هشتادی|دهه شصتی|جوون){_E}"
        ),
    ),
    (
        Attribute.MARITAL,
        re.compile(
            rf"{_W}(?:مجرد|متاهل|متأهل|وضعیت تاهل|وضعیت تأهل|بدون بچه|بچه نداشته|ازدواج نکرده|ازدواج کرده){_E}"
        ),
    ),
    (
        Attribute.ETHNICITY,
        re.compile(
            rf"{_W}(?:اتباع|افغان|افغانی|افغانستانی|عرب|ترک|کرد|لر|بلوچ|ترکمن|گیلک)\s*(?:نباشد|نباشه|نه|ممنوع|باشد|باشه|نمی ?پذیریم|قبول نیست){_E}"
        ),
    ),
    (
        Attribute.ETHNICITY,
        re.compile(rf"{_W}(?:فقط|صرفا|ترجیحا)\s*(?:ایرانی|بومی|اتباع|فارس|ترک|کرد|لر){_E}"),
    ),
    (Attribute.ETHNICITY, re.compile(rf"{_W}(?:بومی|قومیت|ملیت|نژاد){_E}")),
    (
        Attribute.RELIGION,
        re.compile(
            rf"{_W}(?:مسلمان|شیعه|سنی|مسیحی|ارمنی|زرتشتی|یهودی|بهایی|مذهبی|نمازخوان|نماز خوان|اهل نماز|مذهب|دین|محجبه|چادری|متدین){_E}"
        ),
    ),
    (
        Attribute.APPEARANCE,
        re.compile(
            rf"{_W}(?:خوش ?چهره|خوش ?تیپ|خوش ?قیافه|خوش ?سیما|خوش ?اندام|چهره زیبا|ظاهر زیبا|قد ?بلند|قدبلند|کوتاه قد|لاغر|چاق|اضافه وزن|وزن مناسب|حداکثر وزن|قد حداقل|حداقل قد|بدون خالکوبی|بدون تتو|چهره|ظاهر جذاب|عکس|تصویر شخصی|سلفی){_E}"
        ),
    ),
)

_RULES = _RULES + tuple((attribute, re.compile(pattern)) for attribute, pattern in _ENGLISH)

REASONS = {
    Attribute.GENDER: "Gender is never a requirement in Niroo ads or screening; it's unfair and you'd lose good people.",
    Attribute.AGE: "Age isn't a hiring requirement; let's describe the ability the job really needs instead.",
    Attribute.MARITAL: "Marital status has nothing to do with the job, so it's never asked.",
    Attribute.ETHNICITY: "Ethnicity and nationality aren't requirements; if a legal work permit is needed, we say that instead.",
    Attribute.RELIGION: "People's religion and beliefs are never asked about or required.",
    Attribute.APPEARANCE: "Looks and photos are never used in screening; you can ask for a neat appearance and good manners.",
    Attribute.DISABILITY: "Disability isn't a hiring requirement; let's list the tasks the job really needs.",
}
ALTERNATIVES = {
    Attribute.GENDER: "Able to lift 20 kg (only if the job truly needs it)",
    Attribute.AGE: "Able to work on your feet for the whole shift",
    Attribute.MARITAL: "Available on the shift days and hours",
    Attribute.ETHNICITY: "Legal right to work in Iran",
    Attribute.RELIGION: "Follows workplace rules and etiquette",
    Attribute.APPEARANCE: "Neat appearance and respectful with customers",
    Attribute.DISABILITY: "Able to do the core tasks of the job, with reasonable adjustments",
}


def check(text: str) -> list[BiasFlag]:
    norm = loose(text)
    flags: list[BiasFlag] = []
    seen: set[tuple[Attribute, str]] = set()
    for attribute, pattern in _RULES:
        for match in pattern.finditer(norm):
            span = match.group(0).strip()
            if (attribute, span) in seen or _benign(attribute, norm, match):
                continue
            seen.add((attribute, span))
            flags.append(BiasFlag(attribute, span, REASONS[attribute], ALTERNATIVES[attribute]))
    return flags


def _benign(attribute: Attribute, norm: str, match: re.Match[str]) -> bool:
    span = match.group(0)
    after = norm[match.end() : match.end() + 12]
    if attribute is Attribute.GENDER and re.match(r"\s*(?:ی|ای)\s", after) and "آقا" in span:
        return True
    return attribute is Attribute.APPEARANCE and span.strip() == "چهره" and "به چهره" in norm


def is_clean(text: str) -> bool:
    return not check(text)


def strip_flagged(lines: list[str]) -> list[str]:
    return [line for line in lines if is_clean(line)]


def explain(flags: list[BiasFlag]) -> str:
    if not flags:
        return ""
    first = flags[0]
    others = {f.attribute for f in flags[1:]} - {first.attribute}
    extra = " and a few similar conditions" if others else ""
    return (
        f"I won't put “{first.span}”{extra} in the ad or the questions. {first.reason} "
        f"My suggestion: “{first.alternative}”."
    )
