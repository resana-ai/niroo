"""Every tool of the manifest is called once, with valid values, against the real API and a real
database. A tool that calls a route that is gone, or sends it something it refuses, fails here.

Each call has a business of its own, so one tool cannot spoil the next. An action that waits for a
person is confirmed, because only then is its route called."""

import json
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import Any

import pytest
from pydantic import TypeAdapter
from sqlalchemy import select

from niroo_api.db import tenant_session
from niroo_api.mcp.actions import api_routes, body_type
from niroo_api.mcp.catalog import ACTIONS
from niroo_api.mcp.tools import CLASSES
from niroo_api.models import PoolEntry, ShortlistItem
from niroo_common.ids import new_id

from ..conftest import STORY, Flow, service_headers
from .every_tool import Addresses, NoValueError, Repeats, arguments, choices, example, refused
from .test_mcp import call

pytestmark = pytest.mark.integration
PAGE_ACTIONS = ACTIONS
# tool -> why it cannot be called here
NOT_CALLED: dict[str, str] = {}


def day(days: int, hour: int) -> str:
    base = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    return (base + timedelta(days=days)).replace(hour=hour).isoformat()


async def world(flow: Flow, number: int) -> tuple[dict[str, str], dict[str, Any]]:
    """A business with an open hire, two answered applications and a record of every kind."""
    biz, headers = await flow.business(f"usr_every_{number}")
    hire_id, code = await flow.published(headers)
    first, _, _ = await flow.screen(code, "Sara Karimi")
    second, _, _ = await flow.screen(code, "Ali Mohammadi")

    async def made(path: str, body: dict[str, Any], method: str = "POST") -> Any:
        answer = await flow.http.request(method, path, json=body, headers=headers)
        assert answer.is_success, (path, answer.text)
        return answer.json()

    async def rows(path: str) -> list[dict[str, Any]]:
        answer = await flow.http.get(path, headers=headers)
        assert answer.is_success, (path, answer.text)
        data = answer.json()
        found = data if isinstance(data, list) else data["items"]
        return list(found)

    interview = await made(
        "/v1/interviews", {"candidate_id": first, "starts_at": day(3, 13), "kind": "video"}
    )
    decision = await made(f"/v1/candidates/{second}/decisions", {"type": "advance"})
    channel = await made("/v1/channels", {"platform": "bale", "handle": f"every{number}"})
    await made(
        "/v1/settings/availability",
        {"text": "Saturdays and Mondays 4 to 7 pm, but not Monday the 12th"},
        "PUT",
    )
    await flow.pay(headers, "plus")
    await made("/v1/business/members", {"display_name": "Sima", "role": "delegate"})
    asked = await flow.http.post(
        f"/internal/v1/candidates/{first}/questions",
        json={"text": "Is there free staff food during the shift?"},
        headers=service_headers("niroo-agent", biz),
    )
    assert asked.status_code == 201, asked.text
    entry, now = new_id("pool"), datetime.now(UTC)
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        session.add(
            PoolEntry(
                id=entry,
                tenant_id=biz,
                business_id=biz,
                candidate_id=second,
                source_hire_id=hire_id,
                consent_ref="cns_every_tool",
                joined_at=now,
                expires_at=now + timedelta(days=90),
            )
        )
        listed = await session.scalar(
            select(ShortlistItem.id).where(ShortlistItem.candidate_id == first)
        )
    members = await rows("/v1/business/members")
    return headers, {
        "hire_id": hire_id,
        "candidate_id": first,
        "candidate_ids": [first],
        "interview_id": interview["id"],
        "decision_id": decision["decision_id"],
        "channel_id": channel["id"],
        "member_id": next(m["id"] for m in members if m["role"] != "owner"),
        "question_id": asked.json()["question_id"],
        "shortlist_item_id": listed,
        "publication_id": (await rows(f"/v1/hires/{hire_id}/publications"))[0]["id"],
        "item_id": (await rows("/v1/memory"))[0]["id"],
        "activity": (await rows("/v1/activity"))[0]["id"],
        "entry_id": entry,
        "templates": (await flow.http.get("/v1/settings/templates", headers=headers)).json(),
        "phone": "09121112244",
        "starts_at": day(5, 13),
        "powers": ["message"],
        "text": STORY,
        "provider": "jobinja",
        "url": f"https://example.com/people/{number}",
    }


def table(w: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """The values a schema alone cannot tell, by tool or by tool and choice."""
    return {
        "undo_action": {"item_id": w["activity"]},
        "update_hire": {"area": "Eram"},
        "update_ad": {"change_note": "Shorter"},
        "record_decision": {"type": "advance"},
        "message_candidate": {"text": "Please bring your papers."},
        "change_business": {"area": "Eram"},
        "change_interview": {"starts_at": day(6, 13)},
        "change_settings templates": {"values": w["templates"]},
        "change_settings availability": {
            "values": {"text": "Saturdays 4 to 7 pm", "confirm": True}
        },
        "change_settings autonomy": {
            "values": {
                "profile": "act_with_approval",
                "auto_actions": ["message_ack"],
                "daily_caps": {"auto_messages": 40, "invites": 10},
                "quiet_hours": {"start": "21:00", "end": "08:00"},
            }
        },
        "change_channel connect": {"values": {"platform": "telegram", "handle": "every_jobs"}},
        "set_my_notifications": {"digest_enabled": True},
        "answer_candidate_question": {"answer": "Yes, one free meal per shift."},
        "publish_ad": {"channels": [{"channel": "resana"}]},
        "regenerate_ad": {"instruction": "make it shorter"},
        "set_screening_questions": {
            "items": [
                {"key": key, "order": place, "text": said, "type": "yes_no", "criterion": key}
                for place, (key, said) in enumerate(
                    (
                        ("shift", "Can you work evenings?"),
                        ("experience", "Have you worked in a cafe before?"),
                        ("start", "Can you start this month?"),
                    )
                )
            ]
        },
    }


async def said_by(flow: Flow, headers: dict[str, str], tool: str, **given: Any) -> dict[str, Any]:
    """The tool's answer; a refusal comes as plain words, not as JSON."""
    try:
        return await call(flow, headers, tool, **given)
    except json.JSONDecodeError as exc:
        return {"error": exc.doc}


async def test_every_tool_reaches_its_route_with_valid_values(
    flow: Flow, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def unlimited(*_: Any) -> tuple[bool, int, int]:
        return False, 1, 60

    # one address applies twice per tool here, more often than the public form allows
    monkeypatch.setattr("niroo_api.api.deps.hit_rate_limit", unlimited)
    repeats = Repeats(monkeypatch)
    addresses = Addresses(monkeypatch)
    listed = await flow.http.post(
        "/mcp/",
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        headers={
            "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": "2025-11-25",
        },
    )
    tools = listed.json()["result"]["tools"]
    assert len(tools) > 50
    failed: dict[str, str] = {}
    number = 0
    for tool in tools:
        name = tool["name"]
        if name in NOT_CALLED:
            continue
        choice, options = choices(tool)
        for option in options:
            number += 1
            label = f"{name} {option}".strip()
            headers, w = await world(flow, number)
            fixed = table(w)
            given = {**fixed.get(name, {}), **fixed.get(label, {})}
            known = tool["inputSchema"].get("properties", {})
            if choice:
                given[choice] = option
                given.update({n: w[n] for n in known if n in w and n not in given})
            try:
                if choice and "values" in known and "values" not in given:
                    route = api_routes()[PAGE_ACTIONS[name].route[option]]  # type: ignore[index]
                    if (model := body_type(route)) is not None:
                        schema = TypeAdapter(model).json_schema()
                        given["values"] = example(schema, schema, "values", w)
                filled = arguments(tool, w, given)
                bare = partial(said_by, flow, headers, name)
                if wrong := await addresses(ACTIONS.get(name), option, filled, bare):
                    failed[f"{label} address"] = wrong
                keyed = {**headers, "Idempotency-Key": f"every:{label}"}
                answer = await said_by(flow, keyed, name, **filled)
            except NoValueError as exc:
                failed[label] = f"no value for {exc}"
                continue
            if CLASSES[name] != "read" and (
                wrong := await repeats(partial(said_by, flow, keyed, name, **filled), answer)
            ):
                failed[label] = wrong
            elif draft := answer.get("draft_id"):
                if PAGE_ACTIONS.get(name) is None:
                    failed[label] = f"unexpected card: {answer}"
                    continue
                done = await flow.http.post(f"/v1/approvals/{draft}/confirm", headers=headers)
                if done.status_code in (404, 405, 422):
                    failed[label] = f"{done.status_code} {done.text[:300]}"
            elif said := refused(answer):
                failed[label] = said
    assert failed == {}
    assert set(NOT_CALLED) <= {t["name"] for t in tools}
