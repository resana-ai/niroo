from datetime import UTC, datetime
from typing import Any

from niroo_agent.runtime import Runtime
from niroo_common.platform import PlatformError, PlatformUnavailable, seg
from niroo_common.telemetry import business_counter, get_logger
from niroo_domain.scheduling import in_quiet_hours, next_allowed

log = get_logger("niroo.agent.delivery")
DELIVERED = business_counter(
    "niroo_messages_delivered_total", "Outbound messages handed to channels"
)


OWNER_IMMEDIATE = frozenset({"approval", "published", "shortlist_ready"})
CANDIDATE_IMMEDIATE = frozenset({"ack"})


def quiet_until(rt: Runtime, message: dict[str, Any], now: datetime) -> datetime | None:
    if not rt.settings.respect_quiet_hours or message.get("urgent"):
        return None
    if message["recipient"] == "owner" and message["kind"] in OWNER_IMMEDIATE:
        return None
    if message["recipient"] == "candidate" and message["kind"] in CANDIDATE_IMMEDIATE:
        return None
    if message["recipient"] == "candidate":
        start = rt.settings.candidate_quiet_start
        end = rt.settings.candidate_quiet_end
    else:
        owners = [r for r in message["target"].get("recipients") or [] if r.get("role") == "owner"]
        if not owners or not owners[0].get("quiet_start") or not owners[0].get("quiet_end"):
            return None
        start, end = str(owners[0]["quiet_start"]), str(owners[0]["quiet_end"])
    if not in_quiet_hours(now, start=start, end=end):
        return None
    return next_allowed(now, start=start, end=end)


async def deliver(rt: Runtime, message_id: str, *, now: datetime | None = None) -> str:
    message = await rt.api.get(f"/outbound/{seg(message_id)}")
    if message["status"] != "queued":
        return str(message["status"])
    moment = now or datetime.now(UTC)
    defer = quiet_until(rt, message, moment)
    if defer is not None:
        await rt.api.post(
            f"/outbound/{seg(message_id)}/result",
            json={"status": "deferred", "not_before": defer.isoformat()},
        )
        return "deferred"
    try:
        result: dict[str, Any] = await rt.chat.call(
            "POST",
            "/internal/v1/deliveries",
            json={
                "message_id": message["id"],
                "business_id": message["business_id"],
                "hire_id": message.get("hire_id"),
                "recipient": message["recipient"],
                "kind": message["kind"],
                "text": message["text"],
                "buttons": message.get("buttons") or [],
                "urgent": bool(message.get("urgent")),
                "target": message.get("target") or {},
            },
            headers={"Idempotency-Key": f"delivery:{message['id']}"},
            timeout=15,
        )
    except PlatformUnavailable:
        log.warning("delivery.chat_unavailable", message_id=message_id)
        return "queued"
    except PlatformError as exc:
        result = {"status": "failed", "error": f"chat {exc.status}"}
    status = str(result.get("status", "failed"))
    await rt.api.post(
        f"/outbound/{seg(message_id)}/result",
        json={"status": status, "channel": result.get("channel"), "error": result.get("error")},
    )
    if status == "sent":
        DELIVERED.inc()
    return status


async def flush(rt: Runtime) -> int:
    queued = await rt.api.get("/outbound-queue", limit=100)
    count = 0
    for item in queued:
        if await deliver(rt, str(item["id"])) == "sent":
            count += 1
    return count
