import json
from typing import Any

from niroo_agent.niroo import problem_code, problem_detail
from niroo_agent.replies import Buttons, Out, TurnResult
from niroo_agent.runtime import Runtime
from niroo_agent.turns import TurnIn
from niroo_common.integrations.llm import prompt
from niroo_common.platform import PlatformError, PlatformUnavailable, seg
from niroo_domain.commands import OwnerCommand, OwnerIntent, parse_owner
from niroo_domain.states import HIRE_STATE_LABELS

INTAKE_STATES = frozenset({"intake", "salary"})
CLOSED_STATES = frozenset({"completed", "cancelled"})
VOICE_CHECKED = frozenset(
    {
        OwnerIntent.NEW_HIRE,
        OwnerIntent.ANSWER,
        OwnerIntent.HOURS,
        OwnerIntent.CANCEL,
        OwnerIntent.STOP_COLLECTING,
        OwnerIntent.HIRE,
    }
)
HOURS_EXAMPLE = "“Saturday and Sunday, 4 to 7 pm”"
HELP = "\n".join(
    [
        "I'm Niroo, your hiring assistant, with you from the first idea to the shortlist. Try:",
        "• “I need a barista for the evening shift”",
        "• “Any news on the barista hire?”",
        "• “Send me the shortlist”",
        "• “I'm free for interviews Saturday and Sunday, 4 to 7 pm”",
        "• “Pause” · “Resume” · “No more candidates”",
        "Commands: /new · /hires · /shortlist · /approvals · /hours · /pause · /settings",
    ]
)
CONFIRM = {
    OwnerIntent.PAUSE: ("Pause this hire?", "Yes, pause it", "say:pause"),
    OwnerIntent.STOP_COLLECTING: (
        "Stop taking new candidates?",
        "Yes, stop",
        "say:no more candidates",
    ),
}
CREDIT = "A new hire needs a hire credit. You can buy one here:"
UNAVAILABLE = "I can't reach Niroo right now. Please try again in a few minutes."
NO_ACTIVE_HIRE = "You don't have an active hire right now."
ACCEPT_RANGE = "That range works"


class OwnerTurn:
    def __init__(self, rt: Runtime, turn: TurnIn) -> None:
        self.rt = rt
        self.turn = turn
        self.biz = turn.business_id or ""
        self.ctx: dict[str, Any] = dict(turn.context)
        self.out: list[Out] = []

    def add(self, text: str, buttons: Buttons | None = None) -> None:
        if text or buttons:
            self.out.append(Out(text, buttons or []))

    def done(self) -> TurnResult:
        return TurnResult(self.out, self.ctx)

    @property
    def web(self) -> str:
        return self.rt.settings.web_url.rstrip("/")

    async def run(self) -> TurnResult:
        if not self.biz:
            self.add(
                "First, connect your account and set up your business:",
                [[{"text": "Get started on the web", "url": f"{self.web}/start"}]],
            )
            return self.done()
        try:
            if self.turn.action:
                await self.on_action(self.turn.action)
            else:
                await self.on_text(self.turn.text.strip())
        except PlatformUnavailable:
            self.add(UNAVAILABLE)
        except PlatformError as exc:
            self.explain(exc)
        return self.done()

    def explain(self, exc: PlatformError) -> None:
        code = problem_code(exc)
        match code:
            case "NIROO_PROJECT_CREDIT_REQUIRED":
                self.add(
                    CREDIT, [[{"text": "Buy a hire credit", "url": f"{self.web}/settings/billing"}]]
                )
            case "NIROO_DISCRIMINATORY_REQUEST" | "NIROO_PROHIBITED_CONTENT":
                self.add(problem_detail(exc))
            case "NIROO_AVAILABILITY_REQUIRED":
                self.ctx["await"] = "hours"
                self.add(f"First, tell me when you're free for interviews, e.g. {HOURS_EXAMPLE}.")
            case "NIROO_NOT_FOUND":
                self.ctx.pop("hire_id", None)
                self.add("I couldn't find that hire. Write “my hires” to see the list.")
            case _:
                self.add(problem_detail(exc) or "I can't do that right now.")

    async def hire(self, hire_id: str | None = None) -> dict[str, Any] | None:
        target = hire_id or self.ctx.get("hire_id")
        if target:
            try:
                found: dict[str, Any] = await self.rt.api.get(
                    f"/hires/{seg(target)}", business=self.biz
                )
            except PlatformError as exc:
                if exc.status != 404:
                    raise
            else:
                self.ctx["hire_id"] = found["id"]
                return found
        overview = await self.rt.api.get(f"/businesses/{seg(self.biz)}/overview", business=self.biz)
        open_hires = [h for h in overview["hires"] if h["state"] not in CLOSED_STATES]
        if not open_hires:
            self.ctx.pop("hire_id", None)
            return None
        self.ctx["hire_id"] = open_hires[0]["id"]
        return dict(open_hires[0])

    async def on_text(self, text: str) -> None:
        if not text:
            self.add(HELP)
            return
        current = await self.hire()
        in_intake = current is not None and current["state"] in INTAKE_STATES
        command = parse_owner(text, in_intake=in_intake)
        waiting = self.ctx.get("await")
        if command.intent is OwnerIntent.ANSWER and not in_intake and waiting is None:
            understood = await self.understand(text, current)
            if understood is not None and understood.intent in CONFIRM:
                question, label, data = CONFIRM[understood.intent]
                self.add(
                    question, [[{"text": label, "data": data}, {"text": "No", "data": "noop"}]]
                )
                return
            command = understood or command
        if (
            self.turn.from_voice
            and command.intent in VOICE_CHECKED
            and not self.ctx.pop("voice_ok", False)
        ):
            self.ctx["await"] = "voice"
            self.ctx["pending_text"] = text
            self.add(
                f"Here's what I heard: “{text}”\nIs that right?",
                [
                    [
                        {"text": "That's right", "data": "voice:ok"},
                        {"text": "Fix it", "data": "voice:fix"},
                    ]
                ],
            )
            return
        if waiting in {"hours", "hours_confirm"} and command.intent in {
            OwnerIntent.ANSWER,
            OwnerIntent.HOURS,
        }:
            await self.hours(text)
            return
        if waiting == "new_hire" and command.intent is OwnerIntent.ANSWER:
            self.ctx.pop("await", None)
            await self.new_hire(text)
            return
        self.ctx.pop("await", None)
        payload = str(command.slots.get("payload", ""))
        match command.intent:
            case OwnerIntent.NEW_HIRE:
                if text.startswith("/new") and not payload:
                    self.ctx["await"] = "new_hire"
                    self.add(
                        "Who do you need? Tell me in one sentence, e.g. “a cashier for the mornings”."
                    )
                else:
                    await self.new_hire(payload or text)
            case OwnerIntent.ANSWER:
                if current is not None and in_intake:
                    await self.intake_answer(current, text)
                elif current is None:
                    await self.new_hire(text)
                else:
                    self.add("Sorry, I didn't quite get that. " + HELP)
            case OwnerIntent.HOURS:
                if text.startswith("/hours") and not payload:
                    self.ctx["await"] = "hours"
                    self.add(
                        f"Which days and hours are you free for interviews? E.g. {HOURS_EXAMPLE}."
                    )
                else:
                    await self.hours(payload or text)
            case OwnerIntent.STATUS:
                await self.status(current)
            case OwnerIntent.PROJECTS:
                await self.projects()
            case OwnerIntent.SHORTLIST:
                await self.shortlist(current)
            case OwnerIntent.APPROVALS:
                await self.approvals()
            case OwnerIntent.PAUSE:
                await self.hire_action(
                    current, "pause", "The hire is paused. Write “resume” whenever you're ready."
                )
            case OwnerIntent.RESUME:
                await self.hire_action(current, "resume", "The hire is active again.")
            case OwnerIntent.STOP_COLLECTING:
                await self.hire_action(
                    current,
                    "stop-collecting",
                    "No new candidates from now on; chats that have already started will carry on.",
                )
            case OwnerIntent.CANCEL:
                if current is None:
                    self.add("You don't have an active hire to cancel.")
                else:
                    self.add(
                        f"Cancel the “{current['role_title']}” hire? This can't be undone.",
                        [
                            [
                                {"text": "Yes, cancel it", "data": f"cancel:{current['id']}"},
                                {"text": "No", "data": "noop"},
                            ]
                        ],
                    )
            case OwnerIntent.HIRE:
                await self.record_hire(current, str(command.slots.get("name", "")))
            case OwnerIntent.YES:
                await self.approvals(hint="To go ahead, tap “Approve” on the card.")
            case OwnerIntent.NO:
                self.add(
                    "What should I change? Just tell me (e.g. “add the pay too”) or edit the ad on the web.",
                    [
                        [
                            {
                                "text": "Edit the ad",
                                "url": f"{self.web}/hires/{self.ctx.get('hire_id', '')}/ad",
                            }
                        ]
                    ]
                    if self.ctx.get("hire_id")
                    else None,
                )
            case OwnerIntent.SETTINGS:
                self.add(
                    "Settings (autonomy, interview hours, message templates, channels and team) are on the web:",
                    [[{"text": "Settings", "url": f"{self.web}/settings/autonomy"}]],
                )
            case _:
                self.add(HELP)

    async def understand(self, text: str, current: dict[str, Any] | None) -> OwnerCommand | None:
        if not self.rt.ai.available:
            return None
        data = await self.rt.ai.json(
            prompt("owner_command"),
            json.dumps(
                {
                    "message": text,
                    "intake_in_progress": False,
                    "active_role": current["role_title"] if current else None,
                    "active_state": current["state"] if current else None,
                },
                ensure_ascii=False,
            ),
        )
        if data is None or data.get("intent") in {None, "unknown"}:
            return None
        try:
            intent = OwnerIntent(str(data["intent"]))
        except ValueError:
            return None
        self.ctx["lang"] = data.get("language") or "en"
        slots: dict[str, str] = {}
        if intent is OwnerIntent.HIRE and data.get("name"):
            slots["name"] = str(data["name"])[:80]
        elif intent is OwnerIntent.HOURS and data.get("hours_text"):
            slots["payload"] = str(data["hours_text"])[:300]
        elif intent is OwnerIntent.NEW_HIRE:
            slots["payload"] = text
        return OwnerCommand(intent, slots)

    async def on_action(self, action: str) -> None:
        kind, _, rest = action.partition(":")
        match kind:
            case "voice":
                pending = str(self.ctx.pop("pending_text", ""))
                self.ctx.pop("await", None)
                if rest == "ok" and pending:
                    self.ctx["voice_ok"] = True
                    await self.on_text(pending)
                    self.ctx.pop("voice_ok", None)
                else:
                    self.add("No problem. Please write or say it again.")
            case "say":
                await self.on_text(rest)
            case "hours":
                await self.hours_decision(rest == "ok")
            case "propose":
                await self.propose(rest)
            case "hire":
                found = await self.hire(rest)
                await self.status(found)
            case "cancel":
                await self.hire_action(
                    await self.hire(rest), "cancel", "The hire has been cancelled."
                )
            case "noop":
                self.add("Okay, I've left it as it is.")
            case "menu":
                self.add(HELP)
            case _:
                self.add(HELP)

    async def new_hire(self, text: str) -> None:
        channel = self.turn.channel if self.turn.channel in {"bale", "telegram", "web"} else "web"
        out = await self.rt.api.post(
            "/hires", business=self.biz, json={"text": text, "channel_origin": channel}
        )
        self.ctx["hire_id"] = out["hire_id"]
        self.intake_reply(out)

    async def intake_answer(self, current: dict[str, Any], text: str) -> None:
        out = await self.rt.api.post(
            f"/hires/{seg(current['id'])}/intake", business=self.biz, json={"answer": text}
        )
        self.intake_reply(out)

    def intake_reply(self, out: dict[str, Any]) -> None:
        if out.get("reply"):
            self.add(out["reply"])
        question = out.get("next_question")
        if question:
            buttons: Buttons = []
            suggestion = out.get("salary_suggestion") or {}
            if question["id"] == "salary" and suggestion.get("sufficient"):
                buttons = [[{"text": ACCEPT_RANGE, "data": f"say:{ACCEPT_RANGE}"}]]
            left = int(out.get("questions_left") or 0)
            tail = f"\n(Up to {left} more questions)" if left > 1 else ""
            self.add(question["text"] + tail, buttons)
            return
        if out.get("summary"):
            rows = "\n".join(f"• {r['label']}: {r['value']}" for r in out["summary"])
            self.add("Here's the summary:\n" + rows)
        if out.get("pending_action_id"):
            self.add(
                "I've sent you a card to approve publishing the ad.",
                [[{"text": "Review the ad", "url": f"{self.web}/hires/{out['hire_id']}/ad"}]],
            )

    async def hours(self, text: str) -> None:
        self.ctx.pop("pending_hours", None)
        try:
            parsed = await self.rt.api.put(
                "/settings/availability", business=self.biz, json={"text": text, "confirm": False}
            )
        except PlatformError as exc:
            if exc.status == 422:
                self.ctx["await"] = "hours"
                self.add(problem_detail(exc))
                return
            raise
        self.ctx["await"] = "hours_confirm"
        self.ctx["pending_hours"] = {
            "weekly_slots": parsed["weekly_slots"],
            "exceptions": parsed["exceptions"],
            "expected_version": parsed["version"],
        }
        self.add(
            f"Here's what I understood: {parsed['summary']}\nIs that right?",
            [
                [
                    {"text": "That's right", "data": "hours:ok"},
                    {"text": "Fix it", "data": "hours:fix"},
                ]
            ],
        )

    async def hours_decision(self, ok: bool) -> None:
        pending = self.ctx.pop("pending_hours", None)
        waiting = self.ctx.pop("await", None)
        if (
            not ok
            or waiting != "hours_confirm"
            or not isinstance(pending, dict)
            or not isinstance(pending.get("expected_version"), int)
            or not pending.get("weekly_slots")
            or not isinstance(pending.get("exceptions"), list)
        ):
            self.ctx["await"] = "hours"
            self.add(
                "Please write it again, e.g. “Saturday and Sunday, 4 to 7 pm, but not this Thursday”."
            )
            return
        try:
            saved = await self.rt.api.put(
                "/settings/availability",
                business=self.biz,
                json={
                    "weekly_slots": pending["weekly_slots"],
                    "exceptions": pending["exceptions"],
                    "expected_version": pending["expected_version"],
                    "confirm": True,
                },
            )
        except PlatformError as exc:
            if exc.status != 412:
                raise
            self.ctx["await"] = "hours"
            self.add("The interview hours changed. Please give me the times again to review.")
            return
        self.add(f"Saved: {saved['summary']}")
        current = await self.hire()
        if current is not None and current["state"] in {"shortlist_ready", "interviewing"}:
            self.add(
                "Shall I suggest interview times to the people you marked “Interview”?",
                [[{"text": "Yes, suggest times", "data": f"propose:{current['id']}"}]],
            )

    async def propose(self, hire_id: str) -> None:
        await self.rt.api.post(f"/hires/{seg(hire_id)}/propose-slots", business=self.biz)
        self.add(
            "I've lined up 3 times for each person. Approve the invitation card and I'll send them out."
        )

    async def status(self, current: dict[str, Any] | None) -> None:
        if current is None:
            self.add("You don't have an active hire yet. Tell me who you need.")
            return
        counts = current.get("counts") or {}
        lines = [
            f"“{current['role_title']}” — {HIRE_STATE_LABELS.get(current['state'], current['state'])}",
            current.get("next_step", {}).get("text", ""),
            (
                f"Candidates: {counts.get('candidates', 0)} · "
                f"Screened: {counts.get('completed', 0)} · "
                f"Shortlisted: {counts.get('shortlisted', 0)} · "
                f"Interviews: {counts.get('interviews', 0)}"
            ),
        ]
        buttons: Buttons = []
        if counts.get("pending_approvals"):
            lines.append(waiting_line(int(counts["pending_approvals"])))
            buttons.append([{"text": "Approvals", "data": "say:/approvals"}])
        if counts.get("shortlisted") or current["state"] == "shortlist_ready":
            buttons.append([{"text": "Shortlist", "data": "say:/shortlist"}])
        buttons.append([{"text": "Details on the web", "url": f"{self.web}/hires/{current['id']}"}])
        self.add("\n".join(line for line in lines if line), buttons)

    async def projects(self) -> None:
        overview = await self.rt.api.get(f"/businesses/{seg(self.biz)}/overview", business=self.biz)
        hires = overview["hires"]
        if not hires:
            self.add("You don't have any hires yet. Tell me who you need.")
            return
        buttons: Buttons = [
            [
                {
                    "text": f"{h['role_title'] or 'New hire'} · {HIRE_STATE_LABELS.get(h['state'], h['state'])}",
                    "data": f"hire:{h['id']}",
                }
            ]
            for h in hires[:10]
        ]
        self.add("Your hires (tap one to open it):", buttons)

    async def shortlist(self, current: dict[str, Any] | None) -> None:
        if current is None:
            self.add(NO_ACTIVE_HIRE)
            return
        view = await self.rt.api.get(f"/hires/{seg(current['id'])}/shortlist", business=self.biz)
        completed = int((current.get("counts") or {}).get("completed", 0))
        if not view.get("items") and completed and current["state"] not in INTAKE_STATES:
            view = await self.rt.api.post(
                f"/hires/{seg(current['id'])}/shortlist/build",
                business=self.biz,
                params={"announce": "false"},
            )
        if not view.get("items"):
            self.add(
                f"The shortlist isn't ready yet; {plural(completed, 'candidate')} screened so far. "
                "I'll let you know once there are enough, or 72 hours after the ad goes live."
            )
            return
        self.add(*shortlist_card(current, view, self.web))

    async def approvals(self, hint: str = "") -> None:
        cards = await self.rt.api.get("/approvals", business=self.biz)
        if not cards:
            self.add(hint or "Nothing is waiting for your approval.")
            return
        if hint:
            self.add(hint)
        for card in cards[:5]:
            self.add(
                f"🟠 {card['summary']}",
                [
                    [
                        {"text": "Approve", "data": f"apr:{card['id']}:approve"},
                        {"text": "Reject", "data": f"apr:{card['id']}:reject"},
                    ],
                    [{"text": "Edit on the web", "url": f"{self.web}/approvals#{card['id']}"}],
                ],
            )

    async def hire_action(self, current: dict[str, Any] | None, action: str, done: str) -> None:
        if current is None:
            self.add(NO_ACTIVE_HIRE)
            return
        await self.rt.api.post(f"/hires/{seg(current['id'])}/{seg(action)}", business=self.biz)
        self.add(done)

    async def record_hire(self, current: dict[str, Any] | None, name: str) -> None:
        if current is None or not name:
            self.add("I couldn't tell which candidate or hire you mean.")
            return
        found = await self.rt.api.get(
            f"/hires/{seg(current['id'])}/find-candidate", business=self.biz, name=name
        )
        if not found:
            self.add(f"I couldn't find a candidate called “{name}” in this hire.")
            return
        self.add(
            "A hire is only recorded once you confirm it yourself:",
            [
                [{"text": f"Record hire: {c['display_name']}", "data": f"dec:{c['id']}:hire"}]
                for c in found[:5]
            ],
        )


def shortlist_card(current: dict[str, Any], view: dict[str, Any], web: str) -> tuple[str, Buttons]:
    items = view["items"]
    lines = [
        f"Shortlist for “{current['role_title']}”: the top {len(items)} of "
        f"{plural(int(view['screened_count']), 'screened candidate')}."
    ]
    for item in items:
        reasons = "; ".join(r["text"] for r in item["reasons"][:2])
        mark = {"interview": " ✅", "later": " ⏳", "no": " ✖"}.get(
            item.get("owner_choice") or "", ""
        )
        lines.append(f"{item['rank']}. {item['display_name']}{mark} — {reasons}")
        if item.get("concerns"):
            lines.append(f"   Concern: {item['concerns'][0]}")
    if view.get("rest_summary"):
        lines.append(view["rest_summary"])
    buttons: Buttons = [
        [
            {
                "text": f"{item['rank']}. {item['display_name']} · Interview",
                "data": f"sl:{item['shortlist_item_id']}:interview",
            },
            {"text": "Later", "data": f"sl:{item['shortlist_item_id']}:later"},
            {"text": "No", "data": f"sl:{item['shortlist_item_id']}:no"},
        ]
        for item in items
    ]
    buttons.append(
        [{"text": "Open the full shortlist", "url": f"{web}/hires/{current['id']}/shortlist"}]
    )
    return "\n".join(lines), buttons


def plural(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def waiting_line(count: int) -> str:
    if count == 1:
        return "One thing is waiting for your approval."
    return f"{count} things are waiting for your approval."
