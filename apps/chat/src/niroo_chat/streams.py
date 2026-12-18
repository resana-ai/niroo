import asyncio
import contextlib
import json
import time
from collections import defaultdict
from typing import Any, Protocol

from redis.asyncio import Redis

Item = tuple[str, dict[str, Any]]


class Streams(Protocol):
    async def append(self, conversation: str, message: dict[str, Any]) -> str: ...

    async def read(self, conversation: str, after: str | None, timeout: float) -> list[Item]: ...

    async def history(self, conversation: str, limit: int) -> list[Item]: ...


class MemoryStreams:
    def __init__(self, maxlen: int = 300) -> None:
        self.maxlen = maxlen
        self.items: dict[str, list[Item]] = defaultdict(list)
        self.changed: dict[str, asyncio.Event] = defaultdict(asyncio.Event)
        self.seq = 0

    async def append(self, conversation: str, message: dict[str, Any]) -> str:
        self.seq += 1
        item_id = f"{int(time.time() * 1000)}-{self.seq}"
        bucket = self.items[conversation]
        bucket.append((item_id, message))
        del bucket[: max(0, len(bucket) - self.maxlen)]
        event = self.changed.pop(conversation, None)
        if event is not None:
            event.set()
        return item_id

    def _after(self, conversation: str, after: str | None) -> list[Item]:
        bucket = self.items.get(conversation, [])
        if after is None:
            return []
        return [item for item in bucket if _key(item[0]) > _key(after)]

    async def read(self, conversation: str, after: str | None, timeout: float) -> list[Item]:
        bucket = self.items.get(conversation, [])
        start = after or (bucket[-1][0] if bucket else "0-0")
        found = self._after(conversation, start)
        if found or timeout <= 0:
            return found
        event = self.changed[conversation]
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(event.wait(), timeout=timeout)
        return self._after(conversation, start)

    async def history(self, conversation: str, limit: int) -> list[Item]:
        return list(self.items.get(conversation, [])[-limit:])


def _key(item_id: str) -> tuple[int, int]:
    left, _, right = item_id.partition("-")
    return int(left or 0), int(right or 0)


class RedisStreams:
    def __init__(self, redis: Redis[bytes], maxlen: int = 300, ttl_days: int = 30) -> None:
        self.redis = redis
        self.maxlen = maxlen
        self.ttl = ttl_days * 86_400

    @staticmethod
    def key(conversation: str) -> str:
        return f"chat:stream:{conversation}"

    async def append(self, conversation: str, message: dict[str, Any]) -> str:
        key = self.key(conversation)
        item_id = await self.redis.xadd(
            key,
            {"m": json.dumps(message, ensure_ascii=False)},
            maxlen=self.maxlen,
            approximate=True,
        )
        await self.redis.expire(key, self.ttl)
        return item_id.decode() if isinstance(item_id, bytes) else str(item_id)

    @staticmethod
    def _decode(rows: Any) -> list[Item]:
        items: list[Item] = []
        for raw_id, fields in rows:
            item_id = raw_id.decode() if isinstance(raw_id, bytes) else str(raw_id)
            payload = fields.get(b"m") or fields.get("m") or b"{}"
            items.append((item_id, json.loads(payload)))
        return items

    async def read(self, conversation: str, after: str | None, timeout: float) -> list[Item]:
        response = await self.redis.xread(
            {self.key(conversation): after or "$"}, block=int(timeout * 1000) or None, count=100
        )
        if not response:
            return []
        return self._decode(response[0][1])

    async def history(self, conversation: str, limit: int) -> list[Item]:
        rows = await self.redis.xrevrange(self.key(conversation), count=limit)
        return list(reversed(self._decode(rows)))
