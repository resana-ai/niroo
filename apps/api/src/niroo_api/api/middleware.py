import hashlib
import json
from collections.abc import Callable
from typing import Any

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from niroo_common.kv import KV, recall_response, remember_response
from niroo_common.problems import problem_body


class RateLimitHeaders:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def wrapped(message: Message) -> None:
            if message["type"] == "http.response.start":
                state = scope.get("state") or {}
                limit = state.get("ratelimit")
                if limit:
                    headers = list(message.get("headers", []))
                    headers += [
                        (b"ratelimit-limit", str(limit[0]).encode()),
                        (b"ratelimit-remaining", str(limit[1]).encode()),
                        (b"ratelimit-reset", str(limit[2]).encode()),
                    ]
                    message["headers"] = headers
            await send(message)

        await self.app(scope, receive, wrapped)


class Idempotency:
    def __init__(self, app: ASGIApp, kv: Callable[[], KV]) -> None:
        self.app = app
        self.kv = kv

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] != "POST":
            await self.app(scope, receive, send)
            return
        headers = dict(scope.get("headers") or [])
        key = headers.get(b"idempotency-key")
        if not key or scope["path"].startswith("/mcp"):  # a tool call has its own rule: mcp/once.py
            await self.app(scope, receive, send)
            return
        chunks: list[bytes] = []
        more = True
        while more:
            message = await receive()
            chunks.append(message.get("body", b""))
            more = message.get("more_body", False)
        body = b"".join(chunks)
        caller = b"\0".join(
            headers.get(name, b"")
            for name in (
                b"authorization",
                b"x-resana-org",
                b"x-niroo-business",
                b"x-niroo-acting-user",
            )
        )
        storage_key = "niroo:" + hashlib.sha256(caller + b"\0" + key).hexdigest()
        request_hash = hashlib.sha256(
            b"\0".join([scope["path"].encode(), scope.get("query_string", b""), body])
        ).hexdigest()
        store = self.kv()
        reservation = f"idem:{storage_key}"
        pending = json.dumps({"hash": request_hash, "status": 0})
        if not await store.set(reservation, pending, ex=86_400, nx=True):
            recalled = await recall_response(store, storage_key)
            if recalled is not None and recalled["hash"] != request_hash:
                status, reason = 422, "idempotency-key-reused"
            elif recalled is None or not recalled["status"]:
                # A concurrent refusal may have just released its reservation. Only
                # a successful SET NX grants the right to perform the operation.
                status, reason = 409, "idempotency-in-progress"
            else:
                await _send(
                    send,
                    int(recalled["status"]),
                    recalled["body"].encode(),
                    b"application/json",
                    replay=True,
                )
                return
            payload = problem_body(status, reason, detail=None, instance=scope["path"])
            await _send(
                send,
                status,
                json.dumps(payload, ensure_ascii=False).encode(),
                b"application/problem+json",
            )
            return

        sent = False

        async def replay_receive() -> Message:
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        status = 500
        captured: list[bytes] = []

        async def capture(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            elif message["type"] == "http.response.body":
                captured.append(message.get("body", b""))
            await send(message)

        try:
            await self.app(scope, replay_receive, capture)
        finally:
            if status >= 400:
                await store.delete(reservation)
        if status < 400:
            await remember_response(store, storage_key, request_hash, status, b"".join(captured))


async def _send(
    send: Send, status: int, body: bytes, content_type: bytes, *, replay: bool = False
) -> None:
    headers: list[Any] = [
        (b"content-type", content_type),
        (b"content-length", str(len(body)).encode()),
    ]
    if replay:
        headers.append((b"idempotent-replayed", b"true"))
    await send({"type": "http.response.start", "status": status, "headers": headers})
    await send({"type": "http.response.body", "body": body})
