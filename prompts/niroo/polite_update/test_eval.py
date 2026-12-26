import re

import pytest

from niroo_domain import messages
from niroo_domain.messages import Kind

VALUES = {
    "name": "Sara",
    "business": "Narenj Cafe",
    "role": "Barista",
    "when": "Saturday, 17 October at 16:00",
    "place": "Zand Street, Shiraz",
}
PERSIAN = re.compile(r"[؀-ۿ]")


@pytest.mark.parametrize("kind", list(Kind))
@pytest.mark.parametrize("tone", ["friendly", "formal"])
def test_every_template_is_polite_complete_and_english(kind: Kind, tone: str) -> None:
    text = messages.render(kind, tone=tone, **VALUES)
    assert messages.validate_template(kind, messages.DEFAULTS[(kind, tone)]) == []
    assert not PERSIAN.search(text)
    assert "{" not in text
    assert "Sara" in text or kind is Kind.REMINDER
    assert len(text) <= 400


@pytest.mark.parametrize("tone", ["friendly", "formal"])
def test_rejections_offer_a_review_and_share_no_assessment(tone: str) -> None:
    text = messages.render(Kind.REJECT, tone=tone, **VALUES).lower()
    assert "review" in text
    for word in messages.FORBIDDEN_IN_REJECT:
        assert not re.search(rf"\b{re.escape(word)}\b", text), word
