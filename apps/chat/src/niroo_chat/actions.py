from datetime import datetime
from typing import Any

from niroo_chat.channels import Message, message
from niroo_chat.runtime import Runtime
from niroo_chat.store import Conversation
from niroo_chat.upstream import problem_code, problem_detail
from niroo_common.platform import PlatformError, PlatformUnavailable, seg
from niroo_domain.jalali import format_datetime

OWNER_ACTIONS = frozenset(
    {"apr", "sl", "dec", "pub", "resume", "attended", "noshow", "ho", "cq", "survey", "biz"}
)
CANDIDATE_ACTIONS = frozenset({"pick", "confirm", "resched", "cancel", "fair", "pool", "onboard"})
CHOICE_LABELS = {"interview": "invite to interview", "later": "maybe later", "no": "not this time"}
STALE = "This card is out of date; you can see the latest status under “Approvals”."
FORBIDDEN = "You don't have permission to do this; please ask the business owner."
UNAVAILABLE = "I can't reach Niroo right now; please try again in a few minutes."


def is_local(conv: Conversation, action: str) -> bool:
    kind = action.split(":", 1)[0]
    if conv.party == "owner":
        return kind in OWNER_ACTIONS
    return kind in CANDIDATE_ACTIONS


async def handle(rt: Runtime, conv: Conversation, action: str) -> list[Message]:
    try:
        if conv.party == "owner":
            return await _owner(rt, conv, action)
        return await _candidate(rt, conv, action)
    except PlatformUnavailable:
        return [message(UNAVAILABLE)]
    except PlatformError as exc:
        code = problem_code(exc)
        if exc.status == 409 and code in {
            "NIROO_INVALID_STATE_TRANSITION",
            "NIROO_HIRE_NOT_ACTIVE",
        }:
            return [message(STALE if action.startswith("apr:") else problem_detail(exc) or STALE)]
        if exc.status == 403:
            return [message(problem_detail(exc) or FORBIDDEN)]
        if code == "NIROO_SLOT_UNAVAILABLE":
            return [message("That time is no longer free; please pick one of the other times.")]
        return [message(problem_detail(exc) or "Sorry, that can't be done right now.")]


async def _owner(rt: Runtime, conv: Conversation, action: str) -> list[Message]:
    kind, _, rest = action.partition(":")
    parts = rest.split(":")
    common: dict[str, Any] = {"business": conv.business_id, "acting_user": conv.user_id}
    match kind:
        case "apr":
            approval_id, decision = parts[0], parts[1] if len(parts) > 1 else "approve"
            result = await rt.api.post(
                f"/approvals/{seg(approval_id)}/decision", json={"decision": decision}, **common
            )
            if decision == "reject":
                return [message("Declined. No action was taken.")]
            return [message("✅ Approved and done." if result.get("executed") else "✅ Approved.")]
        case "sl":
            item_id, choice = parts[0], parts[1]
            await rt.api.post(
                f"/shortlist-items/{seg(item_id)}/choice", json={"choice": choice}, **common
            )
            text = f"Saved: {CHOICE_LABELS.get(choice, choice)}. You can change this until the invitations go out."
            if choice == "interview":
                text += "\nOnce you've finished choosing, tell me your free hours for interviews and I'll suggest times."
            return [message(text)]
        case "dec":
            candidate_id, decision = parts[0], parts[1]
            result = await rt.api.post(
                f"/candidates/{seg(candidate_id)}/decisions", json={"type": decision}, **common
            )
            outs = [message("Saved ✅")]
            nxt = result.get("next") or {}
            if nxt.get("kind") == "confirm_rejections":
                count = int(nxt.get("pending_count", 0))
                people = "1 more person" if count == 1 else f"{count} more people"
                preview = {"text": "Final rejection list", "url": str(nxt.get("preview_url", ""))}
                outs.append(
                    message(
                        f"Result messages for {people} are ready; please review the list and approve them.",
                        [[preview]],
                    )
                )
            return outs
        case "pub":
            await rt.api.post(f"/publications/{seg(parts[0])}/posted", **common)
            return [message("Noted. I'll keep an eye on this channel's numbers.")]
        case "resume":
            await rt.api.post(f"/hires/{seg(parts[0])}/resume", **common)
            return [message("The hiring project is active again.")]
        case "attended" | "noshow":
            await rt.api.post(
                f"/interviews/{seg(parts[0])}/outcome",
                json={"attended": kind == "attended"},
                **common,
            )
            if kind == "attended":
                return [
                    message(
                        "Saved. Whenever you decide, just say “I hired …” or record it on the candidate's profile."
                    )
                ]
            return [message("Noted that they didn't show up.")]
        case "ho" | "cq":
            conv.pending["reply_to"] = {"kind": kind, "id": parts[0]}
            return [message("Write your answer and I'll send it to the candidate as is.")]
        case "survey":
            hire_id, score = parts[0], int(parts[1])
            await rt.api.post("/feedback", json={"hire_id": hire_id, "score": score}, **common)
            return [message("Thanks for your feedback 🙏")]
        case "biz":
            chosen = next((b for b in conv.businesses if b["id"] == parts[0]), None)
            if chosen is None:
                return [message("I couldn't find that business.")]
            conv.business_id = chosen["id"]
            conv.conversation = f"own:{chosen['id']}:{conv.user_id}"
            conv.context = {}
            return [message(f"Active business: {chosen['name']}")]
    return [message("Sorry, I didn't catch that.")]


async def owner_reply(rt: Runtime, conv: Conversation, text: str) -> list[Message]:
    target = conv.pending.pop("reply_to", None) or {}
    common: dict[str, Any] = {"business": conv.business_id, "acting_user": conv.user_id}
    try:
        if target.get("kind") == "ho":
            await rt.api.post(
                f"/handoffs/{seg(target['id'])}/answer", json={"text": text}, **common
            )
        else:
            await rt.api.post(
                f"/candidate-questions/{seg(target['id'])}/answer",
                json={"answer": text, "add_to_fact_sheet": False},
                **common,
            )
    except PlatformUnavailable:
        conv.pending["reply_to"] = target
        return [message(UNAVAILABLE)]
    except PlatformError as exc:
        return [message(problem_detail(exc) or "Sorry, that wasn't sent.")]
    return [message("Sent to the candidate ✅")]


async def _candidate(rt: Runtime, conv: Conversation, action: str) -> list[Message]:
    kind, _, rest = action.partition(":")
    parts = rest.split(":")
    if kind == "fair":
        await rt.api.post(
            f"/candidates/{seg(conv.candidate_id)}/survey",
            business=conv.business_id,
            json={"score": int(parts[-1])},
        )
        return [message("Thank you. Your answer is anonymous and helps keep hiring fair.")]
    if kind == "pool":
        joined = await rt.api.post(
            f"/candidates/{seg(conv.candidate_id)}/pool",
            business=conv.business_id,
            json={"join": rest == "yes"},
        )
        if joined.get("member"):
            return [
                message(
                    f"Done. {joined['business_name']} may contact you about a future opening for "
                    "up to 12 months. You can leave any time from your status page."
                )
            ]
        return [message("No problem. You won't hear about future openings.")]
    if kind == "onboard":
        if not conv.candidate_id or len(parts) != 2 or parts[1] != conv.candidate_id:
            return [message("This button is out of date. Open the latest hiring message instead.")]
        if parts[0] != "yes":
            return [message("No problem. Nothing was shared.")]
        try:
            await rt.api.post(
                f"/candidates/{seg(conv.candidate_id)}/onboarding", business=conv.business_id
            )
        except PlatformError as exc:
            return [message(problem_detail(exc) or "Your details could not be shared just now.")]
        return [message("Done. The company can prepare your first day now.")]
    interview_id = parts[0]
    path = {
        "pick": "pick",
        "confirm": "confirm",
        "resched": "reschedule",
        "cancel": "cancel",
    }[kind]
    params = {"slot": int(parts[1])} if kind == "pick" and len(parts) > 1 else None
    result = await rt.api.post(
        f"/interviews/{seg(interview_id)}/candidate/{path}",
        business=conv.business_id,
        params=params,
    )
    when = (
        format_datetime(datetime.fromisoformat(result["starts_at"]))
        if result.get("starts_at")
        else ""
    )
    match kind:
        case "pick":
            booked = (
                f"Your interview is booked for {when}." if when else "Your interview is booked."
            )
            return [
                message(
                    f"{booked} I'll remind you the day before and an hour before.",
                    [
                        [
                            {"text": "I'll be there", "data": f"confirm:{interview_id}"},
                            {"text": "Reschedule", "data": f"resched:{interview_id}"},
                        ]
                    ],
                )
            ]
        case "confirm":
            return [message("Great! We look forward to seeing you.")]
        case "resched":
            return [message("I'll send you some new times.")]
        case _:
            return [
                message(
                    "Your interview is cancelled. If you change your mind, just write to me here."
                )
            ]
