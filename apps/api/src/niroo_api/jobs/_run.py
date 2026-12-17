import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

import httpx

from niroo_api.db import SYSTEM_TENANT, tenant_session
from niroo_api.main import build_runtime
from niroo_api.runtime import Runtime
from niroo_api.services.context import SYSTEM, Ctx
from niroo_api.settings import get_settings
from niroo_common.telemetry import configure_logging, get_logger

Job = Callable[[Ctx], Awaitable[dict[str, int]]]


async def run(job: Job, name: str) -> dict[str, int]:
    settings = get_settings()
    configure_logging(f"niroo-api.{name}", settings.log_level)
    async with httpx.AsyncClient(timeout=20) as http:
        rt: Runtime = build_runtime(settings, http=http)
        async with tenant_session(rt.sessionmaker, SYSTEM_TENANT) as session:
            ctx = Ctx(session=session, rt=rt, actor=SYSTEM, now=datetime.now(UTC))
            result = await job(ctx)
    get_logger("niroo.jobs").info("job.done", job=name, **result)
    return result


def main(job: Job, name: str) -> None:
    asyncio.run(run(job, name))
