import hashlib
import hmac
import secrets
import time

from niroo_common.problems import Problem

TTL = 600


def issue(secret: str, difficulty: int, now: float | None = None) -> str:
    ts = int(now if now is not None else time.time())
    salt = secrets.token_hex(8)
    mac = hmac.new(
        secret.encode(), f"{ts}.{salt}.{difficulty}".encode(), hashlib.sha256
    ).hexdigest()[:24]
    return f"{ts}.{salt}.{difficulty}.{mac}"


def leading_zero_bits(digest: bytes) -> int:
    bits = 0
    for byte in digest:
        if byte == 0:
            bits += 8
            continue
        bits += 8 - byte.bit_length()
        break
    return bits


def verify(secret: str, challenge: str, nonce: str, now: float | None = None) -> None:
    try:
        ts_raw, salt, diff_raw, mac = challenge.split(".")
        ts, difficulty = int(ts_raw), int(diff_raw)
    except ValueError as exc:
        raise Problem(422, "captcha-required") from exc
    expected = hmac.new(
        secret.encode(), f"{ts}.{salt}.{difficulty}".encode(), hashlib.sha256
    ).hexdigest()[:24]
    current = now if now is not None else time.time()
    if not hmac.compare_digest(expected, mac) or current - ts > TTL:
        raise Problem(422, "captcha-required")
    digest = hashlib.sha256(f"{challenge}:{nonce}".encode()).digest()
    if leading_zero_bits(digest) < difficulty:
        raise Problem(422, "captcha-required")


def solve(challenge: str) -> str:
    difficulty = int(challenge.split(".")[2])
    nonce = 0
    while True:
        digest = hashlib.sha256(f"{challenge}:{nonce}".encode()).digest()
        if leading_zero_bits(digest) >= difficulty:
            return str(nonce)
        nonce += 1
