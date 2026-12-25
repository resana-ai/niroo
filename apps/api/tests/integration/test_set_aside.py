"""What the receiver refuses for good is kept with a mark, found, counted and sent again; what is
about a person's erased or exported data stays open until it is done."""

import json
from typing import Any

import httpx
import pytest
from aiokafka.errors import MessageSizeTooLargeError
from alembic import command
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import create_async_engine
from testcontainers.community.postgres import PostgresContainer

from niroo_api import events
from niroo_api.db import SYSTEM_TENANT, tenant_session
from niroo_api.events import ANSWERS, DEAD, calls_once, keep, purge_published, relay_once
from niroo_api.models import OutboxEvent
from niroo_common.bus import KafkaConsumer
from niroo_common.events import CloudEvent

from ..conftest import Flow, provision
from .test_migrations import config
from .test_relay import PLATFORM, Bus, store

pytestmark = pytest.mark.integration
AGAIN = "UPDATE niroo_api.outbox SET refused = NULL, published_at = NULL WHERE key = :key"


async def marks(flow: Flow) -> dict[str, tuple[str | None, bool]]:
    """What the operator sees: the mark of each row, and whether it is still open."""
    async with tenant_session(flow.runtime.sessionmaker, SYSTEM_TENANT) as session:
        rows = (await session.scalars(select(OutboxEvent))).all()
        return {row.key: (row.refused, row.published_at is None) for row in rows}


async def run(flow: Flow, statement: str, **values: Any) -> None:
    async with tenant_session(flow.runtime.sessionmaker, SYSTEM_TENANT) as session:
        await session.execute(text(statement), values)


async def number(flow: Flow, name: str) -> float:
    page = (await flow.http.get("/metrics")).text
    return float(page.split(f"\n{name} ")[1].split()[0])


async def test_what_is_set_aside_is_found_counted_and_sent_again(flow: Flow) -> None:
    bus = Bus()
    flow.runtime.publisher = bus
    await store(flow, ("niroo.thing", "b", b"huge"))
    bus.wrong = {"huge": MessageSizeTooLargeError("over")}
    assert await relay_once(flow.runtime) == 1
    assert await marks(flow) == {"b": ("entry", False)}
    assert await number(flow, 'niroo_outbox_refused{kind="entry"}') == 1
    assert await number(flow, 'niroo_outbox_refused{kind="deletion"}') == 0
    assert await number(flow, "niroo_outbox_oldest_waiting_seconds") == 0
    await run(flow, "UPDATE niroo_api.outbox SET published_at = now() - interval '30 days'")
    await purge_published(flow.runtime)
    assert await marks(flow) == {"b": ("entry", False)}

    bus.wrong = {}
    await run(flow, AGAIN, key="b")
    await run(flow, "UPDATE niroo_api.outbox SET created_at = now() - interval '1 hour'")
    assert await number(flow, "niroo_outbox_oldest_waiting_seconds") > 3500
    assert await relay_once(flow.runtime) == 1
    assert bus.sent == ["huge"]
    assert await marks(flow) == {"b": (None, False)}
    assert await number(flow, 'niroo_outbox_refused{kind="entry"}') == 0


async def test_an_answer_about_a_persons_data_stays_open_until_core_takes_it(flow: Flow) -> None:
    router = flow.siblings.router
    assert router is not None
    await store(flow, (ANSWERS, "dsr_1", json.dumps({"status": "completed"}).encode()))
    route = router.post(f"{PLATFORM}/dsr/dsr_1/result")
    route.mock(return_value=httpx.Response(403, json={}))
    for _ in range(2):
        assert not await calls_once(flow.runtime)
        assert await marks(flow) == {"dsr_1": ("deletion", True)}
    assert await number(flow, 'niroo_outbox_refused{kind="deletion"}') == 1
    route.mock(return_value=httpx.Response(204))
    assert await calls_once(flow.runtime)
    assert await marks(flow) == {"dsr_1": (None, False)}
    async with tenant_session(flow.runtime.sessionmaker, SYSTEM_TENANT) as session:
        assert await session.scalar(select(OutboxEvent.payload)) == b""


async def test_an_event_that_cannot_be_handled_is_kept_and_a_deletion_stays_open(
    flow: Flow, monkeypatch: pytest.MonkeyPatch
) -> None:
    bus, done = Bus(), list[str]()
    flow.runtime.publisher = bus
    await store(flow)
    broken = True

    def handler(_: Any) -> Any:
        async def handle(event: CloudEvent) -> None:
            if broken:
                raise RuntimeError("a fault of our own")
            done.append(event.subject)

        return handle

    monkeypatch.setattr(events, "handler", handler)

    async def kept(topic: str, payload: bytes) -> None:
        await keep(flow.runtime, topic, payload)

    consumer = KafkaConsumer(
        bootstrap="", group="g", topics=[], handler=handler(None), retries=1, keep=kept
    )
    for topic, kind, subject in (
        ("core.dsr", "core.dsr.requested", "dsr_1"),
        ("core.job", "core.job.closed", "job_1"),
    ):
        event = CloudEvent(type=kind, source="core", subject=subject, data={})
        for _ in range(2):  # read twice, it is still one row
            await consumer._handle(event.to_bytes(), topic, None)
    await consumer._handle(b"not an event", "core.job", None)
    left = {"dsr_1": ("deletion", True), "job_1": ("entry", False), "core.job": ("entry", False)}
    assert await marks(flow) == left
    assert await relay_once(flow.runtime) == 0  # never on the bus
    assert not await calls_once(flow.runtime)
    assert (await marks(flow), bus.sent) == (left, [])

    broken = False
    assert await calls_once(flow.runtime)
    assert done == ["dsr_1"]
    await run(flow, AGAIN, key="job_1")
    assert await calls_once(flow.runtime)
    assert await calls_once(flow.runtime)
    assert done == ["dsr_1", "job_1"]
    assert await marks(flow) == {
        "dsr_1": (None, False),
        "job_1": (None, False),
        "core.job": ("entry", False),
    }


async def test_what_another_service_could_not_handle_goes_back_to_it(flow: Flow) -> None:
    bus = Bus()
    flow.runtime.publisher = bus
    await store(flow)

    async def kept(topic: str, payload: bytes) -> None:
        await keep(flow.runtime, topic, payload)

    async def never(_: CloudEvent) -> None:
        raise AssertionError("a dead letter is only kept")

    consumer = KafkaConsumer(bootstrap="", group="g", topics=DEAD, handler=never, keep=kept)
    event = CloudEvent(type="niroo.int.session.completed", source="niroo", subject="ses_1", data={})
    await consumer._handle(event.to_bytes(), "niroo-int.session.dlq", None)
    assert await marks(flow) == {"ses_1": ("entry", False)}
    assert await relay_once(flow.runtime) == 0
    await run(flow, AGAIN, key="ses_1")
    assert await relay_once(flow.runtime) == 1
    assert bus.sent == [event.to_bytes().decode()]
    assert await marks(flow) == {"ses_1": (None, False)}


def test_rows_that_waited_in_the_version_before_are_kept_open(postgres: PostgresContainer) -> None:
    import asyncio

    url = provision(postgres, "niroo_marks")

    async def sql(statement: str) -> list[Any]:
        engine = create_async_engine(url)
        async with engine.begin() as connection:
            result = await connection.execute(text(statement))
            rows = list(result.all()) if result.returns_rows else []
        await engine.dispose()
        return rows

    def add(event_id: str, topic: str) -> None:
        asyncio.run(
            sql(
                "INSERT INTO niroo_api.outbox (id, topic, key, payload) "  # noqa: S608
                f"VALUES ('{event_id}', '{topic}', '{event_id}', '{{}}')"
            )
        )

    waiting = "SELECT id FROM niroo_api.outbox WHERE published_at IS NULL ORDER BY id"
    command.downgrade(config(url), "0011")
    add("evt_a", "niroo.thing")
    add("evt_b", ANSWERS)
    command.upgrade(config(url), "head")
    assert [row[0] for row in asyncio.run(sql(f"{waiting}"))] == ["evt_a", "evt_b"]
    assert asyncio.run(sql("SELECT 1 FROM niroo_api.outbox WHERE refused IS NOT NULL")) == []
    add("in_c", "incoming")
    command.downgrade(config(url), "0011")
    command.upgrade(config(url), "head")
    assert [row[0] for row in asyncio.run(sql(waiting))] == ["evt_a", "evt_b"]
    assert len(asyncio.run(sql("SELECT id FROM niroo_api.outbox"))) == 3
