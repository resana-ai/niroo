from typing import Any

import pytest

from niroo_domain import intake, screening
from niroo_domain.screening import QuestionSpec
from niroo_testkit import Ask, ratio

STORY = "I need an experienced barista for the evening shift in Shiraz, Zand Street"
ANSWERS = ("Saturday to Wednesday, 4 to 10 pm", "15 to 18 million toman with insurance", "2 years")


def questions() -> dict[str, QuestionSpec]:
    state, _ = intake.start(STORY)
    for answer in ANSWERS:
        intake.answer(state, answer)
    return {spec.key: spec for spec in screening.generate(state.needs)}


def same(value: object, expected: object) -> bool:
    if isinstance(expected, bool) or isinstance(value, bool):
        return value is expected
    if isinstance(expected, int | float) and isinstance(value, int | float):
        return abs(float(value) - float(expected)) < 1e-6
    return value == expected


def test_rules_extract_confident_answers_correctly(golden: list[dict[str, Any]]) -> None:
    specs = questions()
    wrong = []
    for case in golden:
        result = screening.extract(specs[case["question"]], case["answer"])
        if result.confident and not same(result.structured, case["expected"]):
            wrong.append((case["answer"], result.structured))
    assert wrong == []


def test_rules_answer_most_replies(golden: list[dict[str, Any]]) -> None:
    specs = questions()
    hits = sum(
        same(
            screening.extract(specs[case["question"]], case["answer"]).structured, case["expected"]
        )
        for case in golden
    )
    assert ratio(hits, len(golden)) >= 0.85, f"{hits}/{len(golden)}"


@pytest.mark.llm
async def test_rules_then_model_reach_the_target(golden: list[dict[str, Any]], ask: Ask) -> None:
    specs = questions()
    missed = []
    for case in golden:
        spec = specs[case["question"]]
        result = screening.extract(spec, case["answer"])
        if not result.confident:
            data = await ask(
                "screening_answer",
                {
                    "question": {
                        "text": spec.text,
                        "type": spec.type.value,
                        "options": spec.options,
                        "criterion": spec.criterion,
                    },
                    "answer": case["answer"],
                },
            )
            result = (data and screening.from_model(spec, data)) or result
        if not same(result.structured, case["expected"]):
            missed.append((case["answer"], result.structured))
    assert ratio(len(golden) - len(missed), len(golden)) >= 0.9, missed
