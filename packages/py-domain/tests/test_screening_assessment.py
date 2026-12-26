from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from niroo_domain import assessment, intake, screening
from niroo_domain.assessment import Answer, Band, Screened, Verdict
from niroo_domain.screening import QType, QuestionSpec

NOW = datetime(2026, 10, 8, 12, 0, tzinfo=UTC)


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


def _questions() -> list[QuestionSpec]:
    return screening.generate(_needs())


def test_generated_questions_map_to_criteria() -> None:
    questions = _questions()
    assert screening.MIN_QUESTIONS <= len(questions) <= screening.MAX_QUESTIONS
    assert [q.key for q in questions] == [
        "skill",
        "experience",
        "schedule",
        "commute",
        "salary",
        "start",
    ]
    assert [q.order for q in questions] == [1, 2, 3, 4, 5, 6]
    assert questions[0].criterion == "skill:espresso"
    assert questions[0].text == "Have you worked with an espresso machine?"
    assert "Zand Street" in questions[3].text
    assert screening.validate(questions) == []
    clone = QuestionSpec.from_dict(questions[3].to_dict())
    assert clone == questions[3]


def test_minimal_needs_still_produce_three_questions() -> None:
    needs = intake.HireNeeds(role_title="General worker")
    needs.schedule.days = [0]
    needs.schedule.start, needs.schedule.end = "08:00", "16:00"
    questions = screening.generate(needs)
    assert len(questions) == 3


def test_validation_problems() -> None:
    bad = [
        QuestionSpec("a", 1, "Are you a man?", QType.YES_NO, "x"),
        QuestionSpec("a", 2, "Colour?", QType.CHOICE, "y", options=["Red"]),
    ]
    codes = {p.code for p in screening.validate(bad)}
    assert codes == {"question-count", "duplicate-key", "discriminatory-request", "choice-options"}


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("Yes", True),
        ("yeah, I have", True),
        ("No, I haven't", False),
        ("nope", False),
        ("a little", "partial"),
        ("No, but I know how", "partial"),
        ("بله", True),
        ("نه ندارم", False),
    ],
)
def test_extract_yes_no(text: str, value: object) -> None:
    result = screening.extract(_questions()[0], text)
    assert result.confident
    assert result.structured == value


def test_extract_yes_no_ambiguous() -> None:
    result = screening.extract(_questions()[0], "maybe")
    assert result.ambiguous
    assert screening.extract(_questions()[0], "  ").structured is None


@pytest.mark.parametrize(
    ("text", "years"),
    [
        ("3 years", 3),
        ("six months", 0.5),
        ("two and a half years", 2.5),
        ("none", 0),
        ("no experience", 0),
        ("4", 4),
        ("18 months", 1.5),
        ("۳ سال", 3),
    ],
)
def test_extract_experience(text: str, years: float) -> None:
    result = screening.extract(_questions()[1], text)
    assert result.structured == years
    assert result.display


def test_extract_experience_ambiguous() -> None:
    assert screening.extract(_questions()[1], "a lot").ambiguous


@pytest.mark.parametrize(
    ("text", "index"),
    [
        ("Under 15 minutes", 0),
        ("less than 15 minutes", 0),
        ("2", 1),
        ("the third one", 2),
        ("10 minutes", 0),
        ("half an hour", 1),
        ("45 minutes", 2),
        ("2 hours", 3),
        ("more than an hour", 3),
        ("I can walk, it's nearby", 0),
        ("it's quite far", 3),
        ("کمتر از ۱۵ دقیقه", 0),
        ("نیم ساعت", 1),
    ],
)
def test_extract_commute(text: str, index: int) -> None:
    result = screening.extract(_questions()[3], text)
    assert result.structured == index


def test_extract_commute_ambiguous() -> None:
    assert screening.extract(_questions()[3], "no idea").ambiguous


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("16 million", 160_000_000),
        ("17", 170_000_000),
        ("negotiable", "negotiable"),
        ("۱۶ میلیون", 160_000_000),
    ],
)
def test_extract_salary(text: str, value: object) -> None:
    assert screening.extract(_questions()[4], text).structured == value


def test_extract_salary_ambiguous() -> None:
    assert screening.extract(_questions()[4], "something fair").ambiguous


@pytest.mark.parametrize(
    ("text", "index"),
    [
        ("from tomorrow", 0),
        ("in a week", 1),
        ("in a month", 2),
        ("This week", 0),
        ("از فردا", 0),
        ("همین هفته", 0),
    ],
)
def test_extract_start(text: str, index: int) -> None:
    assert screening.extract(_questions()[5], text).structured == index


def test_extract_start_ambiguous_and_text_questions() -> None:
    assert screening.extract(_questions()[5], "hmm").ambiguous
    free = QuestionSpec("note", 1, "Anything else?", QType.TEXT, "note")
    assert screening.extract(free, "Free text").structured == "free text"
    other = QuestionSpec("x", 1, "Colour?", QType.CHOICE, "color", options=["Red", "Blue"])
    assert screening.extract(other, "green").ambiguous


def test_follow_ups() -> None:
    texts = [screening.follow_up(q) for q in _questions()]
    assert all(texts)
    assert "1) Under 15 minutes" in screening.follow_up(_questions()[3])
    assert screening.follow_up(QuestionSpec("n", 1, "?", QType.TEXT, "n"))
    assert screening.salary_label(160_000_000) == "16M toman"


def _answers(**overrides: object) -> list[Answer]:
    base: dict[str, object] = {
        "skill": True,
        "experience": 3.0,
        "schedule": True,
        "commute": 0,
        "salary": 160_000_000,
        "start": 0,
    }
    base.update(overrides)
    return [Answer(k, str(v), v) for k, v in base.items() if v is not ...]


def test_assessment_strong_candidate_has_reasons_with_refs() -> None:
    result = assessment.assess(_questions(), _answers(), role_title="Barista")
    assert result.band is Band.STRONG
    assert result.score == 1.0
    assert len(result.reasons) >= assessment.MIN_REASONS
    assert all(r["ref"]["type"] == "answer" for r in result.reasons)
    assert result.concerns == []
    data = result.to_dict()
    assert data["band"] == "strong"
    assert data["model_version"] == assessment.MODEL_VERSION


def test_critical_criterion_miss_is_weak() -> None:
    result = assessment.assess(_questions(), _answers(schedule=False), role_title="Barista")
    assert result.band is Band.WEAK
    gap = result.first_gap
    assert gap is not None
    assert gap.criterion == "schedule"


def test_partial_and_unknown_verdicts() -> None:
    result = assessment.assess(
        _questions(),
        _answers(skill="partial", experience=1.0, commute=2, salary=200_000_000, start=2) + [],
        role_title="Barista",
    )
    verdicts = {c.question_key: c.verdict for c in result.criteria}
    assert verdicts["skill"] is Verdict.PARTIAL
    assert verdicts["experience"] is Verdict.PARTIAL
    assert verdicts["commute"] is Verdict.PARTIAL
    assert verdicts["salary"] is Verdict.PARTIAL
    assert verdicts["start"] is Verdict.PARTIAL
    missing = assessment.assess(_questions(), [], role_title="Barista")
    assert all(c.verdict is Verdict.UNKNOWN for c in missing.criteria)
    assert missing.band is Band.WEAK


def test_not_met_details() -> None:
    result = assessment.assess(
        _questions(),
        _answers(experience=0.0, commute=3, salary=300_000_000, skill=False),
        role_title="Barista",
    )
    verdicts = {c.question_key: c.verdict for c in result.criteria}
    assert verdicts["experience"] is Verdict.NOT_MET
    assert verdicts["commute"] is Verdict.NOT_MET
    assert verdicts["salary"] is Verdict.NOT_MET
    assert verdicts["skill"] is Verdict.NOT_MET
    negotiable = assessment.assess(
        _questions(), _answers(salary="negotiable"), role_title="Barista"
    )
    assert {c.question_key: c.verdict for c in negotiable.criteria}["salary"] is Verdict.MEETS


def test_no_experience_needed() -> None:
    needs = _needs()
    needs.experience_min_years = 0
    questions = screening.generate(needs)
    fresh = assessment.assess(questions, _answers(experience=0.0), role_title="Barista")
    assert {c.question_key: c.verdict for c in fresh.criteria}["experience"] is Verdict.PARTIAL


def test_core_score_blends() -> None:
    result = assessment.assess(_questions(), _answers(), role_title="Barista", core_score=0.0)
    assert result.score == pytest.approx(0.7)


def test_custom_yes_no_and_text_criteria() -> None:
    custom = [
        QuestionSpec("lift", 1, "Can you lift 20 kg?", QType.YES_NO, "custom:lift"),
        QuestionSpec("note", 2, "Tell us something", QType.TEXT, "custom:note"),
    ]
    result = assessment.assess(
        custom, [Answer("lift", "yes", True), Answer("note", "hello", "hello")], role_title="x"
    )
    assert result.criteria[0].verdict is Verdict.MEETS
    assert result.criteria[1].verdict is Verdict.UNKNOWN


def _screened(index: int, **overrides: object) -> Screened:
    result = assessment.assess(_questions(), _answers(**overrides), role_title="Barista")
    return Screened(f"cand_{index:03d}", f"Person {index}", result, NOW + timedelta(minutes=index))


def test_shortlist_ranks_and_explains() -> None:
    pool = (
        [_screened(i) for i in range(8)]
        + [_screened(20, schedule=False) for _ in range(3)]
        + [_screened(30, experience=0.0)]
    )
    result = assessment.build_shortlist(
        pool, abandoned=4, skill_label="Experience with an espresso machine"
    )
    assert len(result.items) == 6
    assert [i.rank for i in result.items] == [1, 2, 3, 4, 5, 6]
    assert result.items[0].candidate_id == "cand_000"
    assert all(len(i.reasons) >= 2 for i in result.items)
    assert not result.insufficient
    assert result.rest_summary.startswith("10 others: ")
    assert "3 aren't free on the shift days and hours" in result.rest_summary
    assert "1 doesn't have enough experience" in result.rest_summary
    assert "4 left the chat unfinished" in result.rest_summary


def test_shortlist_size_is_clamped_and_insufficient_suggests() -> None:
    pool = [_screened(i) for i in range(3)] + [_screened(9, salary=400_000_000, schedule=False)]
    result = assessment.build_shortlist(pool, size=20)
    assert result.insufficient
    assert len(result.items) == 3
    assert result.suggestions
    assert assessment.build_shortlist([], size=1).rest_summary == ""


def test_shortlist_excludes_and_incremental() -> None:
    pool = [_screened(i) for i in range(5)]
    result = assessment.build_shortlist(pool, exclude=frozenset({"cand_000"}))
    assert "cand_000" not in {i.candidate_id for i in result.items}
    fresh = assessment.incremental(
        pool, already=frozenset({"cand_000", "cand_001"}), since=NOW + timedelta(minutes=3)
    )
    assert [s.candidate_id for s in fresh] == ["cand_003", "cand_004"]
    weak = _screened(7, skill="partial", experience=1.0, commute=2, start=2, salary=200_000_000)
    arrived = assessment.arrivals(
        [*pool, weak], already=frozenset({"cand_003"}), since=NOW + timedelta(minutes=2)
    )
    assert [s.candidate_id for s in arrived] == ["cand_002", "cand_004"]


def test_rest_summary_skill_label_and_scores() -> None:
    rest = [_screened(1, skill=False, schedule=True, experience=3.0)]
    rest[0].assessment.criteria = [
        c for c in rest[0].assessment.criteria if c.criterion != "schedule"
    ]
    text = assessment.rest_summary(rest, skill_label="Experience with an espresso machine")
    assert text == "1 other: 1 lacks experience with an espresso machine."
    weak = _screened(2, skill="partial", experience=1.0, commute=2, start=2, salary=200_000_000)
    assert "scored lower" in assessment.rest_summary([weak])


def test_quorum() -> None:
    assert assessment.shortlist_due(completed=10, published_at=None, now=NOW)
    assert not assessment.shortlist_due(
        completed=3, published_at=NOW - timedelta(hours=10), now=NOW
    )
    assert assessment.shortlist_due(completed=3, published_at=NOW - timedelta(hours=72), now=NOW)
    assert not assessment.shortlist_due(
        completed=0, published_at=NOW - timedelta(hours=100), now=NOW
    )


@settings(max_examples=60)
@given(
    st.lists(
        st.tuples(st.booleans(), st.floats(0, 10), st.integers(0, 3)), min_size=1, max_size=12
    ),
    st.text(min_size=1, max_size=12),
)
def test_display_name_never_changes_rank(rows: list[tuple[bool, float, int]], alias: str) -> None:
    pool = [_screened(i, schedule=s, experience=e, commute=c) for i, (s, e, c) in enumerate(rows)]
    renamed = [Screened(p.candidate_id, alias, p.assessment, p.completed_at) for p in pool]
    first = [i.candidate_id for i in assessment.build_shortlist(pool).items]
    second = [i.candidate_id for i in assessment.build_shortlist(renamed).items]
    assert first == second


def test_model_extractions_are_validated() -> None:
    questions = {q.key: q for q in _questions()}
    skill = screening.from_model(questions["skill"], {"confident": True, "value_bool": True})
    assert skill == screening.Extraction(True, True, "Yes")
    salary = screening.from_model(
        questions["salary"], {"confident": True, "value_number": 16_000_000}
    )
    assert salary == screening.Extraction(160_000_000, True, "16M toman")
    years = screening.from_model(questions["experience"], {"confident": True, "value_number": 2})
    assert years == screening.Extraction(2.0, True, "2 years")
    commute = screening.from_model(
        questions["commute"], {"confident": True, "value_choice": "15–30 minutes"}
    )
    assert commute == screening.Extraction(1, True, "15–30 minutes")
    free = QuestionSpec("note", 1, "Anything else?", QType.TEXT, "note")
    note = screening.from_model(free, {"confident": True, "value_text": " Weekends too "})
    assert note == screening.Extraction("Weekends too", True, "Weekends too")
    assert screening.from_model(free, {"confident": True, "value_text": "I'm a young man"}) is None
    assert (
        screening.from_model(questions["skill"], {"confident": False, "value_bool": True}) is None
    )
    assert (
        screening.from_model(questions["skill"], {"confident": True, "is_question": True}) is None
    )
    assert screening.from_model(questions["salary"], {"confident": True, "value_number": 5}) is None
    assert (
        screening.from_model(questions["experience"], {"confident": True, "value_number": 80})
        is None
    )
    assert (
        screening.from_model(questions["commute"], {"confident": True, "value_choice": "x"}) is None
    )
