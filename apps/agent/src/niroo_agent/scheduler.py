import asyncio
import contextlib
import time

from niroo_agent import delivery
from niroo_agent.runtime import Runtime
from niroo_common.kv import lock
from niroo_common.platform import PlatformError, PlatformUnavailable
from niroo_common.telemetry import get_logger

log = get_logger("niroo.agent.scheduler")


async def sweep(rt: Runtime) -> dict[str, int] | None:
    async with lock(rt.kv, "agent:sweeps", ttl=300, wait=0.05) as acquired:
        if not acquired:
            return None
        result: dict[str, int] = await rt.api.post("/sweeps/run")
        if any(result.values()):
            log.info("scheduler.swept", **result)
        return result


async def run_forever(rt: Runtime, stop: asyncio.Event) -> None:
    next_sweep = 0.0
    next_flush = 0.0
    while not stop.is_set():
        now = time.monotonic()
        try:
            if now >= next_sweep:
                next_sweep = now + rt.settings.sweep_interval_seconds
                await sweep(rt)
            if now >= next_flush:
                next_flush = now + rt.settings.flush_interval_seconds
                await delivery.flush(rt)
        except (PlatformError, PlatformUnavailable) as exc:
            log.warning("scheduler.tick_failed", error=type(exc).__name__)
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=2)
