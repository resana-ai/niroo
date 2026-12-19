import re
from enum import StrEnum

from niroo_domain.abuse import ANTI_FRAUD_LINE


class Kind(StrEnum):
    ACK = "ack"
    REVIEWING = "reviewing"
    INVITE = "invite"
    REMINDER = "reminder"
    REJECT = "reject"
    HIRED = "hired"


DEFAULTS: dict[tuple[Kind, str], str] = {
    (
        Kind.ACK,
        "friendly",
    ): "Thanks for your time, {name}! Your answers have reached {business}. We'll let you know the result right here.",
    (
        Kind.ACK,
        "formal",
    ): "Dear {name}, thank you. Your answers have been recorded for {business}, and you will be informed of the result here.",
    (
        Kind.REVIEWING,
        "friendly",
    ): "Hi {name}, your application for “{role}” is still being reviewed and you haven't been forgotten. We'll be in touch soon.",
    (
        Kind.REVIEWING,
        "formal",
    ): "Dear {name}, your application for “{role}” is still under review. You will be informed of the result shortly.",
    (
        Kind.INVITE,
        "friendly",
    ): "Great news, {name}! {business} would love to meet you for “{role}”. Pick one of these times:",
    (
        Kind.INVITE,
        "formal",
    ): "Dear {name}, {business} would like to invite you to an interview for “{role}”. Please choose one of the times below:",
    (
        Kind.REMINDER,
        "friendly",
    ): "Reminder: your “{role}” interview with {business} is on {when}. {place}",
    (Kind.REMINDER, "formal"): "Interview reminder for “{role}” with {business}: {when}. {place}",
    (
        Kind.REJECT,
        "friendly",
    ): "Thank you for your time, {name}. This time {business} chose someone else for “{role}”. If you'd like a person to look at the decision again, just write “review”. We wish you the very best.",
    (
        Kind.REJECT,
        "formal",
    ): "Dear {name}, thank you for your interest. {business} has selected another candidate for “{role}”. If you would like a person to look at this decision again, please write “review”. We wish you every success.",
    (
        Kind.HIRED,
        "friendly",
    ): "Congratulations, {name}! {business} has chosen you for “{role}”. The owner will contact you soon about your start.",
    (
        Kind.HIRED,
        "formal",
    ): "Dear {name}, congratulations: {business} has selected you for “{role}”. The owner will share the details of your start.",
}

REQUIRED_PHRASES: dict[Kind, tuple[str, ...]] = {Kind.REJECT: ("review",)}
FORBIDDEN_IN_REJECT = ("score", "rank", "rating", "weak", "not enough experience", "underqualified")


def render(
    kind: Kind | str, *, tone: str = "friendly", body: str | None = None, **values: str
) -> str:
    template = (
        body or DEFAULTS[(Kind(kind), tone if tone in {"friendly", "formal"} else "friendly")]
    )
    safe = {k: v for k, v in values.items()}
    for key in ("name", "business", "role", "when", "place"):
        safe.setdefault(key, "")
    return " ".join(template.format(**safe).split())


def validate_template(kind: Kind | str, body: str) -> list[str]:
    kind = Kind(kind)
    lowered = body.lower()
    problems = [f"missing:{p}" for p in REQUIRED_PHRASES.get(kind, ()) if p not in lowered]
    if kind is Kind.REJECT:
        problems.extend(
            f"forbidden:{w}"
            for w in FORBIDDEN_IN_REJECT
            if re.search(rf"\b{re.escape(w)}\b", lowered)
        )
    try:
        body.format(name="", business="", role="", when="", place="")
    except KeyError, IndexError, ValueError:
        problems.append("placeholders")
    return problems


def disclosure(*, business: str, owner: str, privacy_url: str) -> str:
    return (
        f"Hi! I'm Niroo, an AI assistant talking with you on behalf of “{business}”. "
        f"The final decision is always {owner}'s; write “human” any time and your message goes straight to them. "
        f"{ANTI_FRAUD_LINE} Privacy: {privacy_url}"
    )


CONSENT = "To review your application, I'll process your answers and summarise them for the employer. Is that OK?"
CONSENT_YES = "I agree"
CONSENT_NO = "Just the job details"
HUMAN_HANDOFF = (
    "I've sent your message straight to the employer. Until they reply, I won't comment on it."
)
WITHDRAW = "Your application has been withdrawn. Thanks for your time."
UNSUBSCRIBE = "We won't send you any more non-essential messages."
ERASE = "To erase your data, confirm with the SMS code on this page:"
OWNER_SIGNATURE = "Message from {owner}:"


def owner_message(owner: str, text: str) -> str:
    return f"{OWNER_SIGNATURE.format(owner=owner)}\n{text}"
