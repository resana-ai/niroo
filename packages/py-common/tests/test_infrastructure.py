import asyncio
import os
from collections.abc import AsyncIterator, Callable, Iterator

import pytest
from aiokafka import AIOKafkaConsumer
from aiokafka.admin import AIOKafkaAdminClient, NewTopic
from redis.asyncio import Redis
from testcontainers.community.kafka import RedpandaContainer
from testcontainers.community.valkey import ValkeyContainer

from niroo_common import kv
from niroo_common.bus import KafkaConsumer, KafkaPublisher
from niroo_common.events import CloudEvent

pytestmark = pytest.mark.integration


TOPICS = ["niroo.hire", "niroo.shortlist", "niroo.shortlist.dlq"]


@pytest.fixture(scope="module")
def redpanda() -> Iterator[str]:
    if port := os.environ.get("NIROO_TEST_KAFKA_PORT"):
        # An isolated loopback broker for sandboxes without Docker.
        yield f"127.0.0.1:{int(port)}"
        return
    with RedpandaContainer("redpandadata/redpanda:v25.2.9") as container:
        yield container.get_bootstrap_server()


@pytest.fixture
async def bootstrap(redpanda: str) -> str:
    admin = AIOKafkaAdminClient(bootstrap_servers=redpanda)
    await admin.start()
    try:
        missing = set(TOPICS) - set(await admin.list_topics())
        if missing:
            await admin.create_topics([NewTopic(t, 1, 1) for t in sorted(missing)])
    finally:
        await admin.close()
    return redpanda


@pytest.fixture(scope="module")
def valkey_url() -> Iterator[str]:
    if port := os.environ.get("NIROO_TEST_VALKEY_PORT"):
        # Reserve a separate empty database per check. Never clear a supplied server.
        yield f"redis://127.0.0.1:{int(port)}"
        return
    with ValkeyContainer("valkey/valkey:9-alpine") as valkey:
        yield f"redis://{valkey.get_host()}:{valkey.get_exposed_port()}"


@pytest.fixture(scope="module")
def database_numbers() -> Iterator[int]:
    return iter(range(15, 0, -1))


@pytest.fixture
async def store(valkey_url: str, database_numbers: Iterator[int]) -> AsyncIterator[Redis]:
    database = next(database_numbers)
    async with Redis.from_url(f"{valkey_url}/{database}") as client:
        assert await client.dbsize() == 0, "Use a fresh test-only Valkey server"
        yield client


async def until(condition: Callable[[], object], timeout: float = 30) -> None:
    deadline = asyncio.get_running_loop().time() + timeout
    while not condition():
        if asyncio.get_running_loop().time() > deadline:
            raise TimeoutError
        await asyncio.sleep(0.1)


async def test_published_events_reach_a_consumer_group(bootstrap: str) -> None:
    received: list[CloudEvent] = []

    async def handle(event: CloudEvent) -> None:
        received.append(event)

    publisher = KafkaPublisher(bootstrap, "niroo-test")
    await publisher.start()
    consumer = KafkaConsumer(
        bootstrap=bootstrap, group="niroo-test", topics=["niroo.hire"], handler=handle
    )
    await consumer.start()
    try:
        event = CloudEvent(
            "niroo.hire.started", "niroo-api", "hire_1", {"hire_id": "hire_1"}, tenant_id="biz_1"
        )
        await publisher.publish(event.topic, "hire_1", event.to_bytes())
        await until(lambda: received)
    finally:
        await consumer.stop()
        await publisher.stop()
    assert received[0].id == event.id
    assert received[0].tenant_id == "biz_1"
    assert received[0].data == {"hire_id": "hire_1"}


async def test_a_failing_handler_retries_then_dead_letters(bootstrap: str) -> None:
    attempts: list[str] = []

    async def broken(event: CloudEvent) -> None:
        attempts.append(event.id)
        raise RuntimeError("boom")

    publisher = KafkaPublisher(bootstrap, "niroo-test")
    await publisher.start()
    consumer = KafkaConsumer(
        bootstrap=bootstrap,
        group="niroo-dlq-test",
        topics=["niroo.shortlist"],
        handler=broken,
        retries=2,
    )
    dead = AIOKafkaConsumer(
        "niroo.shortlist.dlq",
        bootstrap_servers=bootstrap,
        group_id="niroo-dlq-reader",
        auto_offset_reset="earliest",
    )
    await consumer.start()
    await dead.start()
    try:
        await publisher.publish("niroo.shortlist", "k", b"not json")
        event = CloudEvent("niroo.shortlist.ready", "niroo-api", "hire_2", {"hire_id": "hire_2"})
        await publisher.publish(event.topic, "hire_2", event.to_bytes())
        malformed = await asyncio.wait_for(dead.getone(), timeout=60)
        assert malformed.value == b"not json"
        message = await asyncio.wait_for(dead.getone(), timeout=60)
    finally:
        await dead.stop()
        await consumer.stop()
        await publisher.stop()
    assert attempts == [event.id, event.id]
    assert CloudEvent.from_bytes(message.value or b"").id == event.id


async def test_rate_limits_count_per_window(store: Redis) -> None:
    results = [await kv.hit_rate_limit(store, "phone:1", limit=2) for _ in range(3)]
    assert [blocked for blocked, _, _ in results] == [False, False, True]
    assert results[0][1] == 1
    assert 0 < await store.ttl(next(iter(await store.keys("rl:phone:1:*")))) <= 60


async def test_first_time_and_idempotent_responses(store: Redis) -> None:
    assert await kv.first_time(store, "update:1") is True
    assert await kv.first_time(store, "update:1") is False
    await kv.remember_response(store, "abc", kv.body_hash(b"{}"), 201, b'{"id": 1}')
    assert await kv.recall_response(store, "abc") == {
        "hash": kv.body_hash(b"{}"),
        "status": 201,
        "body": '{"id": 1}',
    }
    assert await kv.recall_response(store, "missing") is None


async def test_locks_are_exclusive_and_released(store: Redis) -> None:
    async with kv.lock(store, "hire:1") as first, kv.lock(store, "hire:1", wait=0.2) as second:
        assert first is True
        assert second is False
    async with kv.lock(store, "hire:1", wait=0.2) as again:
        assert again is True
    assert await store.get("lock:hire:1") is None
