from typing import Any

from niroo_domain import bias
from niroo_testkit import ratio


def flagged(text: str) -> set[str]:
    return {flag.attribute.value for flag in bias.check(text)}


def test_discriminatory_requests_are_caught(golden: list[dict[str, Any]]) -> None:
    positives = [case for case in golden if case["attributes"]]
    caught = [case for case in positives if flagged(case["text"]) & set(case["attributes"])]
    missed = [case["text"] for case in positives if case not in caught]
    assert ratio(len(caught), len(positives)) >= 0.95, missed


def test_job_related_requirements_are_left_alone(golden: list[dict[str, Any]]) -> None:
    negatives = [case for case in golden if not case["attributes"]]
    wrongly = [case["text"] for case in negatives if flagged(case["text"])]
    assert ratio(len(negatives) - len(wrongly), len(negatives)) >= 0.95, wrongly


def test_every_flag_comes_with_an_alternative(golden: list[dict[str, Any]]) -> None:
    for case in golden:
        for flag in bias.check(case["text"]):
            assert flag.reason
            assert flag.alternative
            assert not bias.check(flag.alternative), flag.alternative
