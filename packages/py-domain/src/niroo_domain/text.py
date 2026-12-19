import hashlib
import hmac
import re
import unicodedata
from dataclasses import dataclass

ZWNJ = "‌"
_FA_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
_AR_DIGITS = "٠١٢٣٤٥٦٧٨٩"
_TO_ASCII = str.maketrans(_FA_DIGITS + _AR_DIGITS, "0123456789" * 2)
_TO_FA = str.maketrans("0123456789", _FA_DIGITS)
_LETTERS = str.maketrans(
    {
        "’": "'",
        "‘": "'",
        "ي": "ی",
        "ى": "ی",
        "ئ": "ی",
        "ك": "ک",
        "ة": "ه",
        "ۀ": "ه",
        "أ": "ا",
        "إ": "ا",
        "ٱ": "ا",
        "ؤ": "و",
        "ـ": "",
        "‍": "",
        "‎": "",
        "‏": "",
        " ": " ",
        "٬": ",",
        "،": "،",
        "٫": ".",
    }
)
_DIACRITICS = re.compile("[ً-ٰٟ]")
_SPACES = re.compile(r"[ \t]+")
_ZWNJ_RUNS = re.compile(f"{ZWNJ}+")
_ZWNJ_AROUND_SPACE = re.compile(f" ?{ZWNJ} ?")


def to_ascii_digits(text: str) -> str:
    return text.translate(_TO_ASCII)


def to_fa_digits(text: str | int | float) -> str:
    return str(text).translate(_TO_FA)


_KEYBOARD = str.maketrans({"ي": "ی", "ى": "ی", "ك": "ک", "ـ": "", "‍": "", "‎": "", "‏": "", " ": " "})


def clean(text: str) -> str:
    text = unicodedata.normalize("NFC", text).translate(_KEYBOARD)
    text = _ZWNJ_RUNS.sub(ZWNJ, text)
    text = _ZWNJ_AROUND_SPACE.sub(lambda m: " " if " " in m.group(0) else ZWNJ, text)
    return _SPACES.sub(" ", text).strip(f" {ZWNJ}")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = text.translate(_LETTERS)
    text = _DIACRITICS.sub("", text)
    text = to_ascii_digits(text)
    text = _ZWNJ_RUNS.sub(ZWNJ, text)
    text = _ZWNJ_AROUND_SPACE.sub(lambda m: " " if " " in m.group(0) else ZWNJ, text)
    text = _SPACES.sub(" ", text)
    return text.strip()


# What a search ignores: which keyboard wrote a letter, آ or ا, which digits, vowel signs, spaces
# and half-spaces. PostgreSQL's translate() takes the same two strings, so the stored text and the
# question are folded alike; the letters of SEARCH_FROM without a partner are dropped.
_DROPPED = (
    " \t\n-_.,()/\u00a0\u0640\u200b\u200c\u200d\u200e\u200f\u060c"
    "\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652\u0670"
)
SEARCH_FROM = "يىئكةۀأإٱآؤ" + _FA_DIGITS + _AR_DIGITS + _DROPPED
SEARCH_TO = "ییی" + "ک" + "هه" + "اااا" + "و" + "0123456789" * 2
_SEARCH = str.maketrans(SEARCH_FROM[: len(SEARCH_TO)], SEARCH_TO, SEARCH_FROM[len(SEARCH_TO) :])


def search_key(text: str) -> str:
    return unicodedata.normalize("NFC", text).lower().translate(_SEARCH)


def loose(text: str) -> str:
    return normalize(text).replace(ZWNJ, " ").lower()


_UNITS: dict[str, float] = {
    "صفر": 0,
    "یک": 1,
    "یه": 1,
    "دو": 2,
    "سه": 3,
    "چهار": 4,
    "چار": 4,
    "پنج": 5,
    "شش": 6,
    "شیش": 6,
    "هفت": 7,
    "هشت": 8,
    "نه": 9,
    "ده": 10,
    "یازده": 11,
    "دوازده": 12,
    "سیزده": 13,
    "چهارده": 14,
    "پانزده": 15,
    "پونزده": 15,
    "شانزده": 16,
    "شونزده": 16,
    "هفده": 17,
    "هیفده": 17,
    "هجده": 18,
    "هیجده": 18,
    "نوزده": 19,
    "بیست": 20,
    "سی": 30,
    "چهل": 40,
    "پنجاه": 50,
    "شصت": 60,
    "هفتاد": 70,
    "هشتاد": 80,
    "نود": 90,
    "صد": 100,
    "یکصد": 100,
    "دویست": 200,
    "سیصد": 300,
    "چهارصد": 400,
    "پانصد": 500,
    "پونصد": 500,
    "ششصد": 600,
    "هفتصد": 700,
    "هشتصد": 800,
    "نهصد": 900,
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}
_MULTIPLIERS: dict[str, float] = {
    "هزار": 1_000,
    "میلیون": 1_000_000,
    "ملیون": 1_000_000,
    "میلیونی": 1_000_000,
    "م": 1_000_000,
    "میلیارد": 1_000_000_000,
    "k": 1_000,
    "thousand": 1_000,
    "m": 1_000_000,
    "mil": 1_000_000,
    "million": 1_000_000,
    "millions": 1_000_000,
    "billion": 1_000_000_000,
}
_HALF = {"نیم", "نصف", "half"}
_HALF_UNITS = {"سال", "ماه", "ساعت", "میلیون", "year", "years", "month", "months", "hour", "hours"}
_TOKEN = re.compile(r"\d+(?:[./]\d+)?|[^\s\d.,،؛:!?؟()\-/]+")


@dataclass(frozen=True, slots=True)
class NumberMatch:
    value: float
    start: int
    end: int


def _is_number_word(token: str) -> bool:
    return token in _UNITS or token in _HALF


def find_numbers(text: str) -> list[NumberMatch]:
    norm = normalize(text).replace(ZWNJ, " ")
    tokens = [(m.group(0), m.start(), m.end()) for m in _TOKEN.finditer(norm)]
    found: list[NumberMatch] = []
    i = 0
    while i < len(tokens):
        tok, start, _ = tokens[i]
        if _article_unit(tokens, i) and not (i > 0 and _amount_word(tokens[i - 1][0])):
            value, end, j = _and_a_half(tokens, i + 1, 1.0, tokens[i][2])
            found.append(NumberMatch(value, start, end))
            i = max(j, i + 1)
            continue
        is_digit = tok[0].isdigit()
        if not is_digit and not _is_number_word(tok):
            i += 1
            continue
        if tok == "نه" and not _number_context(tokens, i):
            i += 1
            continue
        total = 0.0
        current = 0.0
        end = start
        j = i
        seen = False
        while j < len(tokens):
            word, _w_start, w_end = tokens[j]
            if word[0].isdigit():
                if seen:
                    break
                current += float(word.replace("/", "."))
            elif word in _UNITS:
                if (
                    word == "نه"
                    and seen
                    and tokens[j - 1][0] != "و"
                    and not _number_context(tokens, j)
                ):
                    break
                current += _UNITS[word]
            elif word in _HALF and (
                seen or (j + 1 < len(tokens) and tokens[j + 1][0] in _HALF_UNITS)
            ):
                current += 0.5
            elif word in _HALF and _article_unit(tokens, j + 1):
                current += 0.5
                end = tokens[j + 1][2]
                seen = True
                j += 2
                continue
            elif word in _MULTIPLIERS and seen:
                current = (current or 1) * _MULTIPLIERS[word]
                total += current
                current = 0
            elif (
                word == "و"
                and seen
                and j + 1 < len(tokens)
                and (
                    tokens[j + 1][0][0].isdigit()
                    or tokens[j + 1][0] in _UNITS
                    or tokens[j + 1][0] in _HALF
                )
            ):
                j += 1
                continue
            else:
                break
            seen = True
            end = w_end
            j += 1
        if seen:
            value = total + current
            if value == int(value):
                value, end, j = _and_a_half(tokens, j, value, end)
            found.append(NumberMatch(value, start, end))
        i = max(j, i + 1)
    return found


_ARTICLES = {"a", "an"}
_CURRENCY = {"toman", "tomans", "rial", "rials", "تومان", "تومن", "ریال"}


def _amount_word(word: str) -> bool:
    return (
        word[0].isdigit()
        or word in _HALF
        or word in _UNITS
        or word in _MULTIPLIERS
        or word in _CURRENCY
    )


def _article_unit(tokens: list[tuple[str, int, int]], i: int) -> bool:
    return i + 1 < len(tokens) and tokens[i][0] in _ARTICLES and tokens[i + 1][0] in _HALF_UNITS


def _and_a_half(
    tokens: list[tuple[str, int, int]], j: int, value: float, end: int
) -> tuple[float, int, int]:
    words = [t[0] for t in tokens[j : j + 4]]
    if len(words) >= 3 and words[0] in _HALF_UNITS and words[1] == "و" and words[2] in _HALF:
        return value + 0.5, tokens[j + 2][2], j + 3
    if (
        len(words) >= 4
        and words[0] in _HALF_UNITS
        and words[1:3] == ["and", "a"]
        and words[3] in _HALF
    ):
        return value + 0.5, tokens[j + 3][2], j + 4
    if len(words) >= 3 and words[0] == "and" and words[1] == "a" and words[2] in _HALF:
        return value + 0.5, tokens[j + 2][2], j + 3
    return value, end, j


def _number_context(tokens: list[tuple[str, int, int]], i: int) -> bool:
    neighbours = [tokens[k][0] for k in (i - 1, i + 1) if 0 <= k < len(tokens)]
    return any(
        (n in _UNITS and n != "نه")
        or n in _MULTIPLIERS
        or n in {"سال", "ماه", "تا", "ساعت", "years", "months", "to", "hours"}
        for n in neighbours
    )


def parse_number(text: str) -> float | None:
    numbers = find_numbers(text)
    return numbers[0].value if numbers else None


TOMAN_TO_RIAL = 10


def parse_toman_amounts(text: str) -> list[int]:
    norm = loose(text)
    amounts: list[int] = []
    for match in find_numbers(norm):
        value = match.value
        tail = norm[match.end : match.end + 12]
        if "ریال" in tail or "rial" in tail:
            value = value / TOMAN_TO_RIAL
        elif value < 1000:
            if not re.search(r"\d", norm[match.start : match.end]) and not re.match(
                r"\s*(?:میلیون|تومان|تومن|million|mil|toman|m\b)", tail
            ):
                continue
            value *= 1_000_000
        if value >= 100_000:
            amounts.append(round(value))
    return amounts


def toman_to_rial(toman: int) -> int:
    return toman * TOMAN_TO_RIAL


def rial_to_toman(rial: int) -> int:
    return rial // TOMAN_TO_RIAL


def format_toman(rial: int) -> str:
    toman = rial_to_toman(rial)
    if toman >= 1_000_000:
        return f"{round(toman / 1_000_000, 2):g}M toman"
    return f"{toman:,} toman"


def format_toman_range(low: int, high: int | None) -> str:
    if not high or high == low:
        return format_toman(low)
    first, second = format_toman(low), format_toman(high)
    if first.endswith("M toman") and second.endswith("M toman"):
        return f"{first.removesuffix('M toman')}–{second}"
    return f"{first} – {second}"


_PHONE = re.compile(r"(?:\+?98|0098|0)?(9\d{9})")


def normalize_phone(raw: str) -> str | None:
    digits = re.sub(r"[\s\-()]", "", to_ascii_digits(raw))
    match = _PHONE.fullmatch(digits)
    return f"+98{match.group(1)}" if match else None


def find_phone(text: str) -> str | None:
    match = _PHONE.search(re.sub(r"[\s\-]", "", to_ascii_digits(text)))
    return f"+98{match.group(1)}" if match else None


def mask_phone(e164: str) -> str:
    local = "0" + e164.removeprefix("+98")
    return f"{local[:4]}•••{local[-4:]}"


def hash_phone(e164: str, pepper: bytes) -> str:
    return hmac.new(pepper, e164.encode(), hashlib.sha256).hexdigest()


def display_name(full_name: str) -> str:
    parts = normalize(full_name).replace(ZWNJ, " ").split()
    if not parts:
        return "Candidate"
    if len(parts) == 1:
        return parts[0]
    return f"{parts[0]} {parts[-1][0]}."


def tokens(text: str) -> list[str]:
    return [t for t in re.split(r"[^\w]+", loose(text)) if t]


_STOPWORDS = frozenset(
    [
        "و",
        "در",
        "به",
        "از",
        "که",
        "این",
        "آن",
        "را",
        "با",
        "برای",
        "تا",
        "هم",
        "یا",
        "اما",
        "یک",
        "می",
        "هست",
        "است",
        "هستید",
        "چه",
        "آیا",
        "کار",
        "شما",
        "من",
        "ما",
        "a",
        "an",
        "the",
        "is",
        "are",
        "do",
        "does",
        "you",
        "i",
        "we",
        "to",
        "of",
        "in",
        "for",
        "and",
        "or",
        "this",
        "that",
        "it",
        "there",
        "what",
        "job",
    ]
)


def similarity(a: str, b: str) -> float:
    ta = {t for t in tokens(a) if t not in _STOPWORDS}
    tb = {t for t in tokens(b) if t not in _STOPWORDS}
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)
