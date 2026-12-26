from datetime import UTC, datetime, timedelta

import pytest

from niroo_domain import pool

NOW = datetime(2026, 10, 21, 12, 0, tzinfo=UTC)


def member(
    n: int,
    role: str = "Barista",
    city: str | None = "Shiraz",
    band: str | None = "strong",
    invited: datetime | None = None,
) -> pool.Member:
    return pool.Member(f"pool_{n}", f"cand_{n}", role, city, band, NOW - timedelta(days=n), invited)


@pytest.mark.parametrize(
    ("a", "b", "same"),
    [
        ("Barista", "barista", True),
        ("Barista", "Coffee maker", True),
        ("Barista", "باریستا", True),
        ("Barista", "Cashier", False),
        ("Evening barista", "Barista", True),
        ("", "Barista", False),
    ],
)
def test_roles_match_by_catalog_or_wording(a: str, b: str, same: bool) -> None:
    assert pool.same_role(a, b) is same


def test_members_are_picked_by_role_city_and_band() -> None:
    members = [
        member(1, band="possible"),
        member(2),
        member(3, role="Cashier"),
        member(4, city="Tehran"),
        member(5, city=None),
        member(6, invited=NOW - timedelta(days=3)),
        member(7, invited=NOW - timedelta(days=45)),
    ]
    chosen = pool.pick(members, role_title="Barista", city="Shiraz", now=NOW)
    assert [m.entry_id for m in chosen] == ["pool_2", "pool_5", "pool_7", "pool_1"]


def test_invites_are_capped() -> None:
    members = [member(n) for n in range(1, 30)]
    assert (
        len(pool.pick(members, role_title="Barista", city="Shiraz", now=NOW)) == pool.INVITE_LIMIT
    )


def test_wording_is_clear_about_consent() -> None:
    offer = pool.offer_text("Narenj Cafe")
    assert "12 months" in offer
    assert "leave any time" in offer
    invite = pool.invite_text("Sara", "Narenj Cafe", "Barista", "https://niroo.test/j/ABC123")
    assert invite.startswith("Hi Sara,")
    assert "https://niroo.test/j/ABC123" in invite
    assert pool.invite_text("", "Narenj Cafe", "Barista", "u").startswith("Hi,")
