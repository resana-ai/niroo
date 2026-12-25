from typing import Any

import pytest

from niroo_domain import intake
from niroo_testkit import Ask, ratio


def toman(rial: int | None) -> int | None:
    return rial // 10 if rial is not None else None


def fields(needs: intake.HireNeeds) -> dict[str, Any]:
    return {
        "role_title": needs.role_title,
        "headcount": needs.headcount,
        "city": needs.city,
        "area": needs.area,
        "days": sorted(needs.schedule.days) or None,
        "start": needs.schedule.start,
        "end": needs.schedule.end,
        "employment": needs.schedule.employment_type,
        "salary_min": toman(needs.salary.min_rial),
        "salary_max": toman(needs.salary.max_rial),
        "insurance": needs.salary.insurance,
        "experience": needs.experience_min_years,
    }


def correct(got: dict[str, Any], expected: dict[str, Any]) -> tuple[int, list[str]]:
    wrong = []
    for key, value in expected.items():
        have = got[key]
        same = (
            have.lower() == str(value).lower()
            if isinstance(have, str) and isinstance(value, str)
            else have == value
        )
        if not same:
            wrong.append(f"{key}: {have!r} != {value!r}")
    return len(expected) - len(wrong), wrong


def test_rules_never_invent_a_salary_or_city(golden: list[dict[str, Any]]) -> None:
    for case in golden:
        state, _ = intake.start(case["text"])
        got = fields(state.needs)
        if "salary_min" not in case["expected"]:
            assert got["salary_min"] is None, case["text"]
        if "city" not in case["expected"]:
            assert got["city"] is None, case["text"]


def test_rules_fill_most_fields(golden: list[dict[str, Any]]) -> None:
    hits = total = 0
    misses = []
    for case in golden:
        state, _ = intake.start(case["text"])
        right, wrong = correct(fields(state.needs), case["expected"])
        hits += right
        total += len(case["expected"])
        misses += [f"{case['text']} → {w}" for w in wrong]
    assert ratio(hits, total) >= 0.85, misses


@pytest.mark.llm
async def test_rules_and_model_together_reach_the_target(
    golden: list[dict[str, Any]], ask: Ask
) -> None:
    hits = total = 0
    misses = []
    for case in golden:
        extraction = await ask(
            "intake",
            {"business": {}, "current_question": None, "known": {}, "message": case["text"]},
        )
        state, _ = intake.start(case["text"], extraction=extraction)
        right, wrong = correct(fields(state.needs), case["expected"])
        hits += right
        total += len(case["expected"])
        misses += [f"{case['text']} → {w}" for w in wrong]
    assert ratio(hits, total) >= 0.9, misses
