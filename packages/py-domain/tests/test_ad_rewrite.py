from niroo_domain import ad, factsheet
from niroo_domain.abuse import ANTI_FRAUD_LINE


def test_rewrite_problems_name_what_to_fix() -> None:
    sheet = factsheet.FactSheet(
        business_name="Naranj Cafe", role_title="Barista", salary_text="15–18M toman"
    )
    current = ad.Variant(
        ad.Channel.DIVAR,
        "Hiring: Barista",
        f"Barista, pay 15–18M toman. Apply: https://niroo.test/j/AB12 {ANTI_FRAUD_LINE}",
    )
    good = f"A friendly barista, 15–18M toman. https://niroo.test/j/AB12 {ANTI_FRAUD_LINE}"
    assert ad.rewrite_problems(current, "We need a barista", good, sheet) == []
    assert ad.accept_rewrite(current, "We need a barista", good, sheet) is not None
    bad = "A young barista, 20M toman, pay a 500 thousand toman deposit first"
    problems = ad.rewrite_problems(current, "x" * 60, bad, sheet)
    joined = " | ".join(problems)
    assert "title longer than 50" in joined
    assert "apply link missing" in joined
    assert "anti-fraud sentence missing" in joined
    assert "numbers not in the facts: 20, 500" in joined
    assert "“young”" in joined
    assert ad.rewrite_problems(current, "", "", sheet) == ["empty"]
