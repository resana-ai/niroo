import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
import yaml

from niroo_api.core_registration import manifest
from niroo_api.db import tenant_session
from niroo_api.mcp import CLASSES
from niroo_api.mcp.actions import fill, shown
from niroo_api.mcp.coverage import NO_TOOL, OTHER_TOOLS, covered, document
from niroo_api.mcp.rows import Rows
from niroo_api.mcp.tools import server
from niroo_api.models import PendingAction
from niroo_common.problems import Problem

from ..conftest import Flow, owner_headers
from .test_mcp import call

ROOT = Path(__file__).parents[4]
pytestmark = pytest.mark.integration


def test_every_action_of_the_pages_has_a_tool_or_a_reason() -> None:
    paths = json.loads((ROOT / "apps" / "api" / "openapi.json").read_text("utf-8"))["paths"]
    routes = {
        f"{method.upper()} {path}"
        for full, methods in paths.items()
        if full.startswith("/v1/")
        and not (path := full.removeprefix("/v1")).startswith(("/public/", "/ops/"))
        for method in methods
    }
    tools, reasons = set(covered()), set(NO_TOOL)
    assert routes - tools - reasons == set()
    assert (tools | reasons) - routes == set()
    assert tools & reasons == set()
    assert set(OTHER_TOOLS.values()) <= set(CLASSES)
    assert (ROOT / "docs" / "agent-actions.md").read_text("utf-8") == document()
    product = yaml.safe_load((ROOT / "deploy" / "resana" / "product.yaml").read_text("utf-8"))
    assert product["tools"] == CLASSES


async def test_the_assistant_gets_no_new_permission(flow: Flow) -> None:
    assert manifest(flow.runtime.settings)["agent_scopes"] == [
        "niroo.approvals:write",
        "niroo.billing:write",
        "niroo.candidates:read",
        "niroo.candidates:write",
        "niroo.hires:read",
        "niroo.hires:write",
        "niroo.interviews:read",
        "niroo.settings:read",
    ]


def test_ids_and_answers_are_cleaned() -> None:
    for wrong in ("../hires", "..", "a/b", "a?x=1", "", None):
        with pytest.raises(Problem):
            fill("/hires/{hire_id}", {"hire_id": wrong})
    rows = Rows(21, 20)
    raw = {"phone": "1", "text": "Call 09121112233", "rows": [{"token": "x"}] * 30}
    assert shown(raw, rows)["rows"] == [{}] * 10
    assert rows.told() == {"rows_shown": {"rows": "21 to 30 of 30"}}
    rows = Rows(None, 20)
    seen = shown(raw, rows)
    assert rows.told()["rows_shown"] == {"rows": "1 to 20 of 30"}
    assert "rows_from=21" in rows.told()["more"]
    assert seen == {"text": "Call [phone]", "rows": [{}] * 20}


async def test_a_write_acts_and_a_read_shows_it(flow: Flow) -> None:
    _, headers = await flow.business("usr_act_write")
    hire_id, code = await flow.published(headers)
    person, _, _ = await flow.screen(code, "Sara Karimi")
    done = await call(flow, headers, "update_hire", hire_id=hire_id, area="Eram")
    assert done["status"] == "done", done
    assert done["page"].endswith(f"/hires/{hire_id}")
    assert done["undo"]
    assert (await call(flow, headers, "get_hire", hire_id=hire_id))["area"] == "Eram"
    noted = await call(
        flow, headers, "add_candidate_note", candidate_id=person, body="Asked about parking"
    )
    assert noted["status"] == "done", noted
    seen = await call(flow, headers, "get_candidate", candidate_id=person)
    assert seen["notes"][0]["body"] == "Asked about parking"
    assert not {"phone", "full_name", "cv", "handoffs"} & set(seen)


async def test_pay_is_sent_in_toman_kept_in_rials_and_said_in_words(flow: Flow) -> None:
    _, headers = await flow.business("usr_act_pay")
    hire_id, _ = await flow.published(headers)

    async def kept() -> tuple[int, int]:
        salary = (await flow.http.get(f"/v1/hires/{hire_id}", headers=headers)).json()["salary"]
        return salary["min"], salary["max"]

    before = await kept()
    for wrong, said in (
        ({"salary_min_toman": 25, "salary_max_toman": 35}, "25 million toman send 25000000"),
        ({"salary_min_toman": 250_000_000}, "it is 25 million toman: send 25000000"),
        ({"salary_min_toman": 35_000_000, "salary_max_toman": 25_000_000}, "more than the highest"),
        ({"salary_min": 25}, "not possible"),
    ):
        refused = await call(flow, headers, "update_hire", hire_id=hire_id, **wrong)
        assert refused["error"] == "validation-error", refused
        assert said in refused["detail"]
    assert await kept() == before
    done = await call(
        flow,
        headers,
        "update_hire",
        hire_id=hire_id,
        salary_min_toman="۲۵۰۰۰۰۰۰",
        salary_max_toman=35_000_000,
    )
    assert done["salary_in_words"]["fa"] == "۲۵ تا ۳۵ میلیون تومان در ماه"
    assert await kept() == (250_000_000, 350_000_000)
    ad = await call(
        flow, headers, "update_ad", hire_id=hire_id, fact_sheet={"salary_max_toman": 32_500_000}
    )
    sheet = ad["result"]["fact_sheet"]
    assert (sheet["salary_min_rial"], sheet["salary_max_rial"]) == (250_000_000, 325_000_000)
    assert sheet["salary_text"].startswith("25–32.5M toman")
    conflicting = await call(
        flow,
        headers,
        "update_ad",
        hire_id=hire_id,
        fact_sheet={"salary_max_toman": 34_000_000, "salary_max_rial": 375_000_000},
    )
    assert conflicting["error"] == "validation-error"
    offered = next(t for t in server._tool_manager.list_tools() if t.name == "update_hire")
    names = set(offered.parameters["properties"])
    assert {"salary_min_toman", "salary_max_toman"} <= names
    assert not {"salary_min", "salary_max"} & names


async def test_every_reading_tool_answers(flow: Flow) -> None:
    _, headers = await flow.business("usr_act_reads")
    hire_id, _ = await flow.published(headers)
    calls: list[tuple[str, dict[str, Any]]] = [
        *(
            ("get_hire_part", {"part": part, "hire_id": hire_id})
            for part in ("ad_versions", "screening_questions", "links", "publications")
        ),
        *(
            ("get_settings", {"part": part})
            for part in ("channels", "autonomy", "templates", "colleagues", "memory")
        ),
        ("get_availability", {}),
        ("get_my_notifications", {}),
    ]
    failed = {}
    for tool, arguments in calls:
        answer = await call(flow, headers, tool, **arguments)
        if "error" in answer:
            failed[f"{tool} {arguments}"] = answer
    assert failed == {}


async def test_refusals_say_why(flow: Flow) -> None:
    biz, headers = await flow.business("usr_act_refused")
    hire_id, _ = await flow.published(headers)
    stranger = await call(
        flow, owner_headers("usr_act_stranger", biz), "update_hire", hire_id=hire_id, area="X"
    )
    assert stranger["error"] == "forbidden"
    narrow = owner_headers("usr_act_refused", biz, scope="niroo.hires:read")
    denied = await call(flow, narrow, "update_hire", hire_id=hire_id, area="X")
    assert denied["error"] == "insufficient-scope"
    missing = await call(flow, headers, "cancel_hire", hire_id="hire_missing")
    assert missing["error"] == "not-found"
    wrong = await call(flow, headers, "get_hire_part", part="everything", hire_id=hire_id)
    assert "screening_questions" in wrong["detail"]


async def test_adding_a_person_waits_for_the_owners_card(flow: Flow) -> None:
    _, headers = await flow.business("usr_act_outward")
    hire_id, _ = await flow.published(headers)
    added = await call(
        flow,
        headers,
        "add_candidate",
        hire_id=hire_id,
        name="Reza Ahmadi",
        phone="09121112244",
        send_link=True,
    )
    assert added["status"] == "pending_approval", added
    assert "9121112244" not in json.dumps(added)
    cards = await call(flow, headers, "list_approvals")
    assert added["approval_id"] in [card["approval_id"] for card in cards["items"]]


async def test_a_critical_action_waits_for_its_person(flow: Flow) -> None:
    biz, headers = await flow.business("usr_act_critical")
    hire_id, _ = await flow.published(headers)
    held = await call(flow, headers, "cancel_hire", hire_id=hire_id)
    assert held["status"] == "requires_human", held
    draft = held["draft_id"]
    assert held["confirm_url"].endswith(f"/approvals#{draft}")
    assert (await call(flow, headers, "get_hire", hire_id=hire_id))["state"] != "cancelled"
    [card] = [
        c
        for c in (await flow.http.get("/v1/approvals", headers=headers)).json()
        if c["id"] == draft
    ]
    assert card["payload"] == {
        "name": "cancel_hire",
        "values": {"hire_id": hire_id},
        "page": f"/hires/{hire_id}",
    }
    assert draft not in json.dumps(await call(flow, headers, "list_approvals"))

    invited = await flow.http.post(
        "/v1/business/members", json={"display_name": "Sima", "role": "viewer"}, headers=headers
    )
    token = invited.json()["invite_url"].rsplit("/", 1)[1]
    await flow.http.post(
        "/v1/business/members/accept", json={"token": token}, headers=owner_headers("usr_act_two")
    )
    other = owner_headers("usr_act_two", biz)
    path = f"/v1/approvals/{draft}"
    assert draft not in (await flow.http.get("/v1/approvals", headers=other)).text
    assert (await flow.http.get(path, headers=other)).status_code == 404
    assert (await flow.http.post(f"{path}/confirm", headers=other)).status_code == 404
    agent = owner_headers("usr_act_critical", biz, **{"resana:actor": "agent"})
    assert (await flow.http.post(f"{path}/confirm", headers=agent)).status_code == 403
    assert (await flow.decide(headers, draft)).status_code == 409

    done = await flow.http.post(f"{path}/confirm", headers=headers)
    assert done.status_code == 200, done.text
    assert (await call(flow, headers, "get_hire", hire_id=hire_id))["state"] == "cancelled"
    assert (await flow.http.post(f"{path}/confirm", headers=headers)).status_code == 409
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        kept = await session.get(PendingAction, draft)
        assert kept is not None
        assert kept.status == "executed"
        assert "body" not in kept.payload


async def test_an_invitation_link_reaches_only_the_person(flow: Flow) -> None:
    _, headers = await flow.business("usr_act_invite")
    held = await call(flow, headers, "invite_colleague", display_name="Neda Rahimi", role="viewer")
    done = await flow.http.post(f"/v1/approvals/{held['draft_id']}/confirm", headers=headers)
    assert "/invite/" in done.json()["link"]


async def test_a_refused_or_late_confirmation_changes_nothing(flow: Flow) -> None:
    biz, headers = await flow.business("usr_act_late")
    hire_id, code = await flow.published(headers)
    person, _, _ = await flow.screen(code, "Sara Karimi")
    held = await call(flow, headers, "record_decision", candidate_id=person, type="hire")
    path = f"/v1/approvals/{held['draft_id']}"
    refused = await flow.http.post(f"{path}/confirm", headers=headers)
    assert refused.status_code == 409, refused.text
    assert (await flow.http.get(path, headers=headers)).json()["status"] == "pending"
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        card = await session.get(PendingAction, held["draft_id"])
        assert card is not None
        card.created_at = datetime.now(UTC) - timedelta(days=8)
    late = await flow.http.post(f"{path}/confirm", headers=headers)
    assert late.status_code == 409
    assert (await flow.decide(headers, held["draft_id"], "reject")).status_code == 200
    assert hire_id


@pytest.fixture
def asked_core(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Every address the product calls outside its own process."""
    seen: list[str] = []
    send = httpx.AsyncClient.send

    async def watched(self: httpx.AsyncClient, request: httpx.Request, **kw: Any) -> httpx.Response:
        seen.append(request.url.path)
        return await send(self, request, **kw)

    monkeypatch.setattr(httpx.AsyncClient, "send", watched)
    return seen


async def test_a_call_resana_let_through_acts_at_once_and_is_not_asked_again(
    flow: Flow, asked_core: list[str]
) -> None:
    """Core's gateway asks before it calls Niroo, so Niroo has no second question to get wrong."""
    _, headers = await flow.business("usr_act_once")
    hire_id, _ = await flow.published(headers)
    [ad, *_] = (await call(flow, headers, "get_hire_part", part="publications", hire_id=hire_id))[
        "items"
    ]
    asked_core.clear()
    done = await call(flow, headers, "take_down_ad", publication_id=ad["id"])
    assert done["status"] == "done", done
    assert asked_core, "the calls are watched"
    assert not [p for p in asked_core if p.endswith(("/policies/check", "/approvals"))]


async def test_availability_card_confirms_only_the_exact_current_preview(flow: Flow) -> None:
    biz, headers = await flow.business("usr_act_hours")
    proposal = {
        "section": "availability",
        "values": {"text": "Saturday 4 to 7 pm", "confirm": True},
    }
    narrow = owner_headers("usr_act_hours", biz, scope="niroo.hires:write")
    denied = await call(flow, narrow, "change_settings", **proposal)
    assert denied["error"] == "insufficient-scope"
    url = "/v1/settings/availability"
    original = (await flow.http.get(url, headers=headers)).json()
    preview = await call(
        flow,
        headers,
        "change_settings",
        section="availability",
        values={"text": "Saturday 4 to 7 pm", "confirm": False},
    )
    assert preview["status"] == "preview"
    assert "draft_id" not in preview
    assert preview["result"]["version"] == original["version"]
    held = await call(flow, headers, "change_settings", **proposal)
    assert held["status"] == "requires_human"
    path = f"/v1/approvals/{held['draft_id']}"
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        card = await session.get(PendingAction, held["draft_id"])
        assert card is not None
        body = card.payload["body"]
        assert "text" not in body
        assert card.payload["values"]["values"] == body
        assert body["expected_version"] == original["version"]
        assert body["weekly_slots"] == [{"weekday": 0, "start": "16:00", "end": "19:00"}]
    assert (await flow.http.get(url, headers=headers)).json() == original
    newer = await flow.http.put(url, headers=headers, json={"gap_minutes": 5})
    assert newer.status_code == 200
    assert (await flow.http.post(f"{path}/confirm", headers=headers)).status_code == 412
    assert (await flow.http.get(url, headers=headers)).json() == newer.json()
    latest = await call(flow, headers, "change_settings", **proposal)
    approve = f"/v1/approvals/{latest['draft_id']}/confirm"
    assert (await flow.http.post(approve, headers=headers)).status_code == 200
    assert (await flow.http.post(approve, headers=headers)).status_code == 409
    result = (await flow.http.get(url, headers=headers)).json()
    assert result["weekly_slots"] == body["weekly_slots"]
    assert result["version"] == newer.json()["version"] + 1
    assert result["gap_minutes"] == 5
