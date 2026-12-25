from typing import Any

import pytest

from niroo_domain.commands import OwnerIntent, parse_owner
from niroo_testkit import Ask, ratio

EFFECTFUL = {"hire", "cancel", "pause", "stop_collecting"}


def rules(text: str) -> str:
    return parse_owner(text).intent.value


def test_rules_never_misfire_an_effectful_command(golden: list[dict[str, Any]]) -> None:
    misfires = [
        case["text"]
        for case in golden
        if rules(case["text"]) in EFFECTFUL and rules(case["text"]) != case["intent"]
    ]
    assert misfires == []


def test_rules_understand_most_commands(golden: list[dict[str, Any]]) -> None:
    hits = sum(rules(case["text"]) == case["intent"] for case in golden)
    assert ratio(hits, len(golden)) >= 0.8, f"{hits}/{len(golden)}"


@pytest.mark.llm
async def test_rules_then_model_reach_the_target(golden: list[dict[str, Any]], ask: Ask) -> None:
    hits, missed = 0, []
    for case in golden:
        intent = rules(case["text"])
        if intent == OwnerIntent.ANSWER.value:
            data = await ask(
                "owner_command",
                {"message": case["text"], "intake_in_progress": False, "active_role": "Barista"},
            )
            if data and data.get("intent") not in {None, "unknown"}:
                intent = str(data["intent"])
        if intent == case["intent"]:
            hits += 1
        else:
            missed.append((case["text"], intent))
    assert ratio(hits, len(golden)) >= 0.95, missed
