import base64
import binascii
import json
from datetime import datetime

from pydantic import BaseModel

from niroo_common.problems import Problem


class Page[T](BaseModel):
    items: list[T]
    next_cursor: str | None = None


def encode_cursor(created_at: datetime, row_id: str) -> str:
    raw = json.dumps([created_at.isoformat(), row_id]).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str) -> tuple[datetime, str]:
    try:
        created_at, row_id = json.loads(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)))
        return datetime.fromisoformat(created_at), str(row_id)
    except (ValueError, TypeError, binascii.Error, UnicodeDecodeError) as exc:
        raise Problem(422, "validation-error", "invalid cursor") from exc


def encode_offset(first: int) -> str:
    return base64.urlsafe_b64encode(json.dumps({"from": first}).encode()).decode().rstrip("=")


def decode_offset(cursor: str) -> int:
    try:
        first = json.loads(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)))["from"]
        if isinstance(first, int) and 0 <= first <= 10_000_000:
            return first
    except (ValueError, TypeError, KeyError, binascii.Error, UnicodeDecodeError) as exc:
        raise Problem(422, "validation-error", "invalid cursor") from exc
    raise Problem(422, "validation-error", "invalid cursor")
