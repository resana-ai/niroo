import hashlib
import hmac
import json
import secrets
from typing import Any

from niroo_api.services.context import Ctx
from niroo_common.ids import new_id
from niroo_common.platform import PlatformError, PlatformUnavailable
from niroo_common.problems import Problem

MAX_ATTEMPTS = 5


def _digest(ctx: Ctx, otp_id: str, code: str) -> str:
    key = ctx.rt.settings.phone_pepper.get_secret_value().encode()
    return hmac.new(key, f"{otp_id}:{code}".encode(), hashlib.sha256).hexdigest()


async def issue(ctx: Ctx, *, phone: str, purpose: str, candidate_id: str | None) -> str:
    if ctx.rt.settings.resana:
        try:
            otp = await ctx.rt.platform.send_otp(phone=phone, purpose=purpose)
        except (PlatformError, PlatformUnavailable) as exc:
            raise Problem(503, "upstream-unavailable") from exc
        return f"core:{otp['id']}"
    otp_id = new_id("otp")
    code = f"{secrets.randbelow(1_000_000):06d}"
    try:
        await ctx.rt.chat.call(
            "POST",
            "/internal/v1/notify/code",
            json={
                "phone": phone,
                "code": code,
                "purpose": purpose,
                "business_id": ctx.tenant,
                "candidate_id": candidate_id,
            },
            timeout=20,
        )
    except PlatformError as exc:
        raise Problem(
            503,
            "otp-undeliverable",
            "We couldn't send the code; SMS and messengers are unavailable right now.",
        ) from exc
    except PlatformUnavailable as exc:
        raise Problem(503, "upstream-unavailable") from exc
    record = {
        "digest": _digest(ctx, otp_id, code),
        "phone": phone,
        "purpose": purpose,
        "attempts": 0,
    }
    await ctx.rt.kv.set(f"otp:{otp_id}", json.dumps(record), ex=ctx.rt.settings.otp_ttl_seconds)
    return otp_id


async def verify(ctx: Ctx, otp_id: str, code: str, *, purpose: str) -> None:
    if otp_id.startswith("core:"):
        try:
            await ctx.rt.platform.verify_otp(otp_id.removeprefix("core:"), code)
        except PlatformError as exc:
            raise Problem(422, "otp-invalid") from exc
        except PlatformUnavailable as exc:
            raise Problem(503, "upstream-unavailable") from exc
        return
    raw = await ctx.rt.kv.get(f"otp:{otp_id}")
    if not raw:
        raise Problem(422, "otp-invalid", "That code has expired; please ask for a new one.")
    record: dict[str, Any] = json.loads(raw)
    if record["purpose"] != purpose or int(record["attempts"]) >= MAX_ATTEMPTS:
        raise Problem(422, "otp-invalid")
    if not hmac.compare_digest(record["digest"], _digest(ctx, otp_id, code.strip())):
        record["attempts"] = int(record["attempts"]) + 1
        await ctx.rt.kv.set(f"otp:{otp_id}", json.dumps(record), ex=ctx.rt.settings.otp_ttl_seconds)
        raise Problem(422, "otp-invalid", "That code isn't right.")
    await ctx.rt.kv.delete(f"otp:{otp_id}")
