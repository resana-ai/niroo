import base64
import secrets
import uuid

_CROCKFORD = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ234567", "0123456789ABCDEFGHJKMNPQRSTVWXYZ")
_CODE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTVWXYZ"


def new_id(prefix: str) -> str:
    raw = base64.b32encode(uuid.uuid7().bytes).decode().rstrip("=")
    return f"{prefix}_{raw.translate(_CROCKFORD)}"


def short_code(length: int = 6) -> str:
    return "".join(secrets.choice(_CODE_ALPHABET) for _ in range(length))


def secret_token(nbytes: int = 24) -> str:
    return secrets.token_urlsafe(nbytes)
