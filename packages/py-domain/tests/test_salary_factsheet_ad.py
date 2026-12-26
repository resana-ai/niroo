from datetime import date, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from niroo_domain import ad, factsheet, intake, salary
from niroo_domain.abuse import ANTI_FRAUD_LINE
from niroo_domain.ad import AdOptions, Channel, Tone

TODAY = date(2026, 10, 8)


def _ads(
    count: int,
    city: str = "Shiraz",
    province: str = "Fars",
    base: int = 150_000_000,
    age_days: int = 10,
) -> list[salary.ComparableAd]:
    return [
        salary.ComparableAd(
            city,
            province,
            base + i * 2_000_000,
            base + 30_000_000 + i * 2_000_000,
            TODAY - timedelta(days=age_days),
        )
        for i in range(count)
    ]


def test_suggestion_with_enough_city_ads() -> None:
    result = salary.suggest(_ads(23), city="Shiraz", province="Fars", today=TODAY)
    assert result.sufficient
    assert result.scope is salary.Scope.CITY
    assert result.sample_size == 23
    assert result.min_rial is not None
    assert result.max_rial is not None
    assert result.min_rial < result.max_rial
    assert result.min_rial % salary.ROUND_TO_RIAL == 0
    text = result.text("Barista")
    assert "last 90 days" in text
    assert "based on 23 ads" in text
    assert "Shiraz" in text
    assert "M toman" in text
    data = result.to_dict()
    assert data["sample_size"] == 23
    assert data["source"] == "resana_ads"
    assert data["currency"] == "IRR"


def test_falls_back_to_province_with_label() -> None:
    ads = _ads(5) + _ads(14, city="Marvdasht")
    result = salary.suggest(ads, city="Shiraz", province="Fars", today=TODAY)
    assert result.sufficient
    assert result.scope is salary.Scope.PROVINCE
    assert "Fars province" in result.text("Barista")


def test_insufficient_data_never_suggests_a_number() -> None:
    result = salary.suggest(_ads(14), city="Shiraz", province="Fars", today=TODAY)
    assert not result.sufficient
    assert result.min_rial is None
    text = result.text("Barista")
    assert "don't have enough data" in text
    assert "fewer than 15" in text
    assert "toman" not in text


def test_old_ads_are_ignored() -> None:
    result = salary.suggest(_ads(20, age_days=120), city="Shiraz", province=None, today=TODAY)
    assert not result.sufficient
    assert result.sample_size == 0


def test_identical_salaries_still_make_a_range() -> None:
    ads = [salary.ComparableAd("Yazd", "Yazd", 100_000_000, None, TODAY) for _ in range(15)]
    result = salary.suggest(ads, city="Yazd", province="Yazd", today=TODAY)
    assert result.max_rial == result.min_rial + salary.ROUND_TO_RIAL
    assert ads[0].midpoint == 100_000_000
    assert salary.ComparableAd("Yazd", None, None, None, TODAY).midpoint is None


@given(st.lists(st.floats(min_value=0, max_value=1e9), min_size=1, max_size=50))
def test_percentiles_are_ordered(values: list[float]) -> None:
    assert (
        min(values)
        <= salary.percentile(values, 0.25)
        <= salary.percentile(values, 0.75)
        <= max(values)
    )


def test_percentile_requires_values() -> None:
    with pytest.raises(ValueError):
        salary.percentile([], 0.5)


def _needs() -> intake.HireNeeds:
    state, _ = intake.start(
        "I need an experienced barista for the evening shift in Shiraz, Zand Street"
    )
    for answer in (
        "Saturday to Wednesday, 4 to 10 pm",
        "15 to 18 million with insurance",
        "at least 2 years",
    ):
        intake.answer(state, answer)
    return state.needs


def _sheet() -> factsheet.FactSheet:
    return factsheet.build(_needs(), business_name="Rezaei Cafe")


def test_fact_sheet_build_and_round_trip() -> None:
    sheet = _sheet()
    assert sheet.role_title == "Barista"
    assert "Experience with an espresso machine" in sheet.requirements
    assert "At least 2 years of experience" in sheet.requirements
    assert sheet.location_text == "Zand Street, Shiraz"
    assert sheet.insurance is True
    assert sheet.salary_text == "15–18M toman, with insurance"
    clone = factsheet.FactSheet.from_dict(sheet.to_dict())
    assert clone == sheet
    assert "Barista" in sheet.text()
    hidden = factsheet.build(_needs(), business_name="Rezaei Cafe", show_salary=False)
    assert hidden.salary_text not in hidden.lines()


@pytest.mark.parametrize(
    ("question", "topic", "snippet"),
    [
        ("How much is the pay?", "salary", "15–18M toman"),
        ("Is there insurance?", "insurance", "Yes"),
        ("What are the hours?", "hours", "16:00–22:00"),
        ("Where is it?", "location", "Zand Street"),
        ("Can you give me the exact address?", "address", "invited to an interview"),
        ("When does it start?", "start", "As soon as possible"),
        ("What are the duties?", "duties", "drinks"),
        ("Is it full time?", "employment", "full-time"),
        ("Do I need experience?", "requirements", "2 years"),
        ("Do you give lunch?", "benefits", "Staff meals"),
        ("How many people are you hiring?", "headcount", "1"),
        ("حقوقش چقدره؟", "salary", "15–18M toman"),
        ("بیمه داره؟", "insurance", "Yes"),
    ],
)
def test_faq_answers_only_from_facts(question: str, topic: str, snippet: str) -> None:
    result = factsheet.answer(_sheet(), question)
    assert result.found
    assert result.topic == topic
    assert snippet in result.text


def test_faq_unknown_question_goes_to_owner() -> None:
    result = factsheet.answer(_sheet(), "Do you have parking?")
    assert not result.found
    assert result.text == ""
    assert "ask the employer" in factsheet.ASK_OWNER


def test_faq_extra_facts_answer_similar_questions() -> None:
    sheet = _sheet().with_extra("Do you have parking?", "Yes, there is motorbike parking.")
    result = factsheet.answer(sheet, "do you have parking")
    assert result.found
    assert result.topic == "extra"
    assert "parking" in result.text


def test_faq_missing_facts() -> None:
    empty = factsheet.FactSheet(business_name="x", role_title="y")
    for question in (
        "Is there insurance?",
        "What are the hours?",
        "Where is it?",
        "When does it start?",
        "What are the duties?",
        "Is it full time?",
        "Do I need experience?",
        "Is lunch included?",
        "What's the salary?",
    ):
        assert not factsheet.answer(empty, question).found
    hidden = factsheet.FactSheet(business_name="x", role_title="y", show_salary=False)
    assert factsheet.answer(hidden, "How much is the pay?").text == (
        "The pay is discussed at the interview."
    )
    no_insurance = factsheet.FactSheet(business_name="x", role_title="y", insurance=False)
    assert "doesn't include insurance" in factsheet.answer(no_insurance, "Insurance?").text


def test_question_detection() -> None:
    assert factsheet.is_question("how much is the pay")
    assert factsheet.is_question("حقوق چقدره")
    assert factsheet.is_question("ok?")
    assert not factsheet.is_question("I have 3 years of experience")
    assert factsheet.topic_of("hello") is None


LINK = "https://niroo.resana.ai/j/AB12CD"


def test_ad_variants_respect_limits_and_include_link() -> None:
    variants = ad.write_all(_sheet(), LINK)
    assert set(variants) == {"resana", "channel", "divar", "boards"}
    for name, variant in variants.items():
        assert len(variant.body) <= ad.LIMITS[Channel(name)]
        assert LINK in variant.body
        assert ANTI_FRAUD_LINE in variant.body
    assert len(variants["divar"].title) <= ad.DIVAR_TITLE_LIMIT
    assert variants["resana"].title == "Hiring: Barista"
    assert variants["channel"].to_dict()["channel"] == "channel"


def test_ad_only_uses_fact_sheet_content() -> None:
    sheet = _sheet()
    body = ad.write_all(sheet, LINK)["resana"].body
    assert "15–18M toman" in body
    assert "Zand Street" in body
    assert "Rezaei Cafe" in body
    assert body.count("full-time") + body.count("Full-time") == 2
    assert ad.check(sheet, ad.write_all(sheet, LINK)).ok


def test_ad_options_change_text() -> None:
    sheet = _sheet()
    formal = ad.resana(sheet, LINK, AdOptions(tone=Tone.FORMAL)).body
    assert "is hiring a Barista" in formal
    short = ad.resana(sheet, LINK, AdOptions(short=True)).body
    assert "Duties" not in short
    no_salary = ad.channel(sheet, LINK, AdOptions(show_salary=False)).body
    assert "15–18M toman" not in no_salary
    sheet.headcount = 2
    assert ad.title(sheet) == "Hiring: Barista ×2"


def test_shift_title_and_long_ads_are_shortened() -> None:
    sheet = factsheet.FactSheet(
        business_name="Cafe",
        role_title="Barista",
        days_hours="evening shift",
        duties=["work " * 400],
    )
    assert ad.title(sheet) == "Hiring: Barista (evening shift)"
    fitted = ad.write_all(sheet, LINK)
    assert len(fitted["resana"].body) <= ad.LIMITS[Channel.RESANA]


@pytest.mark.parametrize(
    ("command", "attribute", "value"),
    [
        ("Make it shorter", "short", True),
        ("Longer, with more detail", "short", False),
        ("More formal please", "tone", Tone.FORMAL),
        ("Make it friendlier", "tone", Tone.FRIENDLY),
        ("Show the salary", "show_salary", True),
        ("Hide the salary", "show_salary", False),
        ("کوتاه‌ترش کن", "short", True),
        ("رسمی‌تر بنویس", "tone", Tone.FORMAL),
        ("حقوق رو ننویس", "show_salary", False),
    ],
)
def test_rewrite_commands(command: str, attribute: str, value: object) -> None:
    start = AdOptions(
        tone=Tone.FRIENDLY if value is Tone.FORMAL else Tone.FORMAL,
        short=not value if isinstance(value, bool) else False,
        show_salary=not value if attribute == "show_salary" else True,
    )
    request = ad.parse_rewrite(command, start)
    assert request.understood
    assert getattr(request.options, attribute) == value


def test_rewrite_unknown_command() -> None:
    assert not ad.parse_rewrite("hello", AdOptions()).understood


def test_ad_check_blocks_fraud_and_bias() -> None:
    sheet = factsheet.FactSheet(
        business_name="x",
        role_title="Sales associate",
        requirements=["Women only", "Pay a registration fee first"],
    )
    result = ad.check(sheet)
    assert not result.ok
    assert result.bias_flags
    assert result.abuse.blocked


def test_model_replies_must_stay_grounded_in_facts() -> None:
    sheet = _sheet()
    assert factsheet.grounded(sheet, "Yes, it includes insurance and pays 15–18M toman.")
    assert factsheet.grounded(
        sheet, factsheet.answer(sheet, "How many people are you hiring?").text
    )
    assert not factsheet.grounded(sheet, "It pays 25M toman.")
    assert not factsheet.grounded(sheet, "")
    assert not factsheet.grounded(sheet, "x" * 401)
    assert not factsheet.grounded(sheet, "Men only, sorry.")
    assert not factsheet.grounded(sheet, "Please pay a registration fee first.")
