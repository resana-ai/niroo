from typing import Literal

from niroo_chat.runtime import Runtime
from niroo_common.platform import PlatformError, PlatformUnavailable, seg
from niroo_common.telemetry import get_logger

log = get_logger("niroo.chat.allowance")


async def hold(
    rt: Runtime,
    business: str,
    candidate: str,
    meter: Literal["sms", "asr_seconds"],
    reference: str,
    quantity: int,
) -> tuple[str, str | None]:
    if not candidate or not business or quantity <= 0:
        return "unavailable", None
    try:
        response = await rt.api.post(
            f"/candidates/{seg(candidate)}/usage",
            business=business,
            json={"meter": meter, "quantity": quantity, "reference": reference},
        )
    except PlatformError, PlatformUnavailable:
        return "unavailable", None
    if not isinstance(response, dict):
        return "unavailable", None
    receipt = response.get("id")
    if response.get("status") == "reserved" and isinstance(receipt, str) and receipt:
        return "reserved", receipt
    return str(response.get("status", "unavailable")), None


async def finish(rt: Runtime, business: str, receipt: str, *, used: bool) -> None:
    try:
        await rt.api.post(
            f"/usage/{seg(receipt)}/result",
            business=business,
            json={"used": used},
            idempotency_key=f"usage:{receipt}",
            timeout=3.0,
        )
    except PlatformError, PlatformUnavailable:
        log.warning("usage.unconfirmed", used=used)
