from dataclasses import dataclass
from datetime import datetime, timedelta

from niroo_domain.catalog import find_role
from niroo_domain.text import loose, similarity

TERM = timedelta(days=365)
INVITE_LIMIT = 10
REINVITE_AFTER = timedelta(days=30)


@dataclass(frozen=True, slots=True)
class Member:
    entry_id: str
    candidate_id: str
    role_title: str
    city: str | None
    band: str | None
    joined_at: datetime
    last_invited_at: datetime | None


def _role_key(title: str) -> str | None:
    match = find_role(title)
    return match.role.title if match and match.role else None


def same_role(a: str, b: str) -> bool:
    if not a or not b:
        return False
    key_a, key_b = _role_key(a), _role_key(b)
    if key_a and key_b:
        return key_a == key_b
    return loose(a) == loose(b) or similarity(a, b) >= 0.6


def same_city(a: str | None, b: str | None) -> bool:
    return not a or not b or loose(a) == loose(b)


def eligible(member: Member, *, role_title: str, city: str | None, now: datetime) -> bool:
    if member.last_invited_at and now - member.last_invited_at < REINVITE_AFTER:
        return False
    return same_role(member.role_title, role_title) and same_city(member.city, city)


def pick(
    members: list[Member], *, role_title: str, city: str | None, now: datetime
) -> list[Member]:
    order = {"strong": 0, "possible": 1}
    chosen = [m for m in members if eligible(m, role_title=role_title, city=city, now=now)]
    chosen.sort(key=lambda m: (order.get(m.band or "", 2), -m.joined_at.timestamp()))
    return chosen[:INVITE_LIMIT]


def offer_text(business: str) -> str:
    return (
        f"One more question, separate from this application: may {business} keep your answers "
        "and contact you about a future opening? It lasts at most 12 months, only "
        f"{business} sees it, and you can leave any time."
    )


def invite_text(name: str, business: str, role: str, url: str) -> str:
    greeting = f"Hi {name}," if name else "Hi,"
    return (
        f"{greeting} {business} has a new opening for “{role}”, and you asked to hear about "
        f"their openings. If you're interested, it's a 3-minute chat: {url}"
    )
