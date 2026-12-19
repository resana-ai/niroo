from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from niroo_domain.text import toman_to_rial


class PlanKind(StrEnum):
    FREE = "free"
    PROJECT = "project"
    PLUS = "plus"


class CreditKind(StrEnum):
    FREE = "free"
    PURCHASE = "purchase"
    PLUS = "plus"
    REFUND = "refund"


@dataclass(frozen=True, slots=True)
class Quota:
    concurrent_projects: int
    duration_days: int
    screened_candidates: int
    sms: int
    asr_minutes: int
    delegates: int
    channels: frozenset[str]


ALL_CHANNELS = frozenset(
    {
        "resana",
        "own_bale",
        "own_telegram",
        "divar",
        "boards",
        "jobinja",
        "e-estekhdam",
        "karboom",
        "jobvision",
        "irantalent",
    }
)
QUOTAS: dict[CreditKind, Quota] = {
    CreditKind.FREE: Quota(1, 30, 20, 20, 30, 0, frozenset({"resana", "own_bale", "own_telegram"})),
    CreditKind.PURCHASE: Quota(1, 60, 300, 200, 300, 0, ALL_CHANNELS),
    CreditKind.PLUS: Quota(3, 60, 300, 500, 1000, 3, ALL_CHANNELS),
    CreditKind.REFUND: Quota(1, 60, 300, 200, 300, 0, ALL_CHANNELS),
}

PROJECT_PRICE_RIAL = toman_to_rial(1_490_000)
PLUS_PRICE_RIAL = toman_to_rial(3_490_000)
EXTENSION_DAYS = 30
ALWAYS_ON_DAYS = 30
EXTENSION_PRICE_RIAL = PROJECT_PRICE_RIAL // 2
CANDIDATE_CAP = 300
EXPIRY_WARNING = timedelta(days=7)
REFUND_CHECK_DAY = 14


def quota(kind: CreditKind | str) -> Quota:
    return QUOTAS[CreditKind(kind)]


def can_assess(kind: CreditKind | str, already_assessed: int) -> bool:
    return already_assessed < quota(kind).screened_candidates


def can_collect(total_candidates: int) -> bool:
    return total_candidates < CANDIDATE_CAP


def expires_at(kind: CreditKind | str, started: datetime) -> datetime:
    return started + timedelta(days=quota(kind).duration_days)


def always_on_until(expires: datetime, now: datetime) -> datetime:
    period = timedelta(days=ALWAYS_ON_DAYS)
    renewed = expires + period
    while renewed <= now:
        renewed += period
    return renewed


def expiry_warning_due(expires: datetime, now: datetime) -> bool:
    return timedelta(0) < expires - now <= EXPIRY_WARNING


def refund_due(
    *, kind: CreditKind | str, started: datetime, now: datetime, completed_conversations: int
) -> bool:
    return (
        CreditKind(kind) is CreditKind.PURCHASE
        and completed_conversations == 0
        and now - started >= timedelta(days=REFUND_CHECK_DAY)
    )


def checkout_price(product: str) -> int:
    return {
        "project": PROJECT_PRICE_RIAL,
        "extension": EXTENSION_PRICE_RIAL,
        "plus": PLUS_PRICE_RIAL,
    }[product]
