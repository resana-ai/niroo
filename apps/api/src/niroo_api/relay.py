import asyncio
import signal

import httpx

from niroo_api.events import relay_forever
from niroo_api.main import build_runtime
from niroo_api.settings import get_settings
from niroo_common.bus import KafkaPublisher
from niroo_common.telemetry import configure_logging


async def run() -> None:
    settings = get_settings()
    configure_logging("niroo-api-relay", settings.log_level)
    publisher = KafkaPublisher(settings.kafka_bootstrap, "niroo-api-relay")
    await publisher.start()
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
    async with httpx.AsyncClient(timeout=10) as http:
        await relay_forever(build_runtime(settings, http=http, publisher=publisher), stop)
    await publisher.stop()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
