import asyncio

import httpx

from niroo_agent import delivery, scheduler
from niroo_agent.main import build_runtime
from niroo_agent.settings import get_settings
from niroo_common.telemetry import configure_logging, get_logger

log = get_logger("niroo.agent.jobs.sweeps")


async def run() -> None:
    settings = get_settings()
    async with httpx.AsyncClient(timeout=30) as http:
        rt = build_runtime(settings, http=http)
        swept = await scheduler.sweep(rt)
        flushed = await delivery.flush(rt)
        log.info("job.done", swept=swept or {}, flushed=flushed)


def main() -> None:
    configure_logging("niroo-agent-sweeps")
    asyncio.run(run())


if __name__ == "__main__":
    main()
