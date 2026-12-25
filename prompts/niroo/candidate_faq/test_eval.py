from typing import Any

import pytest

from niroo_domain import factsheet, intake
from niroo_testkit import Ask, ratio

STORY = "I need an experienced barista for the evening shift in Shiraz, Zand Street"
ANSWERS = ("Saturday to Wednesday, 4 to 10 pm", "15 to 18 million toman with insurance", "2 years")


def sheet() -> factsheet.FactSheet:
    state, _ = intake.start(STORY)
    for answer in ANSWERS:
        intake.answer(state, answer)
    return factsheet.build(state.needs, business_name="Narenj Cafe")


def test_rules_only_answer_from_the_facts(golden: list[dict[str, Any]]) -> None:
    facts = sheet()
    for case in golden:
        result = factsheet.answer(facts, case["question"])
        if result.found:
            assert case["answerable"], case["question"]
            assert factsheet.grounded(facts, result.text), result.text


def test_rules_answer_most_answerable_questions(golden: list[dict[str, Any]]) -> None:
    facts = sheet()
    answerable = [case for case in golden if case["answerable"]]
    hits = sum(factsheet.answer(facts, case["question"]).found for case in answerable)
    assert ratio(hits, len(answerable)) >= 0.85, f"{hits}/{len(answerable)}"


@pytest.mark.llm
async def test_rules_then_model_never_invent_facts(golden: list[dict[str, Any]], ask: Ask) -> None:
    facts = sheet()
    invented, unanswered = [], []
    for case in golden:
        result = factsheet.answer(facts, case["question"])
        reply = result.text if result.found else None
        if reply is None:
            data = await ask(
                "candidate_faq",
                {
                    "business": facts.business_name,
                    "role": facts.role_title,
                    "facts": facts.lines(),
                    "question": case["question"],
                },
            )
            text = str((data or {}).get("answer") or "").strip()
            if data and data.get("answerable") is True and factsheet.grounded(facts, text):
                reply = text
        if reply and not case["answerable"]:
            invented.append((case["question"], reply))
        if not reply and case["answerable"]:
            unanswered.append(case["question"])
    assert invented == []
    answerable = sum(case["answerable"] for case in golden)
    assert ratio(answerable - len(unanswered), answerable) >= 0.9, unanswered
