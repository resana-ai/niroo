"""One row the receiver will never take must not hold up the others, and an outage loses nothing.
The relay meets the real errors of the Kafka client, and the calls go through Niroo's real client."""

import json

import httpx
import pytest
from aiokafka.errors import (
    KafkaConnectionError,
    KafkaTimeoutError,
    MessageSizeTooLargeError,
    PolicyViolationError,
)
from sqlalchemy import delete, select

from niroo_api.db import SYSTEM_TENANT, tenant_session
from niroo_api.events import ANSWERS, calls_once, relay_once
from niroo_api.models import OutboxEvent
from niroo_api.services.candidates import FILE_DELETES

from ..conftest import Flow

pytestmark = pytest.mark.integration
PLATFORM = "http://localhost:8090/platform/v1"


class Bus:
    def __init__(self) -> None:
        self.sent: list[str] = []
        self.wrong: dict[str, Exception] = {}

    async def publish(self, topic: str, key: str, value: bytes) -> None:
        wrong = self.wrong.get(value.decode()) or self.wrong.get("all")
        if wrong is not None:
            raise wrong
        self.sent.append(value.decode())


async def store(flow: Flow, *rows: tuple[str, str, bytes]) -> None:
    async with tenant_session(flow.runtime.sessionmaker, SYSTEM_TENANT) as session:
        await session.execute(delete(OutboxEvent))
        session.add_all(
            OutboxEvent(id=f"evt_{at:03}", topic=topic, key=key, payload=payload)
            for at, (topic, key, payload) in enumerate(rows)
        )


async def waiting(flow: Flow) -> list[str]:
    async with tenant_session(flow.runtime.sessionmaker, SYSTEM_TENANT) as session:
        query = select(OutboxEvent.key).where(OutboxEvent.published_at.is_(None))
        return list((await session.scalars(query.order_by(OutboxEvent.id))).all())


async def test_an_event_that_fails_alone_holds_up_only_its_own_record(flow: Flow) -> None:
    bus = Bus()
    flow.runtime.publisher = bus
    names = [("a1", "a"), ("huge", "b"), ("b2", "b"), ("c1", "c"), ("c2", "c"), ("d1", "d")]
    await store(flow, *(("niroo.thing", key, name.encode()) for name, key in names))
    bus.wrong = {"huge": MessageSizeTooLargeError("over"), "c1": PolicyViolationError()}
    while await relay_once(flow.runtime, batch=2):  # the ones that wait do not fill the batch
        pass
    assert bus.sent == ["a1", "b2", "d1"]
    assert await waiting(flow) == ["c", "c"]
    bus.wrong = {}
    assert await relay_once(flow.runtime) == 2
    assert bus.sent == ["a1", "b2", "d1", "c1", "c2"]


async def test_nothing_is_lost_or_sent_twice_while_kafka_is_away(flow: Flow) -> None:
    bus = Bus()
    flow.runtime.publisher = bus
    await store(flow, *(("niroo.thing", name[0], name.encode()) for name in ("a1", "a2", "b1")))
    bus.wrong = {"a2": KafkaTimeoutError()}
    assert await relay_once(flow.runtime) == 1
    bus.wrong = {"all": KafkaConnectionError()}
    assert await relay_once(flow.runtime) == 0
    assert await waiting(flow) == ["a", "b"]
    bus.wrong = {}
    assert await relay_once(flow.runtime) == 2
    assert bus.sent == ["a1", "a2", "b1"]


async def test_a_refused_answer_blocks_nobody_and_an_outage_loses_none(flow: Flow) -> None:
    router = flow.siblings.router
    assert router is not None
    answer = json.dumps({"status": "completed"}).encode()
    rows = [(ANSWERS, f"dsr_{name}", answer) for name in ("gone", "none", "odd", "failing", "good")]
    await store(flow, *rows, (FILE_DELETES, "f_1", b'{"key": "biz/a.pdf", "business": "biz_1"}'))
    core = {
        name: router.post(f"{PLATFORM}/dsr/dsr_{name}/result")
        for name in ("gone", "none", "odd", "failing", "good")
    }
    for route in core.values():
        route.mock(side_effect=httpx.ReadTimeout("slow"))
    file = router.delete(url__regex=r"http://sourcing.test/internal/v1/files/.+")
    file.mock(return_value=httpx.Response(204))
    assert not await calls_once(flow.runtime, batch=1)
    assert await waiting(flow) == [f"dsr_{name}" for name in core]  # the file store was there
    core["gone"].mock(return_value=httpx.Response(503))
    assert not await calls_once(flow.runtime)
    assert len(await waiting(flow)) == 5

    for name, status in (("gone", 403), ("none", 404), ("odd", 422), ("failing", 500)):
        core[name].mock(side_effect=None, return_value=httpx.Response(status, json={}))
    core["good"].mock(side_effect=None, return_value=httpx.Response(204))
    before = core["good"].call_count
    while await calls_once(flow.runtime, batch=1):
        pass
    # an answer about a person's data that is refused stays open, with its mark
    refused = ["dsr_gone", "dsr_none", "dsr_odd"]
    assert await waiting(flow) == [*refused, "dsr_failing"]
    assert core["good"].call_count == before + 1
    for name in ("gone", "none", "odd", "failing"):
        core[name].mock(return_value=httpx.Response(204))
        if name == "gone":
            assert not await calls_once(flow.runtime)
            assert await waiting(flow) == ["dsr_none", "dsr_odd", "dsr_failing"]
    assert await calls_once(flow.runtime)
    assert await waiting(flow) == []


async def test_a_file_is_asked_to_go_until_it_is_gone(flow: Flow) -> None:
    router = flow.siblings.router
    assert router is not None
    await store(flow, (FILE_DELETES, "f_1", b'{"key": "biz/a.pdf", "business": "biz_1"}'))
    file = router.delete(url__regex=r"http://sourcing.test/internal/v1/files/.+")
    file.mock(return_value=httpx.Response(403, json={}))
    assert not await calls_once(flow.runtime)
    assert await waiting(flow) == ["f_1"]
    file.mock(return_value=httpx.Response(404, json={}))
    assert await calls_once(flow.runtime)
    assert await waiting(flow) == []
