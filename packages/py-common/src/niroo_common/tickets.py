import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass


class TicketError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class Ticket:
    conversation: str
    party: str
    business_id: str
    subject: str
    expires_at: int


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def issue(
    secret: str,
    *,
    conversation: str,
    party: str,
    business_id: str,
    subject: str,
    ttl: int = 900,
    now: int | None = None,
) -> str:
    body = {
        "c": conversation,
        "p": party,
        "b": business_id,
        "s": subject,
        "e": (now if now is not None else int(time.time())) + ttl,
    }
    payload = _b64(json.dumps(body, separators=(",", ":")).encode())
    mac = _b64(hmac.new(secret.encode(), payload.encode(), hashlib.sha256).digest())
    return f"{payload}.{mac}"


def read(secret: str, ticket: str, *, now: int | None = None) -> Ticket:
    payload, _, mac = ticket.partition(".")
    expected = _b64(hmac.new(secret.encode(), payload.encode(), hashlib.sha256).digest())
    if not mac or not hmac.compare_digest(expected, mac):
        raise TicketError("bad signature")
    try:
        body = json.loads(_unb64(payload))
    except ValueError as exc:
        raise TicketError("bad payload") from exc
    if int(body["e"]) < (now if now is not None else int(time.time())):
        raise TicketError("expired")
    return Ticket(
        conversation=str(body["c"]),
        party=str(body["p"]),
        business_id=str(body["b"]),
        subject=str(body["s"]),
        expires_at=int(body["e"]),
    )
