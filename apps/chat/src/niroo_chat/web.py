import asyncio
import contextlib
import json
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, Request, WebSocket, WebSocketDisconnect

from niroo_chat import actions, channels
from niroo_chat.channels import message
from niroo_chat.inbound import agent_turn
from niroo_chat.models import DeliveryIn, WebTurnIn
from niroo_chat.runtime import Runtime
from niroo_chat.store import Conversation
from niroo_common import tickets
from niroo_common.kv import lock
from niroo_common.problems import Problem
from niroo_common.security import Principal, require_service

internal = APIRouter(prefix="/internal/v1", include_in_schema=False)
public = APIRouter(prefix="/v1/chat", tags=["chat"])
Api = Annotated[Principal, Depends(require_service("niroo-api"))]
Agent = Annotated[Principal, Depends(require_service("niroo-agent"))]
HISTORY = 50
WS_WAIT = 15


def runtime_of(request: Request) -> Runtime:
    rt: Runtime = request.app.state.runtime
    return rt


@internal.post("/deliveries")
async def deliveries(body: DeliveryIn, request: Request, _: Agent) -> dict[str, Any]:
    rt = runtime_of(request)
    key = f"chat:delivered:{body.message_id}"
    cached = await rt.kv.get(key)
    if cached:
        stored: dict[str, Any] = json.loads(cached)
        return stored
    result = await channels.deliver(rt, body)
    if result["status"] == "sent":
        await rt.kv.set(key, json.dumps(result), ex=7 * 86_400)
    return result


@internal.post("/web-turns")
async def web_turns(body: WebTurnIn, request: Request, _: Api) -> dict[str, Any]:
    rt = runtime_of(request)
    conv = await rt.store.by_conversation(body.conversation)
    if conv is None:
        conv = Conversation(
            conversation=body.conversation,
            party=body.party,
            channel="web",
            business_id=body.business_id,
            user_id=body.user_id,
            candidate_id=body.candidate_id,
        )
    if body.party == "owner" and body.hire_id:
        conv.context["hire_id"] = body.hire_id
    async with lock(rt.kv, f"chat:web:{body.conversation}", ttl=60, wait=30):
        if body.text.strip():
            await channels.to_stream(rt, conv.conversation, message(body.text), author="user")
        if body.action and actions.is_local(conv, body.action):
            outs = await actions.handle(rt, conv, body.action)
        elif conv.party == "owner" and conv.pending.get("reply_to") and body.text.strip():
            outs = await actions.owner_reply(rt, conv, body.text.strip())
        else:
            outs = await agent_turn(
                rt, conv, turn_id=body.turn_id, text=body.text.strip(), action=body.action
            )
        await rt.store.save(conv)
        for out in outs:
            await channels.to_stream(rt, conv.conversation, out)
    return {"messages": outs, "context": conv.context}


def _ticket(rt: Runtime, raw: str) -> tickets.Ticket:
    try:
        return tickets.read(rt.settings.chat_ticket_secret.get_secret_value(), raw)
    except tickets.TicketError as exc:
        raise Problem(401, "unauthenticated", "invalid chat ticket") from exc


def _items(items: list[tuple[str, dict[str, Any]]]) -> list[dict[str, Any]]:
    return [{"id": item_id, **entry} for item_id, entry in items]


@public.get("/poll", summary="Long-poll fallback of the chat WebSocket")
async def poll(
    request: Request,
    authorization: Annotated[str, Header()],
    after: Annotated[str | None, Query(max_length=40)] = None,
) -> dict[str, Any]:
    rt = runtime_of(request)
    scheme, _, raw = authorization.partition(" ")
    if scheme.lower() != "ticket" or not raw:
        raise Problem(401, "unauthenticated")
    ticket = _ticket(rt, raw.strip())
    if after is None:
        history = await rt.streams.history(ticket.conversation, HISTORY)
        cursor = history[-1][0] if history else "0-0"
        return {"items": _items(history), "cursor": cursor}
    found = await rt.streams.read(ticket.conversation, after, rt.settings.poll_timeout_seconds)
    return {"items": _items(found), "cursor": found[-1][0] if found else after}


@public.websocket("/ws")
async def ws(socket: WebSocket) -> None:
    rt: Runtime = socket.app.state.runtime
    await socket.accept()
    try:
        first = await asyncio.wait_for(socket.receive_json(), timeout=10)
        ticket = tickets.read(
            rt.settings.chat_ticket_secret.get_secret_value(), str(first.get("ticket", ""))
        )
    except TimeoutError, tickets.TicketError, ValueError, KeyError, WebSocketDisconnect:
        with contextlib.suppress(Exception):
            await socket.close(code=4401)
        return
    history = await rt.streams.history(ticket.conversation, HISTORY)
    await socket.send_json({"type": "history", "items": _items(history)})
    cursor = history[-1][0] if history else "0-0"
    try:
        while True:
            found = await rt.streams.read(ticket.conversation, cursor, WS_WAIT)
            if found:
                cursor = found[-1][0]
                await socket.send_json({"type": "messages", "items": _items(found)})
            else:
                await socket.send_json({"type": "ping"})
    except WebSocketDisconnect, RuntimeError:
        return
