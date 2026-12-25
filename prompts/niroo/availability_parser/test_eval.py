import contextlib
from datetime import date
from typing import Any

import pytest

from niroo_domain.timeparse import parse_availability
from niroo_testkit import Ask, ratio

TODAY = date(2026, 10, 10)


def expected(case: dict[str, Any]) -> tuple[set[tuple[int, str, str]], set[str]]:
    return {tuple(slot) for slot in case["slots"]}, set(case["exceptions"])


def rules(text: str) -> tuple[set[tuple[int, str, str]], set[str]]:
    parsed = parse_availability(text, TODAY)
    return (
        {(s.weekday, s.start, s.end) for s in parsed.weekly_slots},
        {day.isoformat() for day in parsed.exceptions},
    )


def from_model(data: dict[str, Any] | None) -> tuple[set[tuple[int, str, str]], set[str]]:
    slots: set[tuple[int, str, str]] = set()
    days: set[str] = set()
    for item in (data or {}).get("weekly_slots") or []:
        with contextlib.suppress(KeyError, TypeError, ValueError):
            slots.add((int(item["weekday"]), str(item["start"]), str(item["end"])))
    for raw in (data or {}).get("exceptions") or []:
        with contextlib.suppress(ValueError):
            days.add(date.fromisoformat(str(raw)).isoformat())
    return slots, days


def test_rules_turn_sentences_into_slots(golden: list[dict[str, Any]]) -> None:
    missed = [case["text"] for case in golden if rules(case["text"]) != expected(case)]
    assert ratio(len(golden) - len(missed), len(golden)) >= 0.9, missed


def test_rules_never_invent_hours(golden: list[dict[str, Any]]) -> None:
    for case in golden:
        slots, _ = rules(case["text"])
        assert all(start < end for _, start, end in slots), case["text"]


@pytest.mark.llm
async def test_rules_then_model_reach_the_target(golden: list[dict[str, Any]], ask: Ask) -> None:
    missed = []
    for case in golden:
        result = rules(case["text"])
        if not result[0]:
            result = from_model(
                await ask(
                    "availability",
                    {"today": TODAY.isoformat(), "weekday": "Saturday", "text": case["text"]},
                )
            )
        if result != expected(case):
            missed.append((case["text"], result))
    assert ratio(len(golden) - len(missed), len(golden)) >= 0.95, missed
