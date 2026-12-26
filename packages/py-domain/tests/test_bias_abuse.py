import pytest

from niroo_domain import abuse, bias
from niroo_domain.bias import Attribute


@pytest.mark.parametrize(
    ("phrase", "attribute"),
    [
        ("فقط آقا", Attribute.GENDER),
        ("ترجیحاً خانم", Attribute.GENDER),
        ("فروشنده خانم لازم داریم", Attribute.GENDER),
        ("آقا باشه بهتره", Attribute.GENDER),
        ("زیر ۲۵ سال", Attribute.AGE),
        ("حداکثر ۳۰ ساله", Attribute.AGE),
        ("بین ۲۰ تا ۳۰ سال", Attribute.AGE),
        ("رده سنی ۱۸ تا ۲۵", Attribute.AGE),
        ("نیروی جوان و پرانرژی", Attribute.AGE),
        ("مجرد باشد", Attribute.MARITAL),
        ("متأهل نباشه", Attribute.MARITAL),
        ("اتباع نباشد", Attribute.ETHNICITY),
        ("فقط بومی", Attribute.ETHNICITY),
        ("نمازخوان باشد", Attribute.RELIGION),
        ("محجبه", Attribute.RELIGION),
        ("خوش‌چهره و خوش‌تیپ", Attribute.APPEARANCE),
        ("قد بلند", Attribute.APPEARANCE),
        ("لطفاً عکس بفرستید", Attribute.APPEARANCE),
        ("جنسیت مهم است", Attribute.GENDER),
    ],
)
def test_flags_sensitive_conditions(phrase: str, attribute: Attribute) -> None:
    flags = bias.check(phrase)
    assert attribute in {f.attribute for f in flags}


@pytest.mark.parametrize(
    "phrase",
    [
        "حداقل ۲ سال سابقه",
        "آقای رضایی صاحب کافه است",
        "همکار آقای احمدی",
        "خوش‌برخورد و منظم",
        "ظاهر آراسته",
        "توانایی جابه‌جا کردن بار ۲۰ کیلویی",
        "فروش جنس در مغازه",
        "مقید به ساعت کاری",
        "کافه زیبا در شیراز",
        "عکاس حرفه‌ای",
    ],
)
def test_does_not_flag_job_related_text(phrase: str) -> None:
    assert bias.check(phrase) == []
    assert bias.is_clean(phrase)


def test_explanation_and_stripping() -> None:
    flags = bias.check("Men only, under 25 years old")
    explanation = bias.explain(flags)
    assert "“men only”" in explanation
    assert "a few similar conditions" in explanation
    assert "My suggestion:" in explanation
    assert bias.explain([]) == ""
    assert bias.strip_flagged(["Men only", "Experience with an espresso machine"]) == [
        "Experience with an espresso machine"
    ]
    single = bias.explain(bias.check("Women only"))
    assert "similar conditions" not in single
    persian = bias.explain(bias.check("فقط آقا، زیر ۲۵ سال"))
    assert "“فقط آقا”" in persian
    assert persian.startswith("I won't put")


def test_each_flag_has_alternative() -> None:
    for flag in bias.check("فقط آقا مجرد زیر ۲۵ سال خوش‌تیپ نمازخوان اتباع نباشد"):
        assert flag.alternative
        assert flag.reason


@pytest.mark.parametrize(
    ("phrase", "reason"),
    [
        ("برای ثبت نام مبلغ ۲۰۰ هزار تومان واریز کنید", abuse.Reason.ASKS_MONEY),
        ("هزینه ی استخدام ۵۰۰ هزار تومان", abuse.Reason.ASKS_MONEY),
        ("کد تایید ارسال شده را بفرستید", abuse.Reason.ASKS_OTP),
        ("تصویر کارت ملی را بفرستید", abuse.Reason.ASKS_ID_DOCUMENT),
        ("درآمد روزانه ۵ میلیون تضمینی", abuse.Reason.UNREALISTIC_PROMISE),
        ("کپی شناسنامه لازم است", abuse.Reason.ASKS_ID_DOCUMENT),
    ],
)
def test_abuse_high(phrase: str, reason: abuse.Reason) -> None:
    verdict = abuse.detect(phrase)
    assert verdict.blocked
    assert reason in verdict.reasons
    assert verdict.spans


def test_abuse_low_and_none() -> None:
    low = abuse.detect("برای هماهنگی فقط واتساپ پیام بدید")
    assert low.risk is abuse.Risk.LOW
    assert not low.blocked
    clean = abuse.detect("باریستا برای شیفت عصر، حقوق ۱۵ میلیون")
    assert clean.risk is abuse.Risk.NONE


def test_anti_fraud_notice_is_not_flagged() -> None:
    assert abuse.detect(abuse.ANTI_FRAUD_LINE).risk is abuse.Risk.NONE


@pytest.mark.parametrize(
    ("text", "attribute"),
    [
        ("I need a female sales assistant", bias.Attribute.GENDER),
        ("under 30", bias.Attribute.AGE),
        ("no older than 25", bias.Attribute.AGE),
        ("aged 18-30", bias.Attribute.AGE),
        ("aged between 20 and 30", bias.Attribute.AGE),
        ("Are you married?", bias.Attribute.MARITAL),
        ("How old are you?", bias.Attribute.AGE),
    ],
)
def test_english_requirements_are_flagged(text: str, attribute: bias.Attribute) -> None:
    assert [flag.attribute for flag in bias.check(text)] == [attribute]


@pytest.mark.parametrize(
    "text",
    [
        "male or female welcome",
        "Men and women welcome",
        "under 30 minutes away",
        "pay under 20 million",
        "over 25 people a day",
        "between 16 and 22",
        "at least 2 years of experience",
    ],
)
def test_english_job_facts_are_not_flagged(text: str) -> None:
    assert bias.check(text) == []
