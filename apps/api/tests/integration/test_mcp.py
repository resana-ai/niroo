import json
from typing import Any

import pytest

from niroo_api.mcp import CLASSES, SCOPES, WRITE_TOOLS
from niroo_api.mcp.catalog import CRITICAL

from ..conftest import STORY, Flow, owner_headers, service_headers

pytestmark = pytest.mark.integration
CRITICAL_NAMES = [action.name for action in CRITICAL]


async def call(flow: Flow, headers: dict[str, str], tool: str, **arguments: Any) -> dict[str, Any]:
    response = await flow.http.post(
        "/mcp/",
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": tool, "arguments": arguments},
        },
        headers={
            **headers,
            "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": "2025-11-25",
        },
    )
    assert response.status_code == 200, response.text
    result = response.json()["result"]
    if result.get("structuredContent"):
        content = result["structuredContent"]
        body = dict(content["result"] if set(content) == {"result"} else content)
        # Core and standard MCP clients classify the whole operation by isError.
        assert bool(result.get("isError")) == bool(body.get("error"))
        return body
    return dict(json.loads(result["content"][0]["text"]))


async def test_tools_are_listed(flow: Flow) -> None:
    for path in ("/mcp/", "/mcp"):
        response = await flow.http.post(
            path,
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
            headers={
                "Accept": "application/json, text/event-stream",
                "MCP-Protocol-Version": "2025-11-25",
            },
        )
        assert response.status_code == 200, response.text
    tools = {t["name"]: t for t in response.json()["result"]["tools"]}
    assert set(tools) == set(SCOPES) == set(CLASSES)
    assert "search_records" in tools
    assert {"ask_niroo", "get_shortlist", "list_hires", "set_shortlist_choice"} <= set(tools)
    assert [name for name, kind in CLASSES.items() if kind == "outward"] == [
        "answer_candidate_question",
        "publish_ad",
        "add_candidate",
        "take_down_ad",
    ]
    assert {name for name, kind in CLASSES.items() if kind == "critical"} == set(CRITICAL_NAMES)
    assert {name for name, kind in CLASSES.items() if kind != "read"} == WRITE_TOOLS
    for name, tool in tools.items():
        assert len(tool["description"]) > 40, name


async def test_ask_niroo_runs_intake_and_never_approves(flow: Flow) -> None:
    biz, headers = await flow.business("usr_mcp")
    started = await call(flow, headers, "ask_niroo", text=STORY)
    assert started["state"] == "intake"
    assert started["needs_input"] is True
    assert started["question"]["id"] == "hours"
    hire_id = started["hire_id"]
    answers = [
        "Saturday to Wednesday, 4 to 10 pm",
        "15 to 18 million toman, with insurance",
        "At least 2 years",
    ]
    reply: dict[str, Any] = started
    for text in answers:
        reply = await call(flow, headers, "ask_niroo", text=text, hire_id=hire_id)
    assert reply["needs_input"] is False
    assert reply["actions"][0]["status"] == "pending_approval"
    assert reply["reply"].endswith("Please take a look and approve them.")
    hire = (await flow.http.get(f"/v1/hires/{hire_id}", headers=headers)).json()
    assert hire["state"] == "awaiting_publish_approval"
    listed = await call(flow, headers, "list_hires")
    assert [h["hire_id"] for h in listed["items"]] == [hire_id]
    assert listed["items"][0]["next_step"] == "The ad is waiting for your approval"
    status = await call(flow, headers, "ask_niroo", text="How is it going?", hire_id=hire_id)
    assert status["reply"].startswith(
        "“Barista”: The ad is waiting for your approval. 0 candidates"
    )
    hired = await call(flow, headers, "ask_niroo", text="Hire Sara", hire_id=hire_id)
    assert hired["actions"][0]["status"] == "requires_human"
    assert hired["reply"] == "Recording a hire is up to you; please confirm it with the link below."
    persian = await call(flow, headers, "ask_niroo", text="سارا رو استخدام کن", hire_id=hire_id)
    assert persian["actions"][0]["status"] == "requires_human"
    assert biz


async def test_tools_require_a_token_and_scope(flow: Flow) -> None:
    biz, _ = await flow.business("usr_mcp_scope")
    anonymous = await call(flow, {"X-Resana-Org": biz}, "list_hires")
    assert anonymous["error"] == "unauthenticated"
    narrow = owner_headers("usr_mcp_scope", biz, scope="niroo.candidates:read")
    denied = await call(flow, narrow, "list_hires")
    assert denied["error"] == "insufficient-scope"


async def test_read_only_colleagues_can_list_but_not_act_through_mcp(flow: Flow) -> None:
    biz, headers = await flow.business("usr_mcp_viewer_owner")
    await flow.published(headers)
    invited = await flow.http.post(
        "/v1/business/members", json={"display_name": "Sima", "role": "viewer"}, headers=headers
    )
    token = invited.json()["invite_url"].rsplit("/", 1)[1]
    await flow.http.post(
        "/v1/business/members/accept",
        json={"token": token},
        headers=owner_headers("usr_mcp_viewer"),
    )
    viewer = owner_headers("usr_mcp_viewer", biz)
    listed = await call(flow, viewer, "list_hires")
    assert [h["role_title"] for h in listed["items"]] == ["Barista"]
    refused = await call(flow, viewer, "ask_niroo", text="I need a cashier in Shiraz")
    assert refused["error"] == "forbidden"
    assert refused["detail"] == "Read-only colleagues can look but not change anything."


async def test_agents_read_a_project_without_phones_and_draft_answers_for_the_owner(
    flow: Flow,
) -> None:
    biz, headers = await flow.business("usr_mcp_more")
    hire_id, code = await flow.published(headers)
    strong, _, _ = await flow.screen(code, "Sara Karimi")
    await flow.apply(code, "Reza Ahmadi", phone="09121112233")

    hire = await call(flow, headers, "get_hire", hire_id=hire_id)
    assert hire["role_title"] == "Barista"
    assert hire["candidates_count"] == 2
    assert hire["completed_count"] == 1
    assert hire["collecting"] is True
    assert hire["next_step"]
    assert hire["url"].endswith(f"/hires/{hire_id}")
    assert (await call(flow, headers, "get_hire", hire_id="hire_missing"))["error"] == "not-found"
    summary = await call(flow, headers, "get_hire_summary", hire_id=hire_id)
    assert summary["hire_id"] == hire_id
    assert summary["funnel"]
    ad = await call(flow, headers, "get_ad", hire_id=hire_id)
    assert ad["status"] in {"approved", "published", "live"}
    assert ad["title"]
    assert ad["body"]
    assert "resana" in ad["channels"]
    assert ad["waiting_for_approval"] is False

    people = await call(flow, headers, "list_candidates", hire_id=hire_id)
    assert {p["display_name"] for p in people["items"]} == {"Sara K.", "Reza A."}
    assert "0912" not in json.dumps(people)
    assert "phone" not in json.dumps(people)
    finished = await call(flow, headers, "list_candidates", hire_id=hire_id, completed=True)
    assert [p["candidate_id"] for p in finished["items"]] == [strong]
    assert finished["items"][0]["band"]

    asked = await flow.http.post(
        f"/internal/v1/candidates/{strong}/questions",
        json={"text": "Is there free staff food during the shift?"},
        headers=service_headers("niroo-agent", biz),
    )
    assert asked.status_code == 201, asked.text
    question_id = asked.json()["question_id"]
    questions = await call(flow, headers, "list_candidate_questions", hire_id=hire_id)
    assert [q["question_id"] for q in questions["items"]] == [question_id]
    assert questions["items"][0]["display_name"] == "Sara K."

    biased = await call(
        flow,
        headers,
        "answer_candidate_question",
        question_id=question_id,
        answer="Yes, but we prefer young women only for this shift.",
    )
    assert biased["error"] == "validation-error"
    assert biased["flags"]
    empty = await call(
        flow, headers, "answer_candidate_question", question_id=question_id, answer="   "
    )
    assert empty["error"] == "validation-error"
    drafted = await call(
        flow,
        headers,
        "answer_candidate_question",
        question_id=question_id,
        answer="Yes,   one free meal per shift.",
        add_to_fact_sheet=True,
    )
    assert drafted["status"] == "pending_approval"
    assert drafted["question"] == "Is there free staff food during the shift?"
    still = (
        await flow.http.get(f"/v1/hires/{hire_id}/candidate-questions", headers=headers)
    ).json()
    assert [q["status"] for q in still] == ["pending_owner"]
    cards = await call(flow, headers, "list_approvals")
    [card] = [c for c in cards["items"] if c["approval_id"] == drafted["approval_id"]]
    assert card["action"] == "answer_question"
    assert card["can_decide"] is True
    assert "one free meal per shift" in card["summary"]

    decided = await flow.decide(headers, drafted["approval_id"])
    assert decided.status_code == 200, decided.text
    answered = (
        await flow.http.get(f"/v1/hires/{hire_id}/candidate-questions", headers=headers)
    ).json()
    assert [(q["status"], q["answer"]) for q in answered] == [
        ("answered", "Yes, one free meal per shift.")
    ]
    sheet = (await flow.http.get(f"/v1/hires/{hire_id}/ad", headers=headers)).json()
    assert "one free meal per shift" in str(sheet["fact_sheet"])
    late = await call(
        flow, headers, "answer_candidate_question", question_id=question_id, answer="Again."
    )
    assert late["error"] == "invalid-state-transition"
    assert (await call(flow, headers, "list_candidate_questions", hire_id=hire_id))["items"] == []
    everything = await call(
        flow, headers, "list_candidate_questions", hire_id=hire_id, waiting_only=False
    )
    assert [q["status"] for q in everything["items"]] == ["answered"]

    assert (await call(flow, headers, "list_interviews"))["items"] == []
    assert (await call(flow, headers, "list_interviews", hire_id=hire_id))["items"] == []
    ledger = await call(flow, headers, "list_activity", hire_id=hire_id)
    assert ledger["items"]
    assert {"kind", "summary", "actor", "at"} <= set(ledger["items"][0])
    insight = await call(flow, headers, "get_insights", days=30)
    assert insight["days"] == 30
    assert insight["funnel"]["applied"] == 2
    assert "series" not in insight
    assert (await call(flow, headers, "get_insights", days=7))["error"] == "validation-error"
    assert isinstance((await call(flow, headers, "list_talent_pool"))["items"], list)
    shop = await call(flow, headers, "get_business")
    assert shop["name"] == "Café Naranj"
    assert shop["city"] == "Shiraz"
    plan = await call(flow, headers, "get_plan")
    assert plan["plan"]
    assert "prices" not in plan

    paused = await call(flow, headers, "pause_hire", hire_id=hire_id)
    assert paused["state"] == "paused"
    listed = await call(flow, headers, "list_hires", state="paused")
    assert [h["hire_id"] for h in listed["items"]] == [hire_id]
    resumed = await call(flow, headers, "resume_hire", hire_id=hire_id)
    assert resumed["state"] != "paused"
    assert resumed["next_step"]

    invited = await flow.http.post(
        "/v1/business/members", json={"display_name": "Sima", "role": "viewer"}, headers=headers
    )
    token = invited.json()["invite_url"].rsplit("/", 1)[1]
    await flow.http.post(
        "/v1/business/members/accept",
        json={"token": token},
        headers=owner_headers("usr_mcp_more_viewer"),
    )
    viewer = owner_headers("usr_mcp_more_viewer", biz)
    assert len((await call(flow, viewer, "list_candidates", hire_id=hire_id))["items"]) == 2
    assert (await call(flow, viewer, "get_hire", hire_id=hire_id))["role_title"] == "Barista"
    for tool, arguments in (
        ("pause_hire", {"hire_id": hire_id}),
        ("resume_hire", {"hire_id": hire_id}),
        ("answer_candidate_question", {"question_id": question_id, "answer": "No."}),
    ):
        assert (await call(flow, viewer, tool, **arguments))["error"] == "forbidden", tool
    assert (await call(flow, viewer, "get_plan"))["error"] == "forbidden"
    narrow = owner_headers("usr_mcp_more", biz, scope="niroo.hires:read")
    assert (await call(flow, narrow, "get_hire", hire_id=hire_id))["role_title"] == "Barista"
    for tool, arguments in (
        ("list_candidates", {"hire_id": hire_id}),
        ("list_interviews", {}),
        ("list_approvals", {}),
        ("list_talent_pool", {}),
        ("get_plan", {}),
        ("pause_hire", {"hire_id": hire_id}),
    ):
        assert (await call(flow, narrow, tool, **arguments))["error"] == "insufficient-scope", tool


async def test_a_person_read_on_a_board_page_joins_the_hire_once(flow: Flow) -> None:
    biz, headers = await flow.business("usr_mcp_import")
    hire_id, _ = await flow.published(headers)
    page = "https://divar.ir/my-divar/my-posts/AbC123/applicants/7"
    found = {
        "name": "Mahdi  Karimi",
        "phone": "0912 888 0101",
        "email": "mahdi@example.com",
        "profile_url": "https://divar.ir/u/mahdi",
        "note": "Asked about the evening shift",
    }
    made = await call(
        flow,
        headers,
        "import_candidate",
        hire_id=hire_id,
        candidate=found,
        source={"provider": "divar", "url": f"{page}/#top"},
    )
    candidate_id = made["candidate_id"]
    assert candidate_id.startswith("cand_")
    assert made["created"] is True
    assert made["display_name"] == "Mahdi K."
    assert made["url"].endswith(f"/hires/{hire_id}/candidates")
    assert "0912" not in json.dumps(made)
    assert "mahdi@example.com" not in json.dumps(made)

    again = await call(
        flow,
        headers,
        "import_candidate",
        hire_id=hire_id,
        candidate={"name": "Someone Else", "phone": "09120000000"},
        source={"provider": "divar", "url": page},
    )
    assert (again["candidate_id"], again["created"]) == (candidate_id, False)
    same_phone = await call(
        flow,
        headers,
        "import_candidate",
        hire_id=hire_id,
        candidate={"name": "Mahdi Karimi", "phone": "+989128880101"},
        source={"provider": "jobinja", "url": "https://jobinja.ir/applicants/55"},
    )
    assert (same_phone["candidate_id"], same_phone["created"]) == (candidate_id, False)
    no_phone = await call(
        flow,
        headers,
        "import_candidate",
        hire_id=hire_id,
        candidate={"name": "Leila Ahmadi"},
        source={"provider": "jobinja", "url": "https://jobinja.ir/applicants/56"},
    )
    assert no_phone["created"] is True
    assert no_phone["candidate_id"] != candidate_id

    people = await call(flow, headers, "list_candidates", hire_id=hire_id)
    by_id = {p["candidate_id"]: p for p in people["items"]}
    assert by_id[candidate_id]["source"] == "divar"
    assert by_id[no_phone["candidate_id"]]["source"] == "jobinja"
    assert "0912" not in json.dumps(people)
    detail = await flow.http.get(f"/v1/candidates/{candidate_id}", headers=headers)
    assert detail.status_code == 200, detail.text
    assert [n["body"] for n in detail.json()["notes"]] == [
        "From divar: Asked about the evening shift\nhttps://divar.ir/u/mahdi"
    ]
    assert detail.json()["status"] == "new"
    assert "mahdi@example.com" not in detail.text
    waiting = await call(flow, headers, "list_approvals")
    assert not [
        a for a in waiting["items"] if candidate_id in json.dumps(a) or "Mahdi" in json.dumps(a)
    ]

    bad_phone = await call(
        flow,
        headers,
        "import_candidate",
        hire_id=hire_id,
        candidate={"name": "Bad Number", "phone": "12"},
        source={"provider": "divar", "url": f"{page}/8"},
    )
    assert bad_phone["error"] == "validation-error"
    missing = await call(
        flow,
        headers,
        "import_candidate",
        hire_id="hire_missing",
        candidate={"name": "Nobody Here"},
        source={"provider": "divar", "url": f"{page}/9"},
    )
    assert missing["error"] == "not-found"
    for source in (
        {"provider": "divar", "url": "javascript:alert(1)"},
        {"provider": "Divar Site", "url": f"{page}/10"},
    ):
        refused = await flow.http.post(
            "/mcp/",
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": "import_candidate",
                    "arguments": {
                        "hire_id": hire_id,
                        "candidate": {"name": "Some One"},
                        "source": source,
                    },
                },
            },
            headers={
                **headers,
                "Accept": "application/json, text/event-stream",
                "MCP-Protocol-Version": "2025-11-25",
            },
        )
        assert refused.json()["result"]["isError"] is True

    invited = await flow.http.post(
        "/v1/business/members", json={"display_name": "Sima", "role": "viewer"}, headers=headers
    )
    token = invited.json()["invite_url"].rsplit("/", 1)[1]
    await flow.http.post(
        "/v1/business/members/accept",
        json={"token": token},
        headers=owner_headers("usr_mcp_import_viewer"),
    )
    viewer = owner_headers("usr_mcp_import_viewer", biz)
    looked = await call(
        flow,
        viewer,
        "import_candidate",
        hire_id=hire_id,
        candidate={"name": "Viewer Try"},
        source={"provider": "divar", "url": f"{page}/11"},
    )
    assert looked["error"] == "forbidden"
    other_biz, other = await flow.business("usr_mcp_import_other", name="Other Cafe")
    assert other_biz != biz
    crossed = await call(
        flow,
        other,
        "import_candidate",
        hire_id=hire_id,
        candidate={"name": "Cross Tenant"},
        source={"provider": "divar", "url": f"{page}/12"},
    )
    assert crossed["error"] == "not-found"

    paused = await call(flow, headers, "pause_hire", hire_id=hire_id)
    assert paused["state"] == "paused"
    late = await call(
        flow,
        headers,
        "import_candidate",
        hire_id=hire_id,
        candidate={"name": "Late Comer"},
        source={"provider": "divar", "url": f"{page}/13"},
    )
    assert late["error"] == "hire-not-active"
    assert late["state"] == "paused"


async def test_workspace_hiring_projects(flow: Flow) -> None:
    _, headers = await flow.business("usr_workspace")
    _, other = await flow.business("usr_hidden", name="Other", city="Tabriz")
    for owner in (headers, other):
        response = await flow.http.post(
            "/v1/hires", json={"text": "I need a barista"}, headers=owner
        )
        assert response.is_success, response.text
    found = await call(flow, headers, "search_records", q="barista", limit=1)
    assert found["total"] == 1
    (row,) = found["items"]
    assert row["url"].endswith(f"/hires/{row['id']}")
    assert set(row) == {"id", "title", "kind", "note", "url"}
