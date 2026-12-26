import pytest
from hypothesis import given
from hypothesis import strategies as st

from niroo_domain import text


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("۱۲۳", "123"),
        ("٤٥٦", "456"),
        ("كيك", "کیک"),
        ("مي‌خوام", "می‌خوام"),
        ("سلام   دنیا", "سلام دنیا"),
        ("ـــسلامـــ", "سلام"),
        ("می ‌ خوام", "می خوام"),
    ],
)
def test_normalize(raw: str, expected: str) -> None:
    assert text.normalize(raw) == expected


@given(st.integers(min_value=0, max_value=10**9))
def test_digits_round_trip(value: int) -> None:
    assert text.to_ascii_digits(text.to_fa_digits(value)) == str(value)


@given(st.text())
def test_normalize_is_idempotent(raw: str) -> None:
    once = text.normalize(raw)
    assert text.normalize(once) == once


@pytest.mark.parametrize(
    ("phrase", "value"),
    [
        ("دو میلیون و پانصد هزار", 2_500_000),
        ("۲ و نیم", 2.5),
        ("15 میلیون", 15_000_000),
        ("بیست و پنج", 25),
        ("چهار", 4),
        ("نه سال", 9),
        ("سیصد و بیست", 320),
        ("۳.۵", 3.5),
        ("۲/۵ سال", 2.5),
        ("یک میلیارد", 1_000_000_000),
    ],
)
def test_parse_number(phrase: str, value: float) -> None:
    assert text.parse_number(phrase) == value


def test_bare_no_is_not_nine() -> None:
    assert text.parse_number("نه") is None
    assert text.parse_number("نه، ممنون") is None


def test_find_numbers_multiple() -> None:
    values = [n.value for n in text.find_numbers("از ۴ تا ۷ و بعد دو تا")]
    assert values == [4, 7, 2]


def test_find_numbers_stops_at_digit_after_word() -> None:
    values = [n.value for n in text.find_numbers("بیست 5")]
    assert values == [20, 5]


def test_find_numbers_with_nine_in_sequence() -> None:
    assert [n.value for n in text.find_numbers("بیست و نه")] == [29]


@pytest.mark.parametrize(
    ("phrase", "amounts"),
    [
        ("۱۵ تا ۱۸ میلیون", [15_000_000, 18_000_000]),
        ("حقوق ۲۰ میلیون تومان", [20_000_000]),
        ("150000000 ریال", [15_000_000]),
        ("۸۵۰ هزار", [850_000]),
        ("ساعت ۲", [2_000_000]),
        ("یه آشپز با بیمه", []),
        ("a cook with insurance", []),
        ("fifteen million toman", [15_000_000]),
    ],
)
def test_parse_toman_amounts(phrase: str, amounts: list[int]) -> None:
    assert text.parse_toman_amounts(phrase) == amounts


def test_money_helpers() -> None:
    assert text.toman_to_rial(1_490_000) == 14_900_000
    assert text.rial_to_toman(14_900_000) == 1_490_000
    assert text.format_toman(150_000_000) == "15M toman"
    assert text.format_toman(155_000_000) == "15.5M toman"
    assert text.format_toman(172_000_000) == "17.2M toman"
    assert text.format_toman(8_500_000) == "850,000 toman"
    assert text.format_toman_range(150_000_000, 180_000_000) == "15–18M toman"
    assert text.format_toman_range(150_000_000, None) == "15M toman"
    assert text.format_toman_range(8_500_000, 150_000_000) == "850,000 toman – 15M toman"


@pytest.mark.parametrize(
    "raw",
    [
        "09121234567",
        "۰۹۱۲۱۲۳۴۵۶۷",
        "+989121234567",
        "989121234567",
        "00989121234567",
        "0912 123 4567",
        "0912-123-4567",
    ],
)
def test_normalize_phone(raw: str) -> None:
    assert text.normalize_phone(raw) == "+989121234567"


def test_invalid_phone() -> None:
    assert text.normalize_phone("02112345678") is None
    assert text.normalize_phone("hello") is None


def test_find_and_mask_phone() -> None:
    assert text.find_phone("my number is 0912 123 4567") == "+989121234567"
    assert text.find_phone("شماره‌ام ۰۹۱۲ ۱۲۳ ۴۵۶۷ است") == "+989121234567"
    assert text.find_phone("I don't have one") is None
    assert text.mask_phone("+989121234567") == "0912•••4567"


def test_hash_phone_is_keyed_and_stable() -> None:
    a = text.hash_phone("+989121234567", b"pepper")
    assert a == text.hash_phone("+989121234567", b"pepper")
    assert a != text.hash_phone("+989121234567", b"other")
    assert len(a) == 64


@pytest.mark.parametrize(
    ("full", "short"),
    [
        ("Sara Karimi", "Sara K."),
        ("Ali", "Ali"),
        ("  ", "Candidate"),
        ("Mohammad Hossein Rezaei", "Mohammad R."),
        ("سارا کریمی", "سارا ک."),
    ],
)
def test_display_name(full: str, short: str) -> None:
    assert text.display_name(full) == short


def test_similarity() -> None:
    assert text.similarity("ناهار می‌دهید؟", "ناهار میدید؟") > 0
    assert text.similarity("ناهار هست؟", "ناهار هست؟") == 1.0
    assert text.similarity("و", "به") == 0.0
    assert text.tokens("سلام، خوبی؟") == ["سلام", "خوبی"]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("مسئول  صندوق", "مسئول صندوق"),
        ("مائده رئیسی", "مائده رئیسی"),
        ("مؤسسه‌ی رأی", "مؤسسه‌ی رأی"),
        ("شیفت ۲ عصر", "شیفت ۲ عصر"),
        ("اصلاً", "اصلاً"),
        ("كيك پز", "کیک پز"),
        ("ـــسلامـــ", "سلام"),
        ("می ‌ خوام", "می خوام"),
        ("مي‌‌خوام", "می‌خوام"),
        ("  Night   barista ", "Night barista"),
    ],
)
def test_clean_keeps_what_people_wrote(raw: str, expected: str) -> None:
    assert text.clean(raw) == expected
    assert text.clean(text.clean(raw)) == expected


def test_search_folds_what_display_keeps() -> None:
    assert text.normalize("مسئول ۲") == "مسیول 2"
    assert text.loose(text.clean("مائده رئیسی")) == text.loose("مايده رييسي")
