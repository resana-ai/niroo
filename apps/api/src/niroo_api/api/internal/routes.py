from datetime import datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import or_, select

from niroo_api import schemas
from niroo_api.api.deps import InternalCtx
from niroo_api.api.v1.candidates import store_file
from niroo_api.db import SYSTEM_TENANT, set_tenant
from niroo_api.models import (
    Business,
    BusinessMember,
    Candidate,
    ChannelLink,
    Feedback,
    Handoff,
    HireProject,
    OutboundMessage,
    OwnChannel,
    PendingAction,
    Publication,
    ScreeningSession,
    ShortlistItem,
)
from niroo_api.services import (
    activity,
    ads,
    approvals,
    business,
    candidates,
    companion,
    config,
    fairness,
    hire_records,
    hires,
    interviews,
    messaging,
    project_usage,
    public,
    shortlists,
    sweeps,
    talent,
    views,
)
from niroo_api.services.context import Ctx, get_or_404
from niroo_api.services.search import matches
from niroo_common.ids import new_id
from niroo_common.problems import Problem
from niroo_common.security import Principal, require_service
from niroo_domain.autonomy import MemberRole
from niroo_domain.intake import HireNeeds

router = APIRouter(prefix="/internal/v1", include_in_schema=False)
VIEWER_KINDS = frozenset(
    {"daily_digest", "published", "project_expired", "always_on_renewed", "completed"}
)
Chat = Annotated[Principal, Depends(require_service("niroo-chat"))]
Agent = Annotated[Principal, Depends(require_service("niroo-agent", "niroo-chat"))]
Sourcing = Annotated[Principal, Depends(require_service("niroo-sourcing", "niroo-agent"))]


class LinkClaim(BaseModel):
    token: str
    platform: str
    chat_ref: str


class CandidateStart(BaseModel):
    code: str
    channel: str
    identity_ref: str | None = None
    name: str | None = None


class ConsentIn(BaseModel):
    granted: bool


class NameIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str | None = None


class AnswerIn(BaseModel):
    question_id: str
    text: str
    structured: Any = None
    display: str | None = None
    from_voice: bool = False
    followed_up: bool = False
    advance: bool = True


class TranscriptIn(BaseModel):
    direction: str
    text: str
    from_voice: bool = False


class HandoffIn(BaseModel):
    message: str
    kind: str = "human_contact"


class QuestionIn(BaseModel):
    text: str


class OutboundResult(BaseModel):
    status: str
    channel: str | None = None
    error: str | None = None
    not_before: datetime | None = None


class PublicationPatch(BaseModel):
    status: str
    url: str | None = None
    error: str | None = None
    external_ref: str | None = Field(default=None, max_length=64)


class SurveyIn(BaseModel):
    hire_id: str
    score: int = Field(ge=1, le=5)


class ReplyIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


@router.get("/channel-links")
async def channel_link(ctx: InternalCtx, _: Chat, platform: str, chat_ref: str) -> dict[str, Any]:
    await set_tenant(ctx.session, SYSTEM_TENANT)
    link = await ctx.session.scalar(
        select(ChannelLink).where(
            ChannelLink.platform == platform, ChannelLink.chat_ref == chat_ref
        )
    )
    if link is None:
        raise Problem(404, "not-found", "unlinked chat")
    rows = (
        await ctx.session.execute(
            select(BusinessMember, Business)
            .join(Business, Business.id == BusinessMember.business_id)
            .where(
                BusinessMember.resana_user_id == link.resana_user_id,
                BusinessMember.status == "active",
            )
        )
    ).all()
    return {
        "user_id": link.resana_user_id,
        "display_name": link.display_name,
        "businesses": [
            {"id": b.id, "name": b.name, "role": m.role, "org_id": b.resana_org_id} for m, b in rows
        ],
    }


@router.post("/channel-links/claim")
async def claim_link(body: LinkClaim, ctx: InternalCtx, _: Chat) -> dict[str, Any]:
    link = await business.claim_link(ctx, body.token, body.platform, body.chat_ref)
    return {"user_id": link.resana_user_id, "display_name": link.display_name}


class DirectLink(BaseModel):
    user_id: str = Field(min_length=3, max_length=64)
    display_name: str = Field(default="", max_length=120)
    platform: Literal["bale", "telegram"]
    chat_ref: str = Field(min_length=1, max_length=64)


@router.post("/channel-links/direct")
async def direct_link(body: DirectLink, ctx: InternalCtx, _: Chat) -> dict[str, Any]:
    link = await business.link_chat(
        ctx, body.user_id, body.display_name, body.platform, body.chat_ref
    )
    return {"user_id": link.resana_user_id, "display_name": link.display_name}


@router.get("/candidates/{candidate_id}/route")
async def candidate_route(candidate_id: str, ctx: InternalCtx, _: Agent) -> dict[str, Any]:
    await set_tenant(ctx.session, SYSTEM_TENANT)
    candidate = await ctx.session.get(Candidate, candidate_id)
    if candidate is None:
        raise Problem(404, "not-found")
    return {
        "candidate_id": candidate.id,
        "business_id": candidate.tenant_id,
        "hire_id": candidate.hire_id,
        "channel": candidate.channel,
    }


@router.post("/candidates/start", status_code=status.HTTP_201_CREATED)
async def start_candidate(body: CandidateStart, ctx: InternalCtx, _: Agent) -> dict[str, Any]:
    link, hire = await public.resolve_link(ctx, body.code)
    candidate, resumed, token = await candidates.create_candidate(
        ctx,
        hire,
        name=body.name or "",
        phone=None,
        channel=body.channel,
        source=f"{body.channel}_bot",
        added_by="self",
        identity_ref=body.identity_ref,
        link=link,
    )
    return {
        "candidate_id": candidate.id,
        "business_id": candidate.tenant_id,
        "org_id": ctx.biz.resana_org_id,
        "hire_id": hire.id,
        "resumed": resumed,
        "token": token,
        "conversation": candidate.conversation_ref,
    }


@router.get("/candidates/{candidate_id}/context")
async def candidate_context(candidate_id: str, ctx: InternalCtx, _: Agent) -> dict[str, Any]:
    candidate = await candidates.load(ctx, candidate_id)
    session = await candidates.session_of(ctx, candidate)
    hire = await hires.load(ctx, candidate.hire_id)
    ad = await hires.live_ad(ctx, hire.id)
    owner = await ctx.session.scalar(
        select(BusinessMember).where(
            BusinessMember.business_id == ctx.tenant, BusinessMember.role == "owner"
        )
    )
    return {
        "candidate": {
            "id": candidate.id,
            "status": candidate.status,
            "first_name": candidate.full_name.split()[0] if candidate.full_name else "",
            "has_name": bool(candidate.full_name),
            "has_phone": bool(candidate.phone_e164),
            "consented": candidate.consent_at is not None,
            "unsubscribed": candidate.unsubscribed,
            "channel": candidate.channel,
        },
        "session": {
            "state": session.state,
            "step": session.step,
            "current_index": session.current_index,
            "answers": session.answers,
            "followed_up": session.followed_up,
            "handoff_requested": session.handoff_requested,
        },
        "hire": {
            "id": hire.id,
            "role_title": hire.role_title,
            "state": hire.state,
            "collecting": hire.collecting,
        },
        "business": {
            "id": ctx.tenant,
            "name": ctx.biz.name,
            "owner_name": (owner.display_name if owner else "")
            or ctx.biz.owner_name
            or "the employer",
        },
        "questions": ad.screening_questions if ad else [],
        "fact_sheet": ad.fact_sheet if ad else {},
        "privacy_url": f"{ctx.rt.settings.web_url}/privacy",
        "status_url": f"{ctx.rt.settings.web_url}/c/",
    }


@router.post("/candidates/{candidate_id}/consent")
async def candidate_consent(
    candidate_id: str, body: ConsentIn, ctx: InternalCtx, _: Agent
) -> dict[str, str]:
    session = await candidates.consent(ctx, await candidates.load(ctx, candidate_id), body.granted)
    return {"step": session.step}


@router.post("/candidates/{candidate_id}/name")
async def candidate_name(
    candidate_id: str, body: NameIn, ctx: InternalCtx, _: Agent
) -> dict[str, str]:
    candidate = await candidates.load(ctx, candidate_id)
    await candidates.set_name(ctx, candidate, body.name, body.phone)
    return {"display_name": candidate.display_name}


@router.post("/candidates/{candidate_id}/answers")
async def candidate_answer(
    candidate_id: str, body: AnswerIn, ctx: InternalCtx, _: Agent
) -> dict[str, Any]:
    session = await candidates.record_answer(
        ctx, await candidates.load(ctx, candidate_id), body.model_dump()
    )
    return {"current_index": session.current_index, "answers": len(session.answers)}


@router.post("/candidates/{candidate_id}/transcript", status_code=status.HTTP_201_CREATED)
async def candidate_transcript(
    candidate_id: str, body: TranscriptIn, ctx: InternalCtx, _: Agent
) -> dict[str, str]:
    await candidates.record_message(
        ctx,
        await candidates.load(ctx, candidate_id),
        body.direction,
        body.text,
        from_voice=body.from_voice,
    )
    return {"status": "ok"}


@router.post("/candidates/{candidate_id}/complete")
async def candidate_complete(candidate_id: str, ctx: InternalCtx, _: Agent) -> dict[str, str]:
    session = await candidates.complete(ctx, await candidates.load(ctx, candidate_id))
    return {"state": session.state}


@router.post("/candidates/{candidate_id}/handoff", status_code=status.HTTP_201_CREATED)
async def candidate_handoff(
    candidate_id: str, body: HandoffIn, ctx: InternalCtx, _: Agent
) -> dict[str, str]:
    item = await candidates.handoff(
        ctx, await candidates.load(ctx, candidate_id), message=body.message, kind=body.kind
    )
    return {"handoff_id": item.id}


@router.post("/candidates/{candidate_id}/questions", status_code=status.HTTP_201_CREATED)
async def candidate_question(
    candidate_id: str, body: QuestionIn, ctx: InternalCtx, _: Agent
) -> dict[str, str]:
    question = await candidates.ask_owner(ctx, await candidates.load(ctx, candidate_id), body.text)
    return {"question_id": question.id}


@router.post("/candidates/{candidate_id}/survey", status_code=status.HTTP_201_CREATED)
async def candidate_survey(
    candidate_id: str, body: schemas.SurveyAnswerIn, ctx: InternalCtx, _: Chat
) -> dict[str, bool]:
    recorded = await fairness.record_survey(
        ctx, await candidates.load(ctx, candidate_id), body.score
    )
    return {"recorded": recorded}


@router.post("/candidates/{candidate_id}/pool")
async def candidate_pool(
    candidate_id: str, body: schemas.PoolAnswerIn, ctx: InternalCtx, _: Chat
) -> schemas.PoolAnswerOut:
    return await talent.answer(ctx, await candidates.load(ctx, candidate_id), body.join)


@router.post("/candidates/{candidate_id}/onboarding", summary="Share a hire with Pazira")
async def candidate_onboarding(candidate_id: str, ctx: InternalCtx, _: Chat) -> dict[str, str]:
    candidate = await candidates.load(ctx, candidate_id)
    hire = await get_or_404(ctx.session, HireProject, candidate.hire_id, label="hire")
    await hire_records.share(ctx, candidate, hire)
    return {"status": "shared"}


@router.post("/candidates/{candidate_id}/withdraw")
async def candidate_withdraw(candidate_id: str, ctx: InternalCtx, _: Agent) -> dict[str, str]:
    candidate = await candidates.load(ctx, candidate_id)
    await candidates.withdraw(ctx, candidate)
    return {"status": candidate.status}


@router.post("/candidates/{candidate_id}/unsubscribe")
async def candidate_unsubscribe(candidate_id: str, ctx: InternalCtx, _: Agent) -> dict[str, str]:
    candidate = await candidates.load(ctx, candidate_id)
    candidate.unsubscribed = True
    await talent.leave(ctx, candidate)
    return {"status": "unsubscribed"}


@router.post("/candidates/{candidate_id}/token")
async def candidate_token(candidate_id: str, ctx: InternalCtx, _: Agent) -> dict[str, str]:
    candidate = await candidates.load(ctx, candidate_id)
    token = candidates.page_token(ctx, candidate)
    return {"token": token, "status_url": f"{ctx.rt.settings.web_url}/c/{token}"}


class MeterIn(BaseModel):
    meter: Literal["sms", "asr_seconds"]
    reference: str = Field(min_length=1, max_length=150)
    quantity: int = Field(ge=1, le=180, strict=True)


class MeterResult(BaseModel):
    used: bool = Field(strict=True)


@router.post("/candidates/{candidate_id}/usage")
async def reserve_usage(
    candidate_id: str,
    body: MeterIn,
    ctx: InternalCtx,
    _: Chat,
) -> dict[str, str]:
    candidate = await candidates.load(ctx, candidate_id)
    return await project_usage.reserve(
        ctx, candidate=candidate, meter=body.meter, reference=body.reference, quantity=body.quantity
    )


@router.post("/usage/{receipt_id}/result")
async def record_usage(
    receipt_id: str,
    body: MeterResult,
    ctx: InternalCtx,
    _: Chat,
) -> dict[str, str]:
    return await project_usage.settle(ctx, receipt_id=receipt_id, used=body.used)


@router.get("/candidates/{candidate_id}/assessment-allowed")
async def candidate_assessment_allowed(
    candidate_id: str, ctx: InternalCtx, _: Agent
) -> dict[str, Any]:
    candidate = await candidates.load(ctx, candidate_id)
    allowed = await candidates.assessment_allowed(ctx, candidate)
    if not allowed:
        candidate.assessment_pending = True
    return {"allowed": allowed}


@router.post("/candidates/{candidate_id}/assessment", status_code=status.HTTP_201_CREATED)
async def candidate_assessment(
    candidate_id: str, body: dict[str, Any], ctx: InternalCtx, _: Agent
) -> dict[str, str]:
    row = await candidates.save_assessment(ctx, await candidates.load(ctx, candidate_id), body)
    return {"assessment_id": row.id}


@router.post("/candidates/{candidate_id}/files", status_code=status.HTTP_201_CREATED)
async def candidate_file(
    candidate_id: str, ctx: InternalCtx, _: Agent, file: Annotated[UploadFile, File()]
) -> dict[str, str]:
    candidate = await candidates.load(ctx, candidate_id)
    await store_file(ctx, candidate, file)
    await candidates.record_message(ctx, candidate, "in", f"[File: {file.filename}]")
    return {"status": "stored"}


@router.get("/hires/{hire_id}/screened")
async def hire_screened(hire_id: str, ctx: InternalCtx, _: Agent) -> dict[str, Any]:
    hire = await hires.load(ctx, hire_id)
    ad = await hires.live_ad(ctx, hire.id)
    return {
        "hire_id": hire.id,
        "role_title": hire.role_title,
        "questions": ad.screening_questions if ad else [],
    }


@router.post("/hires/{hire_id}/shortlist/build")
async def hire_shortlist_build(
    hire_id: str, ctx: InternalCtx, _: Agent, announce: bool = True
) -> schemas.ShortlistOut:
    hire = await hires.load(ctx, hire_id)
    await shortlists.build(ctx, hire, announce=announce)
    return await shortlists.view(ctx, hire)


@router.get("/hires/{hire_id}/shortlist")
async def hire_shortlist(hire_id: str, ctx: InternalCtx, _: Agent) -> schemas.ShortlistOut:
    return await shortlists.view(ctx, await hires.load(ctx, hire_id))


@router.get("/businesses/{business_id}/overview")
async def overview(business_id: str, ctx: InternalCtx, _: Agent) -> dict[str, Any]:
    if business_id != ctx.tenant:
        raise Problem(403, "forbidden")
    rows = (
        await ctx.session.scalars(
            select(HireProject)
            .where(HireProject.business_id == ctx.tenant)
            .order_by(HireProject.created_at.desc())
            .limit(20)
        )
    ).all()
    pending = await ctx.session.scalar(
        select(PendingAction.id)
        .where(
            PendingAction.tenant_id == ctx.tenant,
            PendingAction.status == "pending",
            PendingAction.action != approvals.AGENT_REQUEST,
        )
        .limit(1)
    )
    counts = await views.counts_of(ctx.session, [h.id for h in rows])
    return {
        "business": {
            "id": ctx.tenant,
            "name": ctx.biz.name,
            "city": ctx.biz.city,
            "verified_phone": ctx.biz.verified_phone,
        },
        "hires": [views.hire_out(h, counts[h.id]).model_dump(mode="json") for h in rows],
        "has_pending_approvals": pending is not None,
    }


@router.post("/hires", status_code=status.HTTP_201_CREATED)
async def create_hire(body: schemas.HireCreate, ctx: InternalCtx, _: Agent) -> schemas.IntakeOut:
    return await hires.create(ctx, body)


@router.post("/hires/{hire_id}/intake")
async def hire_intake(
    hire_id: str, body: schemas.IntakeAnswer, ctx: InternalCtx, _: Agent
) -> schemas.IntakeOut:
    return await hires.answer_intake(ctx, await hires.load(ctx, hire_id), body.answer)


@router.get("/hires/{hire_id}")
async def get_hire(hire_id: str, ctx: InternalCtx, _: Agent) -> schemas.HireOut:
    hire = await hires.load(ctx, hire_id)
    return views.hire_out(hire, await views.hire_counts(ctx.session, hire.id), with_intake=True)


@router.get("/hires/{hire_id}/ad")
async def get_ad(hire_id: str, ctx: InternalCtx, _: Agent) -> schemas.AdOut:
    hire = await hires.load(ctx, hire_id)
    return await ads.ad_out(ctx, hire, await ads.current(ctx, hire))


@router.post("/hires/{hire_id}/{action}")
async def hire_action(hire_id: str, action: str, ctx: InternalCtx, _: Agent) -> schemas.HireOut:
    hire = await hires.load(ctx, hire_id)
    match action:
        case "pause":
            await hires.set_paused(ctx, hire, True)
        case "resume":
            await hires.set_paused(ctx, hire, False)
        case "stop-collecting":
            await hires.stop_collecting(ctx, hire)
        case "cancel":
            await hires.cancel(ctx, hire)
        case "propose-slots":
            await interviews.propose(ctx, hire, schemas.ProposeIn())
        case _:
            raise Problem(404, "not-found")
    return views.hire_out(hire, await views.hire_counts(ctx.session, hire.id))


@router.put("/settings/availability")
async def put_availability(
    body: schemas.AvailabilityIn, ctx: InternalCtx, _: Agent
) -> schemas.AvailabilityOut:
    return await config.put_availability(ctx, body)


@router.get("/approvals")
async def list_approvals(ctx: InternalCtx, _: Agent) -> list[schemas.ApprovalOut]:
    return await activity.approvals_listing(ctx)


@router.post("/approvals/{approval_id}/decision")
async def decide_approval(
    approval_id: str, body: schemas.ApprovalDecisionIn, ctx: InternalCtx, _: Chat
) -> schemas.ApprovalDecisionOut:
    pa = await get_or_404(ctx.session, PendingAction, approval_id, label="approval")
    await approvals.decide(ctx, pa, body.decision, body.payload)
    return schemas.ApprovalDecisionOut(
        id=pa.id, status=pa.status, executed=pa.executed_at is not None
    )


@router.post("/candidates/{candidate_id}/decisions")
async def decide_candidate(
    candidate_id: str, body: schemas.DecisionIn, ctx: InternalCtx, _: Agent
) -> schemas.DecisionOut:
    return await shortlists.decide(ctx, await candidates.load(ctx, candidate_id), body)


@router.get("/hires/{hire_id}/find-candidate")
async def find_candidate(
    hire_id: str, ctx: InternalCtx, _: Agent, name: Annotated[str, Query(min_length=1)]
) -> list[dict[str, Any]]:
    said = matches(Candidate.search_text, name)
    if said is None:
        return []
    rows = (
        await ctx.session.scalars(select(Candidate).where(Candidate.hire_id == hire_id, said))
    ).all()
    return [{"id": c.id, "display_name": c.display_name, "status": c.status} for c in rows]


@router.post("/shortlist-items/{item_id}/choice")
async def choose(
    item_id: str, body: schemas.ChoiceIn, ctx: InternalCtx, _: Chat
) -> schemas.ChoiceOut:
    return await shortlists.choose(
        ctx, await shortlists.load_item(ctx, item_id), body.choice, body.note
    )


@router.post("/candidate-questions/{question_id}/answer")
async def answer_question(
    question_id: str, body: schemas.CandidateQuestionAnswer, ctx: InternalCtx, _: Chat
) -> dict[str, str]:
    question = await ads.answer_question(ctx, await ads.load_question(ctx, question_id), body)
    return {"status": question.status}


@router.post("/handoffs/{handoff_id}/answer")
async def answer_handoff(
    handoff_id: str, body: ReplyIn, ctx: InternalCtx, _: Chat
) -> dict[str, str]:
    item = await get_or_404(ctx.session, Handoff, handoff_id, label="handoff")
    await candidates.answer_handoff(ctx, item, body.text)
    return {"status": item.status}


@router.post("/interviews/{interview_id}/candidate/{action}")
async def candidate_interview(
    interview_id: str, action: str, ctx: InternalCtx, _: Agent, slot: int = 0
) -> dict[str, Any]:
    interview = await interviews.load(ctx, interview_id)
    match action:
        case "pick":
            await interviews.pick(ctx, interview, slot)
        case "confirm":
            await interviews.confirm(ctx, interview)
        case "reschedule":
            await interviews.reschedule_by_candidate(ctx, interview)
        case "cancel":
            await interviews.cancel_by_candidate(ctx, interview)
        case _:
            raise Problem(404, "not-found")
    return {
        "status": interview.status,
        "starts_at": interview.starts_at.isoformat() if interview.starts_at else None,
    }


@router.post("/interviews/{interview_id}/outcome")
async def interview_outcome(
    interview_id: str, body: schemas.OutcomeIn, ctx: InternalCtx, _: Chat
) -> dict[str, str]:
    interview = await interviews.outcome(ctx, await interviews.load(ctx, interview_id), body)
    return {"status": interview.status}


@router.post("/publications/{publication_id}/posted")
async def publication_posted(publication_id: str, ctx: InternalCtx, _: Chat) -> dict[str, str]:
    pub = await hires.mark_posted(ctx, publication_id)
    return {"status": pub.status}


@router.post("/feedback", status_code=status.HTTP_201_CREATED)
async def feedback(body: SurveyIn, ctx: InternalCtx, _: Chat) -> dict[str, str]:
    ctx.session.add(
        Feedback(
            id=new_id("fb"),
            tenant_id=ctx.tenant,
            kind="owner_one_question",
            hire_id=body.hire_id,
            score=body.score,
            anonymous=False,
        )
    )
    return {"status": "thanks"}


@router.get("/outbound-queue")
async def outbound_queue(
    ctx: InternalCtx, _: Agent, limit: Annotated[int, Query(ge=1, le=500)] = 100
) -> list[dict[str, Any]]:
    await set_tenant(ctx.session, SYSTEM_TENANT)
    rows = (
        await ctx.session.scalars(
            select(OutboundMessage)
            .where(
                OutboundMessage.status == "queued",
                OutboundMessage.created_at < ctx.now - timedelta(seconds=60),
                or_(OutboundMessage.not_before.is_(None), OutboundMessage.not_before <= ctx.now),
            )
            .order_by(OutboundMessage.urgent.desc(), OutboundMessage.created_at)
            .limit(limit)
        )
    ).all()
    return [
        {"id": m.id, "business_id": m.tenant_id, "recipient": m.recipient, "urgent": m.urgent}
        for m in rows
    ]


@router.get("/outbound/{message_id}")
async def outbound(message_id: str, ctx: InternalCtx, _: Agent) -> dict[str, Any]:
    await set_tenant(ctx.session, SYSTEM_TENANT)
    message = await get_or_404(ctx.session, OutboundMessage, message_id, label="message")
    await set_tenant(ctx.session, message.tenant_id)
    target: dict[str, Any] = {}
    if message.recipient == "candidate" and message.candidate_id:
        candidate = await ctx.session.get(Candidate, message.candidate_id)
        if candidate is not None:
            target = {
                "candidate_id": candidate.id,
                "channel": candidate.channel,
                "conversation": candidate.conversation_ref,
                "chat_ref": candidate.channel_identity_ref,
                "phone": candidate.phone_e164
                if message.sms_fallback or candidate.channel == "sms"
                else None,
                "unsubscribed": candidate.unsubscribed,
            }
    else:
        members = (
            await ctx.session.scalars(
                select(BusinessMember).where(
                    BusinessMember.business_id == message.tenant_id,
                    BusinessMember.status == "active",
                )
            )
        ).all()
        recipients = []
        for m in members:
            if m.resana_user_id is None:
                continue
            if m.role == MemberRole.VIEWER and message.kind not in VIEWER_KINDS:
                continue
            chats = (
                await ctx.session.scalars(
                    select(ChannelLink).where(ChannelLink.resana_user_id == m.resana_user_id)
                )
            ).all()
            recipients.append(
                {
                    "user_id": m.resana_user_id,
                    "role": m.role,
                    "preferred_channel": m.preferred_channel,
                    "quiet_start": m.quiet_start,
                    "quiet_end": m.quiet_end,
                    "chats": [{"platform": c.platform, "chat_ref": c.chat_ref} for c in chats],
                }
            )
        target = {"business_id": message.tenant_id, "recipients": recipients}
    return {
        "id": message.id,
        "business_id": message.tenant_id,
        "hire_id": message.hire_id,
        "recipient": message.recipient,
        "kind": message.kind,
        "text": message.text,
        "buttons": message.buttons,
        "urgent": message.urgent,
        "status": message.status,
        "target": target,
    }


@router.post("/outbound/{message_id}/result")
async def outbound_result(
    message_id: str, body: OutboundResult, ctx: InternalCtx, _: Agent
) -> dict[str, str]:
    await set_tenant(ctx.session, SYSTEM_TENANT)
    message = await get_or_404(ctx.session, OutboundMessage, message_id, label="message")
    await set_tenant(ctx.session, message.tenant_id)
    if message.status == "sent":
        return {"status": message.status}
    if body.status == "deferred":
        message.not_before = body.not_before
        return {"status": message.status}
    message.status = body.status
    message.channel = body.channel or message.channel
    message.error = body.error
    if body.status == "sent":
        message.sent_at = ctx.now
        if (
            message.recipient == "candidate"
            and message.candidate_id
            and message.kind not in {"sms_link"}
        ):
            candidate = await ctx.session.get(Candidate, message.candidate_id)
            if candidate is not None:
                ctx.business = await ctx.session.get(Business, message.tenant_id)
                await candidates.record_message(ctx, candidate, "out", message.text)
    return {"status": message.status}


@router.post("/companion/run")
async def run_companion(ctx: InternalCtx, _: Sourcing) -> dict[str, int]:
    """Hand the business's board ads to its paired browser now (after a publish, a removal or
    the end of a hire), instead of waiting for the next sweep."""
    if ctx.business is None:
        raise Problem(422, "validation-error", "X-Niroo-Business is required")
    return {"moved": await companion.sweep(ctx)}


@router.post("/sweeps/run")
async def run_sweeps(ctx: InternalCtx, _: Agent) -> dict[str, int]:
    await set_tenant(ctx.session, SYSTEM_TENANT)
    return await sweeps.run_all(ctx)


async def _publication_out(ctx: Ctx, pub: Publication) -> dict[str, Any]:
    connection: OwnChannel | None = None
    if pub.channel.startswith("own_"):
        connection = await ctx.session.scalar(
            select(OwnChannel).where(
                OwnChannel.business_id == pub.tenant_id,
                OwnChannel.platform == pub.channel.removeprefix("own_"),
                OwnChannel.status == "active",
            )
        )
    ad = await hires.live_ad(ctx, pub.hire_id)
    apply_url = hires.public_url(ctx, pub.tracking_code) if pub.tracking_code else None
    text = ""
    if ad is not None:
        variant = ad.variants.get("channel", {})
        text = f"{variant.get('title', '')}\n{variant.get('body', '')}".strip()
        primary = await hires.primary_link(ctx, await hires.load(ctx, pub.hire_id))
        if apply_url:
            text = text.replace(hires.public_url(ctx, primary.code), apply_url)
    owner = await ctx.session.get(Business, pub.tenant_id)
    return {
        "id": pub.id,
        "business_id": pub.tenant_id,
        "core_org": (owner.resana_org_id if owner else None) or pub.tenant_id,
        "hire_id": pub.hire_id,
        "channel": pub.channel,
        "mode": pub.mode,
        "status": pub.status,
        "url": pub.url,
        "external_ref": pub.external_ref,
        "tracking_code": pub.tracking_code,
        "apply_url": apply_url,
        "connection_id": connection.connection_id if connection else None,
        "handle": connection.handle if connection else None,
        "text": text,
    }


@router.get("/publications/{publication_id}")
async def get_publication(publication_id: str, ctx: InternalCtx, _: Sourcing) -> dict[str, Any]:
    pub = await get_or_404(ctx.session, Publication, publication_id, label="publication")
    return await _publication_out(ctx, pub)


@router.get("/hires/{hire_id}/publications")
async def hire_publications(hire_id: str, ctx: InternalCtx, _: Sourcing) -> list[dict[str, Any]]:
    rows = (
        await ctx.session.scalars(select(Publication).where(Publication.hire_id == hire_id))
    ).all()
    return [await _publication_out(ctx, pub) for pub in rows]


@router.patch("/publications/{publication_id}")
async def patch_publication(
    publication_id: str, body: PublicationPatch, ctx: InternalCtx, _: Sourcing
) -> dict[str, str]:
    pub = await get_or_404(ctx.session, Publication, publication_id, label="publication")
    pub.status = body.status
    pub.url = body.url or pub.url
    pub.external_ref = body.external_ref or pub.external_ref
    pub.error = body.error
    if body.status == "published":
        pub.posted_at = ctx.now
    if body.status == "removed":
        pub.removed_at = ctx.now
    if body.status == "failed" and ctx.business is not None:
        await messaging.to_owner(
            ctx,
            kind="publish_failed",
            text=f"Publishing on {approvals.channel_label(pub.channel)} failed: {body.error or 'unknown error'}",
            hire_id=pub.hire_id,
            urgent=True,
        )
    return {"status": pub.status}


@router.get("/hires/{hire_id}/needs")
async def hire_needs(hire_id: str, ctx: InternalCtx, _: Sourcing) -> dict[str, Any]:
    hire = await hires.load(ctx, hire_id)
    return {"needs": HireNeeds.from_dict(hire.needs).to_dict(), "role_title": hire.role_title}


@router.get("/sessions/{candidate_id}")
async def session_state(candidate_id: str, ctx: InternalCtx, _: Agent) -> dict[str, Any]:
    session = await ctx.session.scalar(
        select(ScreeningSession).where(ScreeningSession.candidate_id == candidate_id)
    )
    if session is None:
        raise Problem(404, "not-found")
    return {"state": session.state, "step": session.step}


@router.get("/shortlist-items/{item_id}")
async def shortlist_item(item_id: str, ctx: InternalCtx, _: Agent) -> dict[str, Any]:
    item = await get_or_404(ctx.session, ShortlistItem, item_id, label="shortlist item")
    return {
        "id": item.id,
        "hire_id": item.hire_id,
        "candidate_id": item.candidate_id,
        "owner_choice": item.owner_choice,
    }
