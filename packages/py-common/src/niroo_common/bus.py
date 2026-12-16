import asyncio
import contextlib
from collections.abc import Awaitable, Callable
from typing import Protocol

from niroo_common.delivery import core_says
from niroo_common.events import CloudEvent
from niroo_common.telemetry import get_logger

Handler = Callable[[CloudEvent], Awaitable[None]]
Keep = Callable[[str, bytes], Awaitable[object]]
log = get_logger("niroo.bus")


class Publisher(Protocol):
    async def publish(self, topic: str, key: str, value: bytes) -> None: ...


class MemoryBus:
    def __init__(self) -> None:
        self.messages: list[tuple[str, str, bytes]] = []
        self.handlers: dict[str, list[Handler]] = {}

    async def publish(self, topic: str, key: str, value: bytes) -> None:
        self.messages.append((topic, key, value))
        for handler in self.handlers.get(topic, []):
            await handler(CloudEvent.from_bytes(value))

    def subscribe(self, topic: str, handler: Handler) -> None:
        self.handlers.setdefault(topic, []).append(handler)

    def events(self, event_type: str | None = None) -> list[CloudEvent]:
        decoded = [CloudEvent.from_bytes(v) for _, _, v in self.messages]
        return [e for e in decoded if event_type is None or e.type == event_type]


class KafkaPublisher:
    def __init__(self, bootstrap: str, client_id: str) -> None:
        from aiokafka import AIOKafkaProducer

        self._producer = AIOKafkaProducer(
            bootstrap_servers=bootstrap, client_id=client_id, acks="all", enable_idempotence=True
        )
        self._started = False

    async def start(self) -> None:
        await self._producer.start()
        self._started = True

    async def stop(self) -> None:
        if self._started:
            await self._producer.stop()

    async def publish(self, topic: str, key: str, value: bytes) -> None:
        await self._producer.send_and_wait(
            topic,
            key=key.encode(),
            value=value,
            headers=[("content-type", b"application/cloudevents+json")],
        )


class KafkaConsumer:
    def __init__(
        self,
        *,
        bootstrap: str,
        group: str,
        topics: list[str],
        handler: Handler,
        retries: int = 5,
        keep: Keep | None = None,
    ) -> None:
        """``keep`` stores an event that could not be handled where a person finds it; without it
        the event goes to ``<topic>.dlq``, and the API keeps it (``niroo_api.events.keep``)."""
        self.keep = keep
        self.bootstrap = bootstrap
        self.group = group
        self.topics = topics
        self.handler = handler
        self.retries = retries
        self._task: asyncio.Task[None] | None = None
        self._stopping = asyncio.Event()

    async def start(self) -> None:
        self._task = asyncio.create_task(self._run(), name=f"consumer-{self.group}")

    async def stop(self) -> None:
        self._stopping.set()
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task

    async def _run(self) -> None:
        from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
        from aiokafka.errors import KafkaError

        while not self._stopping.is_set():
            consumer = AIOKafkaConsumer(
                *self.topics,
                bootstrap_servers=self.bootstrap,
                group_id=self.group,
                enable_auto_commit=False,
                auto_offset_reset="earliest",
            )
            dlq = AIOKafkaProducer(bootstrap_servers=self.bootstrap)
            try:
                await consumer.start()
                await dlq.start()
                async for message in consumer:
                    await self._handle(message.value, message.topic, dlq)
                    await consumer.commit()
            except asyncio.CancelledError:
                raise
            except KafkaError as exc:
                log.warning("consumer.reconnect", group=self.group, error=type(exc).__name__)
                await asyncio.sleep(2)
            finally:
                with contextlib.suppress(Exception):
                    await consumer.stop()
                with contextlib.suppress(Exception):
                    await dlq.stop()

    async def _handle(self, raw: bytes | None, topic: str, dlq: object) -> None:
        if raw is None:
            return
        try:
            event = CloudEvent.from_bytes(raw)
        except ValueError, KeyError:
            log.error("consumer.malformed", topic=topic)  # noqa: TRY400 - the trace holds the payload
            await self._set_aside(topic, raw, dlq)
            return
        if topic.endswith(".dlq"):
            await self._set_aside(topic, raw, dlq)
            return
        attempt = failures = 0
        while failures < self.retries:
            attempt += 1
            try:
                await self.handler(event)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                # while the other side is away the event waits; only a fault of its own counts
                failures += core_says(exc) != "away"
                log.warning(
                    "consumer.retry",
                    event_id=event.id,
                    type=event.type,
                    attempt=attempt,
                    error=type(exc).__name__,
                )
                await asyncio.sleep(min(0.2 * 2 ** min(attempt, 8), 5))
            else:
                return
        log.error("consumer.dead_letter", event_id=event.id, type=event.type)
        await self._set_aside(topic, raw, dlq)

    async def _set_aside(self, topic: str, raw: bytes, dlq: object) -> None:
        if self.keep is None:
            send = getattr(dlq, "send_and_wait", None)
            if send is not None:
                await send(f"{topic}.dlq", value=raw)
            return
        while True:
            try:
                await self.keep(topic, raw)
            except Exception as exc:  # the event is read no further before it is stored
                log.warning("consumer.keep_failed", topic=topic, error=type(exc).__name__)
                await asyncio.sleep(1)
            else:
                return
