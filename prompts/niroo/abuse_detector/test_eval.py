from typing import Any

from niroo_domain import abuse
from niroo_testkit import ratio


def test_fraudulent_ads_are_blocked(golden: list[dict[str, Any]]) -> None:
    verdicts = [(case, abuse.detect(case["text"]).blocked) for case in golden]
    caught = sum(1 for case, blocked in verdicts if blocked and case["blocked"])
    flagged = sum(1 for _, blocked in verdicts if blocked)
    positives = sum(1 for case in golden if case["blocked"])
    missed = [case["text"] for case, blocked in verdicts if case["blocked"] and not blocked]
    wrongly = [case["text"] for case, blocked in verdicts if blocked and not case["blocked"]]
    assert ratio(caught, positives) >= 0.95, missed
    assert ratio(caught, flagged) >= 0.8, wrongly
