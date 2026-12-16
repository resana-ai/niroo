"""What a failed delivery says, so that one event nobody will ever take never holds up the
others, and an outage loses nothing.

- ``refused``: the receiver has read this very event and will never take it: set aside, visibly.
- ``record`` or ``topic``: it failed for a reason of its own; everything of that record (or topic)
  waits, in order, and the rest goes on.
- ``away`` or ``scope``: it says nothing about the event (the other side is away, our own sign-in
  or permission fails); everything waits.
"""

import json
from typing import Literal

from aiokafka.errors import (
    BrokerResponseError,
    InvalidTopicError,
    KafkaError,
    MessageSizeTooLargeError,
    RecordTooLargeError,
    TopicAuthorizationFailedError,
    UnknownTopicOrPartitionError,
)

from niroo_common.platform import PlatformError, PlatformUnavailable

type Verdict = Literal["refused", "record", "topic", "scope", "away"]
FINAL = frozenset({400, 403, 404, 409, 410, 413, 422})
BUSY = frozenset({401, 408, 425, 429, 502, 503, 504})
_told: set[str] = set()


def first_time(event_id: str) -> bool:
    """An event that waits is tried again and again; its log line is written once."""
    if event_id in _told:
        return False
    if len(_told) > 10_000:
        _told.clear()
    _told.add(event_id)
    return True


def kafka_says(exc: Exception) -> Verdict:
    if isinstance(exc, MessageSizeTooLargeError | RecordTooLargeError):
        return "refused"
    if isinstance(
        exc, UnknownTopicOrPartitionError | InvalidTopicError | TopicAuthorizationFailedError
    ):
        return "topic"
    if isinstance(exc, BrokerResponseError) and not exc.retriable:
        return "record"
    return "away" if isinstance(exc, KafkaError | OSError) else "record"


def core_says(exc: Exception) -> Verdict:
    if isinstance(exc, PlatformUnavailable):
        return "away"
    if isinstance(exc, OSError) or getattr(exc, "connection_invalidated", False):
        return "away"
    if not isinstance(exc, PlatformError):
        return "record"
    if exc.status in BUSY:
        return "away"
    code = exc.body.get("code", "") if isinstance(exc.body, dict) else exc.body
    if "insufficient_scope" in str(code).lower():
        return "scope"
    return "refused" if exc.status in FINAL else "record"


def kind_of(payload: bytes) -> str:
    """``deletion`` for an event or answer about erased or exported data of a person."""
    try:
        event = json.loads(payload)
        data = event.get("data") or {}
        said = f"{event.get('type')} {data.get('action')} {data.get('op')}"
    except ValueError, AttributeError:
        return "entry"
    words = ("delet", "eras", "purge", "dsr")
    return "deletion" if any(word in said for word in words) else "entry"
