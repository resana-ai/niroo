import hashlib
import json
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any, Protocol


class KV(Protocol):
    async def get(self, key: str) -> Any: ...
    async def set(self, key: str, value: Any, ex: int | None = None, nx: bool = False) -> Any: ...
    async def delete(self, *keys: str) -> Any: ...
    async def incr(self, key: str) -> Any: ...
    async def expire(self, key: str, seconds: int) -> Any: ...


class MemoryKV:
    def __init__(self) -> None:
        self.data: dict[str, tuple[Any, float | None]] = {}

    def _alive(self, key: str) -> bool:
        item = self.data.get(key)
        if item is None:
            return False
        if item[1] is not None and item[1] < time.time():
            del self.data[key]
            return False
        return True

    async def get(self, key: str) -> Any:
        return self.data[key][0] if self._alive(key) else None

    async def set(self, key: str, value: Any, ex: int | None = None, nx: bool = False) -> Any:
        if nx and self._alive(key):
            return None
        self.data[key] = (
            value if isinstance(value, bytes) else str(value).encode(),
            time.time() + ex if ex else None,
        )
        return True

    async def delete(self, *keys: str) -> Any:
        for key in keys:
            self.data.pop(key, None)
        return len(keys)

    async def incr(self, key: str) -> Any:
        current = int((await self.get(key)) or 0) + 1
        expiry = self.data[key][1] if self._alive(key) else None
        self.data[key] = (str(current).encode(), expiry)
        return current

    async def expire(self, key: str, seconds: int) -> Any:
        if self._alive(key):
            self.data[key] = (self.data[key][0], time.time() + seconds)
        return True


def as_text(value: Any) -> str:
    return value.decode() if isinstance(value, bytes) else str(value)


async def first_time(kv: KV, key: str, ttl: int = 86_400) -> bool:
    return bool(await kv.set(key, "1", ex=ttl, nx=True))


async def hit_rate_limit(kv: KV, key: str, limit: int, window: int = 60) -> tuple[bool, int, int]:
    bucket = int(time.time() // window)
    full = f"rl:{key}:{bucket}"
    count = int(await kv.incr(full))
    if count == 1:
        await kv.expire(full, window)
    reset = window - int(time.time() % window)
    return count > limit, max(limit - count, 0), reset


@asynccontextmanager
async def lock(kv: KV, key: str, ttl: int = 10, wait: float = 5.0) -> AsyncIterator[bool]:
    import asyncio

    token = uuid.uuid4().hex
    deadline = time.monotonic() + wait
    acquired = False
    while time.monotonic() < deadline:
        if await kv.set(f"lock:{key}", token, ex=ttl, nx=True):
            acquired = True
            break
        await asyncio.sleep(0.05)
    try:
        yield acquired
    finally:
        if acquired:
            current = await kv.get(f"lock:{key}")
            if current in (token, token.encode()):
                await kv.delete(f"lock:{key}")


def body_hash(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


async def remember_response(
    kv: KV, key: str, request_hash: str, status: int, body: bytes, ttl: int = 86_400
) -> None:
    payload = json.dumps({"hash": request_hash, "status": status, "body": body.decode()})
    await kv.set(f"idem:{key}", payload, ex=ttl)


async def recall_response(kv: KV, key: str) -> dict[str, Any] | None:
    raw = await kv.get(f"idem:{key}")
    if raw is None:
        return None
    data: dict[str, Any] = json.loads(raw)
    return data
