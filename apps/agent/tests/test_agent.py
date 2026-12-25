import dataclasses
import itertools
import json
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
import respx

from niroo_agent import delivery
from niroo_agent.handler import handle_turn
from niroo_agent.owner import CREDIT, HELP, UNAVAILABLE, shortlist_card
from niroo_agent.runtime import Runtime
from niroo_agent.screener import dialog, scoring
from niroo_agent.turns import TurnIn
from niroo_common.integrations.llm import Prompt
from niroo_domain import factsheet, messages
from niroo_domain.abuse import ANTI_FRAUD_LINE
from niroo_testkit import service_headers

from .conftest import API

pytestmark = pytest.mark.anyio

NIGHT = datetime(2026, 10, 8, 19, 30, tzinfo=UTC)
DAY = datetime(2026, 10, 8, 8, 30, tzinfo=UTC)
PERSIAN = re.compile(r"[\u0600-\u06ff\u00ab\u00bb]")
TURNS = itertools.count(1)
HIRE: dict[str, Any] = {
    "id": "hire_1",
    "role_title": "Barista",
    "state": "collecting",
    "counts": {
        "candidates": 12,
        "completed": 8,
        "shortlisted": 0,
        "interviews": 0,
        "pending_approvals": 3,
    },
    "next_step": {"kind": "wait", "text": "Niroo is talking to candidates."},
}
QUESTIONS: list[dict[str, Any]] = [
    {
        "key": "skill",
        "order": 1,
        "text": "Have you worked with an espresso machine?",
        "type": "yes_no",
        "criterion": "skill:espresso",
        "weight": 2,
        "expect": {"yes": True},
    },
    {
        "key": "start",
        "order": 2,
        "text": "When could you start?",
        "type": "choice",
        "criterion": "start",
        "options": ["This week", "Within two weeks", "More than two weeks"],
    },
]
SHEET: dict[str, Any] = {
    "business_name": "Cafe Lale",
    "role_title": "Barista",
    "duties": ["Making coffee"],
    "days_hours": "Saturday to Wednesday, 16:00–22:00",
    "city": "Shiraz",
    "area": "Zand Street",
    "salary_text": "15–18M toman",
}


@dataclass
class FakeModel:
    reply: dict[str, Any] | None
    seen: list[str] = field(default_factory=list)

    @property
    def available(self) -> bool:
        return True

    async def json(self, prompt: Prompt, content: str) -> dict[str, Any] | None:
        self.seen.append(content)
        return self.reply


def outbound(**overrides: Any) -> dict[str, Any]:
    return {
        "id": "out_1",
        "business_id": "biz_1",
        "hire_id": "hire_1",
        "recipient": "candidate",
        "kind": "reviewing",
        "text": "Your application is still being reviewed.",
        "buttons": [],
        "urgent": False,
        "status": "queued",
        "target": {"channel": "telegram", "chat_ref": "telegram:42", "conversation": "cand:c1"},
        **overrides,
    }


def texts(result: dict[str, Any]) -> str:
    return "\n".join(m["text"] for m in result["messages"])


def buttons(result: dict[str, Any]) -> list[dict[str, str]]:
    return [b for m in result["messages"] for row in m["buttons"] for b in row]


def assert_english(result: dict[str, Any]) -> None:
    shown = [texts(result), *(b["text"] for b in buttons(result))]
    assert not [s for s in shown if PERSIAN.search(s)], shown


def sent(route: respx.Route) -> Any:
    return json.loads(route.calls[-1].request.content)


async def owner(
    runtime: Runtime,
    text: str = "",
    *,
    action: str | None = None,
    context: dict[str, Any] | None = None,
    from_voice: bool = False,
) -> dict[str, Any]:
    return await handle_turn(
        runtime,
        TurnIn(
            turn_id=f"own:{next(TURNS)}",
            party="owner",
            channel="bale",
            conversation="own:biz_1:usr_1",
            business_id="biz_1",
            user_id="usr_1",
            text=text,
            action=action,
            context=context or {},
            from_voice=from_voice,
        ),
    )


async def candidate(
    runtime: Runtime, text: str = "", *, action: str | None = None
) -> dict[str, Any]:
    return await handle_turn(
        runtime,
        TurnIn(
            turn_id=f"cand:{next(TURNS)}",
            party="candidate",
            channel="telegram",
            conversation="cand:c1",
            business_id="biz_1",
            candidate_id="c1",
            text=text,
            action=action,
        ),
    )


def with_hires(router: respx.MockRouter, *hires: dict[str, Any]) -> None:
    router.get(f"{API}/businesses/biz_1/overview").mock(
        return_value=httpx.Response(200, json={"hires": list(hires), "business": {}})
    )
    for hire in hires:
        router.get(f"{API}/hires/{hire['id']}").mock(return_value=httpx.Response(200, json=hire))


def problem(status: int, code: str) -> httpx.Response:
    return httpx.Response(
        status,
        json={"code": code, "status": status},
        headers={"content-type": "application/problem+json"},
    )


def candidate_context(
    step: str = "questions",
    *,
    index: int = 0,
    status: str = "screening",
    followed_up: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "business": {"name": "Cafe Lale", "owner_name": "Mr Rezaei"},
        "privacy_url": "http://niroo.test/privacy",
        "hire": {"role_title": "Barista"},
        "candidate": {"status": status},
        "session": {
            "step": step,
            "current_index": index,
            "followed_up": followed_up or [],
            "answers": [],
        },
        "questions": QUESTIONS,
        "fact_sheet": SHEET,
    }


def candidate_api(router: respx.MockRouter, step: str = "questions", **context: Any) -> respx.Route:
    router.get(f"{API}/candidates/c1/context").mock(
        return_value=httpx.Response(200, json=candidate_context(step, **context))
    )
    return router.post(f"{API}/candidates/c1/transcript").mock(
        return_value=httpx.Response(200, json={})
    )


async def test_quiet_hours_rules(runtime: Runtime) -> None:
    assert delivery.quiet_until(runtime, outbound(), DAY) is None
    deferred = delivery.quiet_until(runtime, outbound(), NIGHT)
    assert deferred is not None
    assert deferred.astimezone(UTC).hour == 4
    assert delivery.quiet_until(runtime, outbound(urgent=True), NIGHT) is None
    assert delivery.quiet_until(runtime, outbound(kind="ack"), NIGHT) is None
    owner_message = outbound(
        recipient="owner",
        kind="daily_digest",
        target={"recipients": [{"role": "owner", "quiet_start": "22:00", "quiet_end": "08:00"}]},
    )
    assert delivery.quiet_until(runtime, owner_message, NIGHT) is not None
    assert delivery.quiet_until(runtime, {**owner_message, "kind": "approval"}, NIGHT) is None
    assert (
        delivery.quiet_until(runtime, {**owner_message, "target": {"recipients": []}}, NIGHT)
        is None
    )


async def test_delivery_defers_at_night_and_sends_by_day(
    runtime: Runtime, router: respx.MockRouter
) -> None:
    router.get(f"{API}/outbound/out_1").mock(return_value=httpx.Response(200, json=outbound()))
    results = router.post(f"{API}/outbound/out_1/result").mock(
        return_value=httpx.Response(200, json={"status": "ok"})
    )
    chat = router.post("http://chat.test/internal/v1/deliveries").mock(
        return_value=httpx.Response(200, json={"status": "sent", "channel": "telegram"})
    )
    assert await delivery.deliver(runtime, "out_1", now=NIGHT) == "deferred"
    assert results.calls[-1].request.content.startswith(b'{"status":"deferred"')
    assert not chat.called
    assert await delivery.deliver(runtime, "out_1", now=DAY) == "sent"
    assert chat.calls[-1].request.headers["Idempotency-Key"] == "delivery:out_1"
    assert sent(chat)["text"] == "Your application is still being reviewed."


async def test_delivery_skips_messages_already_sent(
    runtime: Runtime, router: respx.MockRouter
) -> None:
    router.get(f"{API}/outbound/out_1").mock(
        return_value=httpx.Response(200, json=outbound(status="sent"))
    )
    chat = router.post("http://chat.test/internal/v1/deliveries")
    assert await delivery.deliver(runtime, "out_1", now=DAY) == "sent"
    assert not chat.called


async def test_delivery_keeps_message_queued_when_chat_is_down(
    runtime: Runtime, router: respx.MockRouter
) -> None:
    router.get(f"{API}/outbound/out_1").mock(return_value=httpx.Response(200, json=outbound()))
    router.post("http://chat.test/internal/v1/deliveries").mock(
        side_effect=httpx.ConnectError("down")
    )
    results = router.post(f"{API}/outbound/out_1/result")
    assert await delivery.deliver(runtime, "out_1", now=DAY) == "queued"
    assert not results.called


async def test_turns_are_idempotent_and_only_for_chat(
    client: httpx.AsyncClient, router: respx.MockRouter
) -> None:
    overview = router.get(f"{API}/businesses/biz_1/overview").mock(
        return_value=httpx.Response(200, json={"hires": [], "business": {}})
    )
    body = {
        "turn_id": "bale:1",
        "party": "owner",
        "channel": "bale",
        "conversation": "own:biz_1:usr_1",
        "business_id": "biz_1",
        "user_id": "usr_1",
        "text": "status",
    }
    first = await client.post(
        "/internal/v1/turns", json=body, headers=service_headers("niroo-chat")
    )
    again = await client.post(
        "/internal/v1/turns", json=body, headers=service_headers("niroo-chat")
    )
    assert first.status_code == 200, first.text
    assert first.json() == again.json()
    assert overview.call_count == 1
    assert first.json()["messages"][0]["text"] == (
        "You don't have an active hire yet. Tell me who you need."
    )
    stranger = await client.post(
        "/internal/v1/turns",
        json={**body, "turn_id": "bale:2"},
        headers=service_headers("niroo-sourcing"),
    )
    assert stranger.status_code == 403


async def test_owner_without_business_is_sent_to_the_web(runtime: Runtime) -> None:
    result = await handle_turn(
        runtime,
        TurnIn(turn_id="t1", party="owner", conversation="own::usr_1", text="hello"),
    )
    assert result["messages"][0]["text"] == "First, connect your account and set up your business:"
    assert result["messages"][0]["buttons"][0][0] == {
        "text": "Get started on the web",
        "url": "http://niroo.test/start",
    }


@pytest.mark.parametrize("text", ["I need a cashier for the mornings", "یه صندوقدار می‌خوام"])
async def test_new_hire_without_credit_points_to_billing(
    runtime: Runtime, router: respx.MockRouter, text: str
) -> None:
    with_hires(router)
    hires = router.post(f"{API}/hires").mock(
        return_value=problem(402, "NIROO_PROJECT_CREDIT_REQUIRED")
    )
    result = await owner(runtime, text)
    assert sent(hires) == {"text": text, "channel_origin": "bale"}
    assert result["messages"][0]["text"] == CREDIT
    assert buttons(result) == [
        {"text": "Buy a hire credit", "url": "http://niroo.test/settings/billing"}
    ]
    assert_english(result)


async def test_owner_help_is_english(runtime: Runtime, router: respx.MockRouter) -> None:
    with_hires(router, HIRE)
    result = await owner(runtime, "help")
    assert texts(result) == HELP
    assert "/shortlist" in HELP
    assert_english(result)


@pytest.mark.parametrize("text", ["Any news on the barista hire?", "وضعیت باریستا چی شد؟"])
async def test_status_reports_counts_in_english(
    runtime: Runtime, router: respx.MockRouter, text: str
) -> None:
    with_hires(router, HIRE)
    result = await owner(runtime, text)
    assert texts(result) == (
        "“Barista” — Collecting candidates\n"
        "Niroo is talking to candidates.\n"
        "Candidates: 12 · Screened: 8 · Shortlisted: 0 · Interviews: 0\n"
        "3 things are waiting for your approval."
    )
    assert buttons(result) == [
        {"text": "Approvals", "data": "say:/approvals"},
        {"text": "Details on the web", "url": "http://niroo.test/hires/hire_1"},
    ]
    assert result["context"]["hire_id"] == "hire_1"
    assert_english(result)


async def test_status_offers_the_shortlist_when_it_is_ready(
    runtime: Runtime, router: respx.MockRouter
) -> None:
    ready = {
        **HIRE,
        "state": "shortlist_ready",
        "counts": {**HIRE["counts"], "shortlisted": 4, "pending_approvals": 1},
    }
    with_hires(router, ready)
    result = await owner(runtime, "status")
    assert "One thing is waiting for your approval." in texts(result)
    assert "Shortlist ready" in texts(result)
    assert {"text": "Shortlist", "data": "say:/shortlist"} in buttons(result)


async def test_projects_list_every_hire(runtime: Runtime, router: respx.MockRouter) -> None:
    with_hires(router, HIRE, {**HIRE, "id": "hire_2", "role_title": None, "state": "intake"})
    result = await owner(runtime, "my hires")
    assert texts(result) == "Your hires (tap one to open it):"
    assert buttons(result) == [
        {"text": "Barista · Collecting candidates", "data": "hire:hire_1"},
        {"text": "New hire · Intake", "data": "hire:hire_2"},
    ]


async def test_shortlist_card_is_english() -> None:
    view = {
        "items": [
            {
                "shortlist_item_id": "sl_1",
                "rank": 1,
                "display_name": "Sara K.",
                "owner_choice": "interview",
                "reasons": [{"text": "3 years as a barista"}, {"text": "Free on evenings"}],
                "concerns": ["Lives a bit far away"],
            },
            {
                "shortlist_item_id": "sl_2",
                "rank": 2,
                "display_name": "Reza A.",
                "reasons": [{"text": "Can start this week"}],
            },
        ],
        "screened_count": 9,
        "rest_summary": "7 others didn't match as well.",
    }
    text, rows = shortlist_card(HIRE, view, "http://niroo.test")
    assert text == (
        "Shortlist for “Barista”: the top 2 of 9 screened candidates.\n"
        "1. Sara K. ✅ — 3 years as a barista; Free on evenings\n"
        "   Concern: Lives a bit far away\n"
        "2. Reza A. — Can start this week\n"
        "7 others didn't match as well."
    )
    assert rows[0] == [
        {"text": "1. Sara K. · Interview", "data": "sl:sl_1:interview"},
        {"text": "Later", "data": "sl:sl_1:later"},
        {"text": "No", "data": "sl:sl_1:no"},
    ]
    assert rows[-1] == [
        {"text": "Open the full shortlist", "url": "http://niroo.test/hires/hire_1/shortlist"}
    ]


async def test_shortlist_not_ready_yet(runtime: Runtime, router: respx.MockRouter) -> None:
    with_hires(router, {**HIRE, "counts": {**HIRE["counts"], "completed": 1}})
    router.get(f"{API}/hires/hire_1/shortlist").mock(
        return_value=httpx.Response(200, json={"items": [], "screened_count": 1})
    )
    build = router.post(f"{API}/hires/hire_1/shortlist/build").mock(
        return_value=httpx.Response(200, json={"items": [], "screened_count": 1})
    )
    result = await owner(runtime, "Send me the shortlist")
    assert build.called
    assert texts(result) == (
        "The shortlist isn't ready yet; 1 candidate screened so far. "
        "I'll let you know once there are enough, or 72 hours after the ad goes live."
    )


async def test_intake_questions_and_suggested_range(
    runtime: Runtime, router: respx.MockRouter
) -> None:
    with_hires(router, {**HIRE, "state": "intake"})
    intake = router.post(f"{API}/hires/hire_1/intake").mock(
        side_effect=[
            httpx.Response(
                200,
                json={
                    "reply": "",
                    "next_question": {
                        "id": "salary",
                        "text": "What's the monthly pay, and is there insurance?",
                    },
                    "salary_suggestion": {"sufficient": True},
                    "questions_left": 3,
                },
            ),
            httpx.Response(
                200,
                json={
                    "hire_id": "hire_1",
                    "reply": "The ad draft is ready.",
                    "summary": [
                        {"label": "Role", "value": "Barista"},
                        {"label": "Pay", "value": "15–18M toman"},
                    ],
                    "pending_action_id": "pa_1",
                },
            ),
        ]
    )
    asked = await owner(runtime, "Saturday to Wednesday, 4 to 10 pm")
    assert (
        texts(asked) == "What's the monthly pay, and is there insurance?\n(Up to 3 more questions)"
    )
    assert buttons(asked) == [{"text": "That range works", "data": "say:That range works"}]
    done = await owner(runtime, action="say:That range works", context=asked["context"])
    assert sent(intake) == {"answer": "That range works"}
    assert [m["text"] for m in done["messages"]] == [
        "The ad draft is ready.",
        "Here's the summary:\n• Role: Barista\n• Pay: 15–18M toman",
        "I've sent you a card to approve publishing the ad.",
    ]
    assert buttons(done) == [{"text": "Review the ad", "url": "http://niroo.test/hires/hire_1/ad"}]


async def test_voice_messages_are_read_back_first(
    runtime: Runtime, router: respx.MockRouter
) -> None:
    with_hires(router)
    hires = router.post(f"{API}/hires").mock(
        return_value=httpx.Response(
            201,
            json={
                "hire_id": "hire_9",
                "reply": "Got it: a barista.",
                "next_question": {
                    "id": "hours",
                    "text": "Which days, and from what time to what time?",
                },
                "questions_left": 4,
            },
        )
    )
    heard = await owner(runtime, "I need a barista for the evening shift", from_voice=True)
    assert texts(heard) == (
        "Here's what I heard: “I need a barista for the evening shift”\nIs that right?"
    )
    assert buttons(heard) == [
        {"text": "That's right", "data": "voice:ok"},
        {"text": "Fix it", "data": "voice:fix"},
    ]
    assert not hires.called
    fixed = await owner(runtime, action="voice:fix", context=heard["context"])
    assert texts(fixed) == "No problem. Please write or say it again."
    confirmed = await owner(runtime, action="voice:ok", context=heard["context"])
    assert sent(hires)["text"] == "I need a barista for the evening shift"
    assert confirmed["context"]["hire_id"] == "hire_9"
    assert [m["text"] for m in confirmed["messages"]] == [
        "Got it: a barista.",
        "Which days, and from what time to what time?\n(Up to 4 more questions)",
    ]


@pytest.mark.parametrize(
    "text", ["I'm free Saturday and Sunday, 4 to 7 pm", "شنبه و یکشنبه ۴ تا ۷"]
)
async def test_interview_hours_are_confirmed_then_saved(
    runtime: Runtime, router: respx.MockRouter, text: str
) -> None:
    with_hires(router, {**HIRE, "state": "shortlist_ready"})
    proposal = {
        "weekly_slots": [{"weekday": day, "start": "16:00", "end": "19:00"} for day in (0, 1)],
        "exceptions": [],
    }
    availability = router.put(f"{API}/settings/availability").mock(
        return_value=httpx.Response(
            200, json={**proposal, "version": 2, "summary": "Saturday and Sunday, 16:00–19:00"}
        )
    )
    readback = await owner(runtime, text)
    assert sent(availability) == {"text": text, "confirm": False}
    assert texts(readback) == (
        "Here's what I understood: Saturday and Sunday, 16:00–19:00\nIs that right?"
    )
    assert [b["data"] for b in buttons(readback)] == ["hours:ok", "hours:fix"]
    saved = await owner(runtime, action="hours:ok", context=readback["context"])
    assert sent(availability) == {**proposal, "expected_version": 2, "confirm": True}
    assert [m["text"] for m in saved["messages"]] == [
        "Saved: Saturday and Sunday, 16:00–19:00",
        "Shall I suggest interview times to the people you marked “Interview”?",
    ]
    assert buttons(saved) == [{"text": "Yes, suggest times", "data": "propose:hire_1"}]
    router.post(f"{API}/hires/hire_1/propose-slots").mock(
        return_value=httpx.Response(200, json={"proposed": 3})
    )
    proposed = await owner(runtime, action="propose:hire_1", context=saved["context"])
    assert texts(proposed) == (
        "I've lined up 3 times for each person. Approve the invitation card and I'll send them out."
    )


async def test_old_or_stale_hours_need_a_new_proposal(
    runtime: Runtime, router: respx.MockRouter
) -> None:
    with_hires(router, HIRE)
    route = router.put(f"{API}/settings/availability").mock(
        return_value=httpx.Response(412, json={"code": "version-conflict"})
    )
    legacy = await owner(
        runtime,
        action="hours:ok",
        context={"await": "hours_confirm", "pending_hours": "Saturday 4 to 7"},
    )
    assert not route.called
    assert legacy["context"]["await"] == "hours"
    pending = {
        "weekly_slots": [{"weekday": 0, "start": "16:00", "end": "19:00"}],
        "exceptions": [],
        "expected_version": 2,
    }
    stale = await owner(
        runtime, action="hours:ok", context={"await": "hours_confirm", "pending_hours": pending}
    )
    assert sent(route) == {**pending, "confirm": True}
    assert stale["context"]["await"] == "hours"
    assert "pending_hours" not in stale["context"]
    assert "changed" in texts(stale)
    assert not buttons(stale)


async def test_hours_can_be_corrected(runtime: Runtime, router: respx.MockRouter) -> None:
    with_hires(router, HIRE)
    result = await owner(
        runtime,
        action="hours:fix",
        context={"await": "hours_confirm", "pending_hours": "Saturday 4 to 7"},
    )
    assert texts(result) == (
        "Please write it again, e.g. “Saturday and Sunday, 4 to 7 pm, but not this Thursday”."
    )
    assert result["context"]["await"] == "hours"


@pytest.mark.parametrize("text", ["cancel the hire", "لغو کن"])
async def test_cancel_needs_a_confirmation(
    runtime: Runtime, router: respx.MockRouter, text: str
) -> None:
    with_hires(router, HIRE)
    cancel = router.post(f"{API}/hires/hire_1/cancel").mock(
        return_value=httpx.Response(200, json={"state": "cancelled"})
    )
    asked = await owner(runtime, text)
    assert texts(asked) == "Cancel the “Barista” hire? This can't be undone."
    assert buttons(asked) == [
        {"text": "Yes, cancel it", "data": "cancel:hire_1"},
        {"text": "No", "data": "noop"},
    ]
    assert not cancel.called
    done = await owner(runtime, action="cancel:hire_1", context=asked["context"])
    assert cancel.called
    assert texts(done) == "The hire has been cancelled."
    kept = await owner(runtime, action="noop")
    assert texts(kept) == "Okay, I've left it as it is."


@pytest.mark.parametrize(
    ("intent", "data", "path", "done"),
    [
        (
            "pause",
            "say:pause",
            "pause",
            "The hire is paused. Write “resume” whenever you're ready.",
        ),
        (
            "stop_collecting",
            "say:no more candidates",
            "stop-collecting",
            "No new candidates from now on; chats that have already started will carry on.",
        ),
    ],
)
async def test_model_understood_actions_are_confirmed(
    runtime: Runtime, router: respx.MockRouter, intent: str, data: str, path: str, done: str
) -> None:
    with_hires(router, HIRE)
    model = FakeModel({"intent": intent, "name": None, "hours_text": None, "language": "en"})
    smart = dataclasses.replace(runtime, ai=model)
    action = router.post(f"{API}/hires/hire_1/{path}").mock(
        return_value=httpx.Response(200, json={})
    )
    asked = await owner(smart, "let's take a break from this for a while")
    assert json.loads(model.seen[-1])["active_role"] == "Barista"
    assert asked["context"]["lang"] == "en"
    assert buttons(asked)[0]["data"] == data
    assert buttons(asked)[1] == {"text": "No", "data": "noop"}
    assert_english(asked)
    assert not action.called
    result = await owner(smart, action=data, context=asked["context"])
    assert action.called
    assert texts(result) == done


async def test_unclear_messages_get_help(runtime: Runtime, router: respx.MockRouter) -> None:
    with_hires(router, HIRE)
    result = await owner(runtime, "the weather is nice today")
    assert texts(result) == "Sorry, I didn't quite get that. " + HELP


@pytest.mark.parametrize("text", ["yes", "بله"])
async def test_yes_points_to_the_approval_cards(
    runtime: Runtime, router: respx.MockRouter, text: str
) -> None:
    with_hires(router, HIRE)
    router.get(f"{API}/approvals").mock(
        return_value=httpx.Response(200, json=[{"id": "pa_1", "summary": "Publish the ad"}])
    )
    result = await owner(runtime, text)
    assert [m["text"] for m in result["messages"]] == [
        "To go ahead, tap “Approve” on the card.",
        "🟠 Publish the ad",
    ]
    assert buttons(result) == [
        {"text": "Approve", "data": "apr:pa_1:approve"},
        {"text": "Reject", "data": "apr:pa_1:reject"},
        {"text": "Edit on the web", "url": "http://niroo.test/approvals#pa_1"},
    ]


async def test_no_approvals_waiting(runtime: Runtime, router: respx.MockRouter) -> None:
    with_hires(router, HIRE)
    router.get(f"{API}/approvals").mock(return_value=httpx.Response(200, json=[]))
    result = await owner(runtime, "/approvals")
    assert texts(result) == "Nothing is waiting for your approval."


async def test_no_offers_to_edit_the_ad(runtime: Runtime, router: respx.MockRouter) -> None:
    with_hires(router, HIRE)
    result = await owner(runtime, "no", context={"hire_id": "hire_1"})
    assert texts(result).startswith("What should I change?")
    assert buttons(result) == [{"text": "Edit the ad", "url": "http://niroo.test/hires/hire_1/ad"}]
    assert_english(result)


@pytest.mark.parametrize(
    ("text", "name"), [("I hired Sara", "Sara"), ("سارا رو استخدام کردم", "سارا")]
)
async def test_recording_a_hire_needs_the_owner(
    runtime: Runtime, router: respx.MockRouter, text: str, name: str
) -> None:
    with_hires(router, HIRE)
    find = router.get(f"{API}/hires/hire_1/find-candidate").mock(
        return_value=httpx.Response(200, json=[{"id": "c1", "display_name": "Sara K."}])
    )
    result = await owner(runtime, text)
    assert find.calls[-1].request.url.params["name"] == name
    assert texts(result) == "A hire is only recorded once you confirm it yourself:"
    assert buttons(result) == [{"text": "Record hire: Sara K.", "data": "dec:c1:hire"}]


async def test_recording_a_hire_for_an_unknown_name(
    runtime: Runtime, router: respx.MockRouter
) -> None:
    with_hires(router, HIRE)
    router.get(f"{API}/hires/hire_1/find-candidate").mock(return_value=httpx.Response(200, json=[]))
    result = await owner(runtime, "I hired Sara")
    assert texts(result) == "I couldn't find a candidate called “Sara” in this hire."


async def test_slash_commands_ask_for_details(runtime: Runtime, router: respx.MockRouter) -> None:
    with_hires(router, HIRE)
    new = await owner(runtime, "/new")
    assert texts(new) == (
        "Who do you need? Tell me in one sentence, e.g. “a cashier for the mornings”."
    )
    assert new["context"]["await"] == "new_hire"
    hours = await owner(runtime, "/hours")
    assert texts(hours) == (
        "Which days and hours are you free for interviews? E.g. “Saturday and Sunday, 4 to 7 pm”."
    )
    settings = await owner(runtime, "/settings")
    assert buttons(settings) == [{"text": "Settings", "url": "http://niroo.test/settings/autonomy"}]
    empty = await owner(runtime, "")
    assert texts(empty) == HELP
    for result in (new, hours, settings, empty):
        assert_english(result)


async def test_owner_errors_are_explained(runtime: Runtime, router: respx.MockRouter) -> None:
    with_hires(router, HIRE)
    router.post(f"{API}/hires/hire_1/propose-slots").mock(
        return_value=problem(409, "NIROO_AVAILABILITY_REQUIRED")
    )
    router.post(f"{API}/hires/hire_1/pause").mock(return_value=problem(404, "NIROO_NOT_FOUND"))
    router.post(f"{API}/hires/hire_1/resume").mock(return_value=problem(409, "NIROO_CONFLICT"))
    hours = await owner(runtime, action="propose:hire_1")
    assert texts(hours) == (
        "First, tell me when you're free for interviews, e.g. “Saturday and Sunday, 4 to 7 pm”."
    )
    assert hours["context"]["await"] == "hours"
    missing = await owner(runtime, "pause")
    assert texts(missing) == "I couldn't find that hire. Write “my hires” to see the list."
    assert "hire_id" not in missing["context"]
    blocked = await owner(runtime, "resume")
    assert texts(blocked) == "I can't do that right now."


async def test_owner_sees_when_niroo_is_down(runtime: Runtime, router: respx.MockRouter) -> None:
    router.get(f"{API}/businesses/biz_1/overview").mock(side_effect=httpx.ConnectError("down"))
    result = await owner(runtime, "status")
    assert texts(result) == UNAVAILABLE


async def test_candidate_gets_disclosure_and_consent(
    runtime: Runtime, router: respx.MockRouter
) -> None:
    transcript = candidate_api(router, "consent")
    result = await candidate(runtime, action="start")
    assert result["messages"][0]["text"] == messages.disclosure(
        business="Cafe Lale", owner="Mr Rezaei", privacy_url="http://niroo.test/privacy"
    )
    assert result["messages"][1]["text"] == f"About the “Barista” job:\n{messages.CONSENT}"
    assert buttons(result) == [
        {"text": "I agree", "data": "consent:yes"},
        {"text": "Just the job details", "data": "consent:no"},
    ]
    assert transcript.call_count == 2
    assert_english(result)


async def test_candidate_consent_leads_to_the_name(
    runtime: Runtime, router: respx.MockRouter
) -> None:
    candidate_api(router, "consent")
    consent = router.post(f"{API}/candidates/c1/consent").mock(
        return_value=httpx.Response(200, json={"step": "name"})
    )
    result = await candidate(runtime, action="consent:yes")
    assert sent(consent) == {"granted": True}
    assert texts(result) == dialog.ASK_NAME == "What's your full name?"


async def test_candidate_can_just_read_the_job(runtime: Runtime, router: respx.MockRouter) -> None:
    candidate_api(router, "consent")
    router.post(f"{API}/candidates/c1/consent").mock(
        return_value=httpx.Response(200, json={"step": "facts_only"})
    )
    result = await candidate(runtime, action="consent:no")
    assert result["messages"][0]["text"] == dialog.FACTS_ONLY
    assert "Saturday to Wednesday, 16:00–22:00" in result["messages"][1]["text"]
    assert_english(result)


@pytest.mark.parametrize(
    ("text", "name", "phone", "first"),
    [
        ("My name is Sara Karimi", "Sara Karimi", None, "Sara"),
        ("Hi, I'm Mary-Jane O'Neil.", "Mary-Jane O'Neil", None, "Mary-Jane"),
        ("سارا کریمی ۰۹۱۲۱۲۳۴۵۶۷", "سارا کریمی", "+989121234567", "سارا"),
    ],
)
async def test_candidate_name_then_first_question(
    runtime: Runtime,
    router: respx.MockRouter,
    text: str,
    name: str,
    phone: str | None,
    first: str,
) -> None:
    candidate_api(router, "name")
    saved = router.post(f"{API}/candidates/c1/name").mock(
        return_value=httpx.Response(200, json={"step": "questions"})
    )
    result = await candidate(runtime, text)
    assert sent(saved) == {"name": name, "phone": phone}
    assert [m["text"] for m in result["messages"]] == [
        f"Thanks, {first}! I have a few short questions; it takes less than 5 minutes.",
        "(1 of 2) Have you worked with an espresso machine?",
    ]
    assert buttons(result) == [
        {"text": "Yes", "data": "ans:Yes"},
        {"text": "No", "data": "ans:No"},
    ]


async def test_candidate_name_must_look_like_a_name(
    runtime: Runtime, router: respx.MockRouter
) -> None:
    candidate_api(router, "name")
    saved = router.post(f"{API}/candidates/c1/name")
    result = await candidate(runtime, "I would like this job very much thank you")
    assert not saved.called
    assert texts(result) == dialog.ASK_NAME


@pytest.mark.parametrize(("text", "action"), [("", "ans:Yes"), ("بله", None)])
async def test_candidate_answers_in_either_language(
    runtime: Runtime, router: respx.MockRouter, text: str, action: str | None
) -> None:
    candidate_api(router)
    answers = router.post(f"{API}/candidates/c1/answers").mock(
        return_value=httpx.Response(200, json={"current_index": 1})
    )
    result = await candidate(runtime, text, action=action)
    body = sent(answers)
    assert (body["question_id"], body["structured"], body["display"]) == ("skill", True, "Yes")
    assert texts(result) == "(2 of 2) When could you start?"
    assert buttons(result) == [
        {"text": "This week", "data": "ans:This week"},
        {"text": "Within two weeks", "data": "ans:Within two weeks"},
        {"text": "More than two weeks", "data": "ans:More than two weeks"},
    ]


async def test_candidate_unclear_answer_gets_one_follow_up(
    runtime: Runtime, router: respx.MockRouter
) -> None:
    candidate_api(router)
    answers = router.post(f"{API}/candidates/c1/answers").mock(
        return_value=httpx.Response(200, json={"current_index": 0})
    )
    result = await candidate(runtime, "hmm")
    assert sent(answers)["advance"] is False
    assert texts(result) == "Please answer “yes” or “no”."
    assert [b["data"] for b in buttons(result)] == ["ans:Yes", "ans:No"]


async def test_candidate_last_answer_completes_the_chat(
    runtime: Runtime, router: respx.MockRouter
) -> None:
    candidate_api(router, index=1)
    router.post(f"{API}/candidates/c1/answers").mock(
        return_value=httpx.Response(200, json={"current_index": 2})
    )
    complete = router.post(f"{API}/candidates/c1/complete").mock(
        return_value=httpx.Response(200, json={})
    )
    result = await candidate(runtime, action="ans:This week")
    assert complete.called
    assert result["messages"] == []


async def test_candidate_returning_mid_chat(runtime: Runtime, router: respx.MockRouter) -> None:
    candidate_api(router, index=1)
    result = await candidate(runtime, action="start")
    assert [m["text"] for m in result["messages"]] == [
        "Welcome back! Let's pick up where we left off.",
        "(2 of 2) When could you start?",
    ]


@pytest.mark.parametrize(
    ("text", "reply"),
    [
        (
            "thanks!",
            "Your answers are in and being reviewed. Feel free to ask anything about the job.",
        ),
        ("status", "Your answers are in and being reviewed."),
        ("وضعیت من چی شد؟", "Your answers are in and being reviewed."),
    ],
)
async def test_candidate_status_after_screening(
    runtime: Runtime, router: respx.MockRouter, text: str, reply: str
) -> None:
    candidate_api(router, "done", status="screened")
    result = await candidate(runtime, text)
    assert texts(result) == reply


async def test_candidate_done_greeting(runtime: Runtime, router: respx.MockRouter) -> None:
    candidate_api(router, "done", status="screened")
    result = await candidate(runtime, action="start")
    assert texts(result) == dialog.DONE


@pytest.mark.parametrize("text", ["Do I need to bring my ID card?", "کارت ملی لازمه؟"])
async def test_candidate_is_told_niroo_never_wants_id(
    runtime: Runtime, router: respx.MockRouter, text: str
) -> None:
    candidate_api(router, "done", status="screened")
    questions = router.post(f"{API}/candidates/c1/questions")
    result = await candidate(runtime, text)
    assert texts(result) == ANTI_FRAUD_LINE
    assert not questions.called


async def test_candidate_questions_use_the_fact_sheet_or_the_owner(
    runtime: Runtime, router: respx.MockRouter
) -> None:
    candidate_api(router, "done", status="screened")
    questions = router.post(f"{API}/candidates/c1/questions").mock(
        return_value=httpx.Response(201, json={})
    )
    hours = await candidate(runtime, "What are the working hours?")
    assert texts(hours) == "Days and hours: Saturday to Wednesday, 16:00–22:00."
    assert not questions.called
    unknown = await candidate(runtime, "Is there parking for staff?")
    assert sent(questions) == {"text": "Is there parking for staff?"}
    assert texts(unknown) == factsheet.ASK_OWNER


async def test_candidate_facts_only_question_without_an_answer(
    runtime: Runtime, router: respx.MockRouter
) -> None:
    candidate_api(router, "facts_only")
    result = await candidate(runtime, "Is there parking for staff?")
    assert texts(result) == dialog.NO_FACT


async def test_candidate_commands(runtime: Runtime, router: respx.MockRouter) -> None:
    candidate_api(router)
    handoff = router.post(f"{API}/candidates/c1/handoff").mock(
        return_value=httpx.Response(201, json={})
    )
    router.post(f"{API}/candidates/c1/token").mock(
        return_value=httpx.Response(200, json={"status_url": "http://niroo.test/s/abc"})
    )
    human = await candidate(runtime, "Can I talk to a person?")
    assert sent(handoff)["kind"] == "human_contact"
    assert texts(human) == messages.HUMAN_HANDOFF
    erase = await candidate(runtime, "Please delete my data")
    assert texts(erase) == messages.ERASE
    assert buttons(erase) == [{"text": "My page", "url": "http://niroo.test/s/abc"}]


async def test_candidate_sees_when_niroo_is_busy(
    runtime: Runtime, router: respx.MockRouter
) -> None:
    router.get(f"{API}/candidates/c1/context").mock(side_effect=httpx.ConnectError("down"))
    result = await candidate(runtime, "hello")
    assert texts(result) == dialog.UNAVAILABLE


async def test_scoring_waits_for_a_credit(runtime: Runtime, router: respx.MockRouter) -> None:
    router.get(f"{API}/candidates/c1/assessment-allowed").mock(
        return_value=httpx.Response(200, json={"allowed": False})
    )
    assert await scoring.score(runtime, "biz_1", "c1") is None


async def test_scoring_uses_the_domain_rules(runtime: Runtime, router: respx.MockRouter) -> None:
    router.get(f"{API}/candidates/c1/assessment-allowed").mock(
        return_value=httpx.Response(200, json={"allowed": True})
    )
    router.get(f"{API}/candidates/c1/context").mock(
        return_value=httpx.Response(
            200,
            json={
                "hire": {"role_title": "Barista"},
                "questions": [QUESTIONS[0]],
                "session": {
                    "answers": [{"question_id": "skill", "text": "Yes", "structured": True}]
                },
            },
        )
    )
    saved = router.post(f"{API}/candidates/c1/assessment").mock(
        return_value=httpx.Response(201, json={"assessment_id": "asm_1"})
    )
    assert await scoring.score(runtime, "biz_1", "c1") == "asm_1"
    body = saved.calls[-1].request.content.decode()
    assert '"band":"strong"' in body.replace(" ", "")
