from datetime import date

from niroo_api.services.market import market_sample


def test_only_recent_distinct_role_matches_with_visible_pay_count() -> None:
    ad = {
        "id": "market-1",
        "title": "Barista",
        "city": "Shiraz",
        "salary_min": 190_000_000,
        "salary_max": 230_000_000,
        "posted_at": "2026-11-08T12:00:00Z",
    }
    rows = [
        ad,
        ad,
        {**ad, "id": "old", "posted_at": "2026-01-02"},
        {**ad, "id": "future", "posted_at": "2027-01-01"},
        {**ad, "id": "undated", "posted_at": None},
        {**ad, "id": "hidden", "salary_min": None, "salary_max": None},
        {**ad, "id": "wrong-role", "title": "Waiter"},
        {**ad, "id": "reversed", "salary_max": 100},
        {**ad, "id": "translated", "title": "باریستا", "title_en": "Barista"},
    ]
    sample = market_sample(rows, role="Barista", today=date(2026, 12, 20))
    assert len(sample) == 2
    assert all(row.city == "Shiraz" and row.midpoint == 210_000_000 for row in sample)
