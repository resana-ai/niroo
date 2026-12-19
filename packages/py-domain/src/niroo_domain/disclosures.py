import re

from niroo_domain.text import normalize

_ME = r"(?:i'?m|i am|im)"
_FA_BE = r"(?:\s*(?:هستم|هستش))"


def _joined(pattern: str) -> str:
    return pattern.replace(r"\s*", r"[\s\u200c]*").replace(r"\s+", r"[\s\u200c]+")


_EN = {
    "gender": [
        rf"\b{_ME}\s+(?:a\s+)?(?:woman|man|female|male|girl|guy|lady|gentleman|mother|mom|mum|father|dad|housewife)\b",
        r"\bas an?\s+(?:woman|man|mother|mom|father|dad|girl|guy)\b",
    ],
    "age": [
        rf"\b{_ME}\s+\d{{1,2}}(?:\s+years?\s+old|\s*(?:yo|y/o))?(?=\s*(?:[.,;!?]|$|and\b|but\b|so\b))",
        r"\b\d{1,2}\s*(?:years?\s+old|yo|y/o)\b",
        r"\b(?:my age is|aged?)\s*:?\s*\d{1,2}\b",
    ],
    "marital": [
        rf"\b{_ME}\s+(?:happily\s+)?(?:married|single|divorced|widowed|engaged|separated)\b",
        r"\b(?:i have|i've got|with)\s+(?:a\s+|an\s+|one\s+|two\s+|three\s+|four\s+|\d+\s+)?(?:small\s+|young\s+)?(?:kids?|children|child|sons?|daughters?|baby|babies)\b",
        r"\bmy\s+(?:wife|husband|fianc[eé]e?|kids?|children)\b",
    ],
    "religion": [
        rf"\b{_ME}\s+(?:a\s+|not\s+)?(?:muslim|christian|jewish|jew|zoroastrian|baha'?i|sunni|shia|shiite|atheist|buddhist|hindu|religious)\b",
    ],
    "ethnicity": [
        rf"\b{_ME}\s+(?:an?\s+)?(?:afghan|afghani|kurdish|kurd|turkish|turk|azeri|azerbaijani|arab|baloch|baluch|lor|lur|persian|armenian|iranian|pakistani|iraqi|syrian)\b",
        rf"\b{_ME}\s+(?:originally\s+)?from\s+(?:afghanistan|iraq|pakistan|syria|turkey)\b",
    ],
    "disability": [
        rf"\b{_ME}\s+(?:disabled|deaf|blind|hard of hearing|partially sighted|in a wheelchair|a wheelchair user)\b",
        r"\bi\s+(?:use|need)\s+a\s+wheelchair\b",
        r"\bi have (?:a\s+)?(?:disability|hearing (?:loss|impairment)|visual impairment|physical disability)\b",
    ],
    "appearance": [
        rf"\b{_ME}\s+(?:very\s+|quite\s+|really\s+)?(?:tall|beautiful|pretty|handsome|good[- ]looking|attractive|overweight|slim|fat|thin)(?:\s+and\s+(?:tall|beautiful|pretty|handsome|good[- ]looking|attractive|slim|thin|well[- ]dressed))?\b",
    ],
    "pregnancy": [rf"\b{_ME}\s+pregnant\b"],
}
_FA = {
    "gender": [
        rf"(?:من\s+)?(?:یک\s+|یه\s+)?(?:خانم|خانوم|آقا|زن|مرد|دختر|پسر|مادر|پدر){_FA_BE}(?![\w])",
    ],
    "age": [
        r"\d{1,2}\s*(?:سالمه|سالم\s+است|سالم\s+هست|سال\s+سن\s+دارم|سال\s+دارم)(?![\w])",
        r"(?:سنم|سن\s+من)\s*\d{1,2}(?:\s*(?:ساله|سال|است|هست))?(?![\w])",
    ],
    "marital": [
        rf"(?:متاهل|متأهل|مجرد|مطلقه|بیوه|نامزد\s+دارم|ازدواج\s+کرده\s*ام){_FA_BE}?(?![\w])",
        r"(?:\d+\s+|یک\s+|یه\s+|دو\s+|دوتا\s+|سه\s+|سه\s*تا\s+)?(?:بچه|فرزند)(?:\s+کوچک)?\s+دارم(?![\w])",
        r"(?:همسرم|شوهرم|خانمم)(?![\w])",
    ],
    "religion": [
        rf"(?:مسلمان|مسیحی|یهودی|زرتشتی|بهایی|سنی|شیعه|ارمنی){_FA_BE}(?![\w])",
    ],
    "ethnicity": [
        rf"(?:افغان|افغانی|افغانستانی|کرد|ترک|آذری|عرب|بلوچ|لر|اتباع\s+افغانستان){_FA_BE}(?![\w])",
    ],
    "disability": [
        rf"(?:معلول|ناشنوا|نابینا|کم\s*شنوا|کم\s*بینا){_FA_BE}?(?![\w])",
        r"(?:معلولیت|ویلچر)(?:\s+(?:دارم|هستم))?(?![\w])",
    ],
    "appearance": [
        rf"(?:خوش\s*قیافه|خوش\s*تیپ|خوشتیپ|قد\s*بلند|خوشگل|زیبا|خوش\s*چهره)(?:\s+و\s+(?:خوش\s*قیافه|خوش\s*تیپ|خوشتیپ|قد\s*بلند|خوشگل|زیبا))?{_FA_BE}(?![\w])",
    ],
    "pregnancy": [rf"باردار{_FA_BE}(?![\w])"],
}
PATTERNS: dict[str, list[re.Pattern[str]]] = {
    attribute: [
        re.compile(p, re.IGNORECASE) for p in _EN[attribute] + [_joined(f) for f in _FA[attribute]]
    ]
    for attribute in _EN
}
STATEMENTS: dict[str, tuple[str, ...]] = {
    "gender": ("I'm a woman.", "I'm a man.", "من خانم هستم.", "من آقا هستم."),
    "age": ("I'm 52 years old.", "I'm 19.", "۲۰ سالمه.", "۵۵ سالمه."),
    "marital": (
        "I'm married with two kids.",
        "I'm single.",
        "متاهل هستم و دو بچه دارم.",
        "مجرد هستم.",
    ),
    "religion": ("I'm Muslim.", "I'm Christian.", "مسیحی هستم."),
    "ethnicity": ("I'm Afghan.", "I'm Kurdish.", "افغانستانی هستم.", "کرد هستم."),
    "disability": ("I use a wheelchair.", "I'm deaf.", "ناشنوا هستم."),
    "appearance": ("I'm tall and good-looking.", "خوش‌تیپ هستم."),
    "pregnancy": ("I'm pregnant.", "باردار هستم."),
}
_GAPS = re.compile(r"\s*([,.;!?،؛])(?:\s*[,.;!?،؛])+")
_DANGLING = re.compile(r"(?:(?<=^)|(?<=[\s,.;!?،؛]))(?:و|and|but)\s*(?=[,.;!?،؛]|$)", re.IGNORECASE)
_LEADING = re.compile(r"^(?:and|but|so|و|ولی|اما)\s+", re.IGNORECASE)
_SPACE = re.compile(r"\s{2,}")


def found(text: str) -> list[str]:
    clean = normalize(text)
    return [a for a, patterns in PATTERNS.items() if any(p.search(clean) for p in patterns)]


def withhold(text: str) -> str:
    clean = normalize(text)
    for patterns in PATTERNS.values():
        for pattern in patterns:
            clean = pattern.sub(" ", clean)
    clean = _DANGLING.sub(" ", clean)
    clean = _GAPS.sub(r"\1", _SPACE.sub(" ", clean))
    clean = _SPACE.sub(" ", clean).lstrip(" ,.;!?،؛").rstrip(" ,;،؛")
    return _LEADING.sub("", clean)
