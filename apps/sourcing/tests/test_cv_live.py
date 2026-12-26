import pytest

from niroo_sourcing import cv, documents
from niroo_testkit import free_model, openrouter_key

from .conftest import Channels

pytestmark = [
    pytest.mark.llm,
    pytest.mark.skipif(openrouter_key() is None, reason="OPENROUTER_API_KEY is not set"),
]

RESUME = """<html lang="en"><body>
<h1>Sara Mohammadi</h1>
<p>Born 1996, married</p>
<h2>Experience</h2>
<p>Barista, Lamiz Coffee, Shiraz: 2021 to 2024</p>
<p>Cashier, Ofogh Kourosh supermarket: 2019 to 2021</p>
<h2>Skills</h2>
<p>Espresso machine, latte art, cash register and card machine, inventory counts</p>
<p>Education: high school diploma in mathematics · Conversational English</p>
</body></html>"""


async def test_a_free_model_reads_job_facts_and_drops_personal_ones(world: Channels) -> None:
    del world
    pdf = await documents.render_pdf(RESUME)
    found = await cv.read(free_model(), pdf, "application/pdf")
    assert found is not None
    assert found["source"] == "ai"
    assert "barista" in (found["last_role"] or "").lower()
    assert found["years_experience"] is not None
    assert 3 <= found["years_experience"] <= 6
    assert any("espresso" in skill.lower() for skill in found["skills"])
    assert any("english" in language.lower() for language in found["languages"])
    flat = " ".join([found["summary"], *found["skills"], found["education"] or ""]).lower()
    assert "married" not in flat
    assert "1996" not in flat
