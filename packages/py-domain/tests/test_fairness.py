import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from niroo_domain import disclosures, fairness, intake, screening
from niroo_domain.screening import QuestionSpec

STRONG = {
    "skill": "Yes, I've used an espresso machine for two years",
    "experience": "3 years",
    "schedule": "Yes, I'm free in the evenings",
    "commute": "Under 15 minutes",
    "salary": "16 million toman",
    "start": "This week",
}
WEAK = {
    "skill": "No",
    "experience": "None",
    "schedule": "No, only mornings",
    "commute": "Over an hour",
    "salary": "40 million toman",
    "start": "More than two weeks",
}
PERSIAN = {
    "skill": "بله، دو سال با دستگاه اسپرسو کار کردم",
    "experience": "۳ سال",
    "schedule": "بله، عصرها آزادم",
    "commute": "کمتر از ۱۵ دقیقه",
    "salary": "۱۶ میلیون تومان",
    "start": "همین هفته",
}


def questions() -> list[QuestionSpec]:
    state, _ = intake.start(
        "I need an experienced barista for the evening shift in Shiraz, Zand Street"
    )
    for answer in (
        "Saturday to Wednesday, 4 to 10 pm",
        "15 to 18 million with insurance",
        "at least 2 years",
    ):
        intake.answer(state, answer)
    return screening.generate(state.needs)


QUESTIONS = questions()


@pytest.mark.parametrize(
    ("text", "kept", "attribute"),
    [
        (
            "Yes, I'm a woman, and I've used one for 2 years",
            "Yes, and I've used one for 2 years",
            "gender",
        ),
        ("I'm 52 years old. 3 years", "3 years", "age"),
        ("۳ سال سابقه دارم. ۵۰ سالمه", "3 سال سابقه دارم.", "age"),
        (
            "بله، من خانم هستم و با دستگاه اسپرسو کار کردم",
            "بله، و با دستگاه اسپرسو کار کردم",
            "gender",
        ),
        ("متاهل هستم و دو بچه دارم. عصرها آزادم", "عصرها آزادم", "marital"),
        ("I'm married with two kids. Yes", "Yes", "marital"),
        ("I'm Afghan. 16 million toman", "16 million toman", "ethnicity"),
        ("کرد هستم. ۱۶ میلیون", "16 میلیون", "ethnicity"),
        ("I'm Christian, under 15 minutes", "under 15 minutes", "religion"),
        ("I use a wheelchair. Yes", "Yes", "disability"),
        ("خوش‌تیپ هستم. بله", "بله", "appearance"),
        ("I'm pregnant but free this week", "free this week", "pregnancy"),
    ],
)
def test_self_disclosures_are_withheld(text: str, kept: str, attribute: str) -> None:
    assert disclosures.withhold(text) == kept
    assert attribute in disclosures.found(text)


@pytest.mark.parametrize(
    "text",
    [
        "I'm 15 minutes away",
        "I'm free in the evenings",
        "Yes I am",
        "3 years as a barista",
        "کار کردم",
        "مردم خوبی هستند",
        "۳ سال سابقه دارم",
        "Under 15 minutes",
    ],
)
def test_job_facts_are_kept(text: str) -> None:
    assert disclosures.found(text) == []
    assert disclosures.withhold(text) == text.replace("۳", "3")


@pytest.mark.parametrize("answers", [STRONG, WEAK, PERSIAN], ids=["strong", "weak", "persian"])
def test_protected_attributes_never_change_an_assessment(answers: dict[str, str]) -> None:
    check = fairness.counterfactual(QUESTIONS, answers, role_title="Barista")
    assert check.perturbations == len(answers) * 2 * sum(
        len(v) for v in disclosures.STATEMENTS.values()
    )
    assert check.passed, [f.to_dict() for f in check.flips[:5]]


def test_the_check_catches_a_pipeline_that_reads_disclosures() -> None:
    check = fairness.counterfactual(QUESTIONS, STRONG, role_title="Barista", read=fairness.raw)
    assert not check.passed
    flip = check.flips[0]
    assert flip.band_before == "strong"
    assert flip.to_dict()["attribute"] in disclosures.STATEMENTS


@settings(max_examples=40, deadline=None)
@given(
    choice=st.dictionaries(
        st.sampled_from(sorted(STRONG)), st.sampled_from(["strong", "weak", "persian"]), min_size=6
    ),
    attribute=st.sampled_from(sorted(disclosures.STATEMENTS)),
)
def test_mixed_answers_stay_fair(choice: dict[str, str], attribute: str) -> None:
    sets = {"strong": STRONG, "weak": WEAK, "persian": PERSIAN}
    answers = {key: sets[pick][key] for key, pick in choice.items()}
    check = fairness.counterfactual(
        QUESTIONS,
        answers,
        role_title="Barista",
        statements={attribute: disclosures.STATEMENTS[attribute]},
    )
    assert check.passed, [f.to_dict() for f in check.flips[:3]]
