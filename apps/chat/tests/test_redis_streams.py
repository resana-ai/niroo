import asyncio
import os
import uuid
from collections.abc import AsyncIterator, Iterator

import httpx
import pytest
from redis.asyncio import Redis
from testcontainers.community.redis import RedisContainer

from niroo_chat.main import build_runtime
from niroo_chat.streams import RedisStreams
from niroo_common.kv import first_time, hit_rate_limit, lock

from .conftest import settings

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def valkey_url() -> Iterator[str]:
    if port := os.getenv("NIROO_TEST_VALKEY_PORT"):
        yield f"redis://127.0.0.1:{int(port)}/12"
        return
    with RedisContainer("valkey/valkey:9-alpine") as container:
        yield f"redis://{container.get_container_host_ip()}:{container.get_exposed_port(6379)}/0"


@pytest.fixture
async def redis(valkey_url: str) -> AsyncIterator[Redis[bytes]]:
    client: Redis[bytes] = Redis.from_url(valkey_url)
    try:
        yield client
    finally:
        await client.aclose()


async def test_streams_deliver_live_messages_and_history(redis: Redis[bytes]) -> None:
    conversation = "cand:" + uuid.uuid4().hex
    streams = RedisStreams(redis, maxlen=50)
    await streams.append(conversation, {"text": "Hello 👋"})
    history = await streams.history(conversation, 10)
    assert [m["text"] for _, m in history] == ["Hello 👋"]
    cursor = history[-1][0]
    reader = asyncio.create_task(streams.read(conversation, cursor, 2))
    await asyncio.sleep(0.05)
    await streams.append(conversation, {"text": "سؤال اول"})
    fresh = await reader
    assert [m["text"] for _, m in fresh] == ["سؤال اول"]
    assert await streams.read(conversation, fresh[-1][0], 0.05) == []
    await redis.delete(RedisStreams.key(conversation))


async def test_kv_helpers_work_on_valkey(redis: Redis[bytes]) -> None:
    key = "test:" + uuid.uuid4().hex
    assert await first_time(redis, key)
    assert not await first_time(redis, key)
    hits = [await hit_rate_limit(redis, key, 2) for _ in range(3)]
    assert [h[0] for h in hits] == [False, False, True]
    async with lock(redis, key, ttl=5) as first:
        assert first
        async with lock(redis, key, ttl=5, wait=0.1) as second:
            assert not second
    await redis.delete(key)


async def test_long_polls_outlast_the_default_socket_timeout(
    valkey_url: str, redis: Redis[bytes]
) -> None:
    conversation = "cand:" + uuid.uuid4().hex
    async with httpx.AsyncClient() as http:
        rt = build_runtime(settings(redis_url=valkey_url, poll_timeout_seconds=7), http=http)
        reader = asyncio.create_task(rt.streams.read(conversation, None, 7))
        assert await reader == []
        later = asyncio.create_task(rt.streams.read(conversation, None, 7))
        await asyncio.sleep(6)
        await rt.streams.append(conversation, {"text": "Still there?"})
        assert [m["text"] for _, m in await later] == ["Still there?"]
    await redis.delete(RedisStreams.key(conversation))
