from niroo_agent import delivery
from niroo_agent.runtime import Runtime
from niroo_agent.screener import scoring
from niroo_common.bus import Handler
from niroo_common.events import CloudEvent
from niroo_common.telemetry import get_logger

TOPICS = ["niroo-int.outbound", "niroo-int.session"]
log = get_logger("niroo.agent.consumers")


def handler(rt: Runtime) -> Handler:
    async def handle(event: CloudEvent) -> None:
        key = f"agent:evt:{event.id}"
        if await rt.kv.get(key):
            return
        match event.type:
            case "niroo.int.outbound.queued":
                await delivery.deliver(rt, str(event.data["message_id"]))
            case "niroo.int.session.completed":
                business = event.tenant_id or str(event.data.get("business_id", ""))
                await scoring.score(rt, business, str(event.data["candidate_id"]))
            case _:
                log.debug("consumer.ignored", type=event.type)
        await rt.kv.set(key, "1", ex=7 * 86_400)

    return handle
