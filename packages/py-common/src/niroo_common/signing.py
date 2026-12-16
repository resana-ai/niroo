import hashlib
import hmac
import time
from collections.abc import Mapping
from urllib.parse import parse_qsl, urlencode

WEB_APP_KEY = b"WebAppData"


def sign(body: bytes, secret: str, *, timestamp: int | None = None) -> str:
    ts = timestamp if timestamp is not None else int(time.time())
    mac = hmac.new(secret.encode(), f"{ts}.".encode() + body, hashlib.sha256).hexdigest()
    return f"t={ts},v1={mac}"


def verify(
    body: bytes, header: str | None, secret: str, *, tolerance: int = 300, now: int | None = None
) -> bool:
    if not header:
        return False
    parts = dict(p.split("=", 1) for p in header.split(",") if "=" in p)
    try:
        ts = int(parts["t"])
    except KeyError, ValueError:
        return False
    current = now if now is not None else int(time.time())
    if abs(current - ts) > tolerance:
        return False
    expected = hmac.new(secret.encode(), f"{ts}.".encode() + body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, parts.get("v1", ""))


def web_app_hash(fields: Mapping[str, str], bot_token: str) -> str:
    secret = hmac.new(WEB_APP_KEY, bot_token.encode(), hashlib.sha256).digest()
    check = "\n".join(f"{key}={fields[key]}" for key in sorted(fields) if key != "hash")
    return hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()


def sign_web_app(fields: Mapping[str, str], bot_token: str) -> str:
    return urlencode({**fields, "hash": web_app_hash(fields, bot_token)})


def verify_web_app(
    init_data: str, bot_token: str, *, max_age: int, now: int | None = None
) -> dict[str, str] | None:
    fields = dict(parse_qsl(init_data, keep_blank_values=True))
    given = fields.get("hash", "")
    if not given or not hmac.compare_digest(web_app_hash(fields, bot_token), given):
        return None
    try:
        issued = int(fields.get("auth_date", ""))
    except ValueError:
        return None
    current = now if now is not None else int(time.time())
    if current - issued > max_age or issued - current > 60:
        return None
    return fields
