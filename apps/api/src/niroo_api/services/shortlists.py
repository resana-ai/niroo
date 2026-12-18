from datetime import timedelta

from sqlalchemy import func, select

from niroo_api import schemas
from niroo_api.models import (
    Assessment,
    Candidate,
    Decision,
    HireProject,
    Interview,
    PendingAction,
    ScreeningSession,
    Shortlist,
    ShortlistItem,
)
from niroo_api.services import approvals, candidates, hire_records, hires, messaging, talent, views
from niroo_api.services.context import Ctx, get_or_404
from niroo_api.services.search import matches
from niroo_common.ids import new_id
from niroo_common.problems import Problem
from niroo_domain import PLAYBOOK_VERSION, assessment
from niroo_domain.assessment import Band, Screened
from niroo_domain.autonomy import Power
from niroo_domain.intake import HireNeeds
from niroo_domain.states import CandidateStatus, HireState

POOL_STATUSES = ("screened", "shortlisted", "interview_scheduled", "interviewed")


def _assessment_from_row(row: Assessment) -> assessment.Assessment:
    criteria = [
        assessment.CriterionResult(
            criterion=c["criterion"],
            question_key=c["question_key"],
            verdict=assessment.Verdict(c["verdict"]),
            weight=int(c["weight"]),
            reason=c.get("reason"),
            concern=c.get("concern"),
            evidence=c.get("evidence", ""),
        )
        for c in row.criteria
    ]
    return assessment.Assessment(
        criteria, row.match_score, Band(row.band), row.model_version, row.prompt_version
    )


async def pool(ctx: Ctx, hire: HireProject) -> list[Screened]:
    rows = (
        await ctx.session.execute(
            select(Candidate, Assessment)
            .join(Assessment, Assessment.candidate_id == Candidate.id)
            .where(Candidate.hire_id == hire.id, Candidate.status.in_(POOL_STATUSES))
            .order_by(Assessment.created_at)
        )
    ).all()
    latest: dict[str, Screened] = {}
    for cand, asm in rows:
        latest[cand.id] = Screened(
            cand.id,
            cand.display_name or views.DEFAULT_NAME,
            _assessment_from_row(asm),
            cand.completed_at or cand.created_at,
        )
    return list(latest.values())


async def _skill_label(ctx: Ctx, hire: HireProject) -> str | None:
    needs = HireNeeds.from_dict(hire.needs)
    ad = await hires.live_ad(ctx, hire.id)
    if ad is None or not needs.skill_key or not needs.skill_requirement:
        return None
    asked = any(q["criterion"] == f"skill:{needs.skill_key}" for q in ad.screening_questions)
    return needs.skill_requirement if asked else None


async def build(
    ctx: Ctx,
    hire: HireProject,
    *,
    incremental: bool = False,
    announce: bool = True,
    only: frozenset[str] | None = None,
) -> Shortlist:
    if hire.state in {HireState.COMPLETED, HireState.CANCELLED} or hires.drafting(hire):
        raise Problem(409, "hire-not-active", state=hire.state)
    screened = await pool(ctx, hire)
    abandoned = await ctx.session.scalar(
        select(func.count())
        .select_from(ScreeningSession)
        .join(Candidate, Candidate.id == ScreeningSession.candidate_id)
        .where(Candidate.hire_id == hire.id, ScreeningSession.state == "abandoned")
    )
    previous = await latest(ctx, hire.id)
    choices: dict[str, ShortlistItem] = {}
    if previous is not None:
        for item in (
            await ctx.session.scalars(
                select(ShortlistItem).where(ShortlistItem.shortlist_id == previous.id)
            )
        ).all():
            choices[item.candidate_id] = item
    result = assessment.build_shortlist(
        screened,
        size=hire.shortlist_size,
        abandoned=int(abandoned or 0),
        skill_label=await _skill_label(ctx, hire),
    )
    sl = Shortlist(
        id=new_id("sl"),
        tenant_id=ctx.tenant,
        hire_id=hire.id,
        generated_at=ctx.now,
        screened_count=len(screened),
        rest_summary=result.rest_summary,
        insufficient=result.insufficient,
        suggestions=result.suggestions,
        incremental=incremental,
        playbook_version=PLAYBOOK_VERSION,
    )
    ctx.session.add(sl)
    await ctx.session.flush()
    for entry in result.items:
        old = choices.get(entry.candidate_id)
        ctx.session.add(
            ShortlistItem(
                id=new_id("sli"),
                tenant_id=ctx.tenant,
                shortlist_id=sl.id,
                hire_id=hire.id,
                candidate_id=entry.candidate_id,
                rank=entry.rank,
                reasons=entry.reasons,
                concerns=entry.concerns,
                band=entry.band,
                owner_choice=old.owner_choice if old else None,
                choice_at=old.choice_at if old else None,
                choice_by=old.choice_by if old else None,
                note=old.note if old else None,
            )
        )
        cand = await ctx.session.get(Candidate, entry.candidate_id)
        if cand is not None and cand.status == CandidateStatus.SCREENED:
            await candidates.set_status(ctx, cand, CandidateStatus.SHORTLISTED, actor_type="agent")
    await ctx.session.flush()
    if hire.state in {HireState.COLLECTING, HireState.SCREENING}:
        if hire.state == HireState.COLLECTING:
            hires.transition(hire, HireState.SCREENING)
        hires.transition(hire, HireState.SHORTLIST_READY)
    hire.shortlist_at = hire.shortlist_at or ctx.now
    ctx.emit(
        "niroo.shortlist.ready",
        hire.id,
        {
            "hire_id": hire.id,
            "shortlist_id": sl.id,
            "screened_count": sl.screened_count,
            "items_count": len(result.items),
            "approval_request_id": None,
            "incremental": incremental,
        },
    )
    await ctx.log(
        "shortlist_built",
        f"Shortlist ready with {views.plural(len(result.items), 'person', 'people')}",
        hire_id=hire.id,
    )
    if announce:
        await _announce(ctx, hire, sl, result, incremental=incremental, only=only)
    return sl


async def incremental_card(ctx: Ctx, hire: HireProject) -> Shortlist | None:
    previous = await latest(ctx, hire.id)
    if previous is None:
        return None
    shown = frozenset(
        await ctx.session.scalars(
            select(ShortlistItem.candidate_id).where(ShortlistItem.hire_id == hire.id)
        )
    )
    fresh = assessment.incremental(
        await pool(ctx, hire), already=shown, since=previous.generated_at
    )
    if not fresh:
        return None
    return await build(ctx, hire, incremental=True, only=frozenset(s.candidate_id for s in fresh))


async def monthly(ctx: Ctx, hire: HireProject) -> Shortlist | None:
    previous = await latest(ctx, hire.id)
    shown = frozenset(
        await ctx.session.scalars(
            select(ShortlistItem.candidate_id).where(ShortlistItem.hire_id == hire.id)
        )
    )
    since = previous.generated_at if previous else (hire.published_at or hire.created_at)
    if not assessment.arrivals(await pool(ctx, hire), already=shown, since=since):
        return None
    return await build(ctx, hire)


async def _announce(
    ctx: Ctx,
    hire: HireProject,
    sl: Shortlist,
    result: assessment.ShortlistResult,
    *,
    incremental: bool,
    only: frozenset[str] | None = None,
) -> None:
    items = [
        item
        for item in (
            await ctx.session.scalars(
                select(ShortlistItem)
                .where(ShortlistItem.shortlist_id == sl.id)
                .order_by(ShortlistItem.rank)
            )
        ).all()
        if only is None or item.candidate_id in only
    ]
    if only is not None and not items:
        return
    head = (
        f"Your shortlist for “{hire.role_title}” is ready: {views.plural(len(items), 'person', 'people')} from {views.plural(sl.screened_count, 'finished chat')}."
        if not incremental
        else f"“{hire.role_title}”: {views.plural(len(items), 'new strong candidate')}."
    )
    lines = [head]
    names = {e.candidate_id: e.display_name for e in result.items}
    for item in items:
        reasons = "; ".join(r["text"] for r in item.reasons[:2])
        lines.append(f"{item.rank}. {names.get(item.candidate_id, '')} — {reasons}")
        if item.concerns:
            lines.append(f"   Concern: {item.concerns[0]}")
    if result.rest_summary:
        lines.append(result.rest_summary)
    if result.insufficient and result.suggestions:
        lines.append("Suggestions: " + "; ".join(result.suggestions))
    buttons = [
        [
            {
                "text": f"{item.rank}. {names.get(item.candidate_id, '')} · Interview",
                "data": f"sl:{item.id}:interview",
            },
            {"text": "Later", "data": f"sl:{item.id}:later"},
            {"text": "No", "data": f"sl:{item.id}:no"},
        ]
        for item in items
    ]
    buttons.append(
        [{"text": "Full profiles", "url": f"{ctx.rt.settings.web_url}/hires/{hire.id}/shortlist"}]
    )
    await messaging.to_owner(
        ctx,
        kind="shortlist_ready",
        text="\n".join(lines),
        hire_id=hire.id,
        buttons=buttons,
        extra={"shortlist_id": sl.id},
    )


async def latest(ctx: Ctx, hire_id: str) -> Shortlist | None:
    row: Shortlist | None = await ctx.session.scalar(
        select(Shortlist)
        .where(Shortlist.hire_id == hire_id)
        .order_by(Shortlist.generated_at.desc())
        .limit(1)
    )
    return row


async def view(ctx: Ctx, hire: HireProject) -> schemas.ShortlistOut:
    sl = await latest(ctx, hire.id)
    if sl is None:
        completed = await ctx.session.scalar(
            select(func.count())
            .select_from(Candidate)
            .where(Candidate.hire_id == hire.id, Candidate.completed_at.is_not(None))
        )
        ready_at = (
            hire.published_at + timedelta(hours=assessment.QUORUM_HOURS)
            if hire.published_at
            else None
        )
        return schemas.ShortlistOut(
            shortlist_id=None,
            generated_at=None,
            screened_count=int(completed or 0),
            items=[],
            rest_summary="",
            ready_at=ready_at,
        )
    rows = (
        await ctx.session.execute(
            select(ShortlistItem, Candidate.display_name)
            .join(Candidate, Candidate.id == ShortlistItem.candidate_id)
            .where(ShortlistItem.shortlist_id == sl.id)
            .order_by(ShortlistItem.rank)
        )
    ).all()
    return schemas.ShortlistOut(
        shortlist_id=sl.id,
        generated_at=sl.generated_at,
        screened_count=sl.screened_count,
        items=[
            schemas.ShortlistItemOut(
                shortlist_item_id=item.id,
                candidate_id=item.candidate_id,
                display_name=name or views.DEFAULT_NAME,
                rank=item.rank,
                band=item.band,
                reasons=[schemas.ShortlistReason(**r) for r in item.reasons],
                concerns=item.concerns,
                owner_choice=item.owner_choice,
            )
            for item, name in rows
        ],
        rest_summary=sl.rest_summary,
        insufficient=sl.insufficient,
        suggestions=sl.suggestions,
    )


async def choose(ctx: Ctx, item: ShortlistItem, choice: str, note: str | None) -> schemas.ChoiceOut:
    ctx.require_power(None)
    hire = await hires.load(ctx, item.hire_id)
    hires.ensure_active(hire)
    candidate = await candidates.load(ctx, item.candidate_id)
    if candidate.status in {"hired", "rejected", "withdrawn"}:
        raise Problem(
            409, "invalid-state-transition", "candidate is closed", current_status=candidate.status
        )
    before = item.owner_choice
    item.owner_choice = choice
    item.choice_at = ctx.now
    item.choice_by = ctx.actor.id
    if note:
        item.note = note
    label = {"interview": "interview", "later": "later", "no": "no (rejection suggested)"}[choice]
    await ctx.log(
        "shortlist_choice",
        f"Choice for {candidate.display_name}: {label}",
        hire_id=hire.id,
        undo={"type": "shortlist_choice", "item_id": item.id, "previous": before},
    )
    next_actions: list[schemas.NextAction] = []
    if choice == "interview":
        next_actions.append(schemas.NextAction(kind="propose_slots", status="available"))
    elif choice == "no":
        next_actions.append(schemas.NextAction(kind="rejection_proposed", status="no_message_sent"))
    return schemas.ChoiceOut(shortlist_item_id=item.id, choice=choice, next_actions=next_actions)


async def load_item(ctx: Ctx, item_id: str) -> ShortlistItem:
    item = await get_or_404(ctx.session, ShortlistItem, item_id, label="shortlist item")
    return item


def _preview_url(ctx: Ctx, hire_id: str) -> str:
    return f"{ctx.rt.settings.web_url}/hires/{hire_id}/candidates?view=reject-preview"


async def decide(ctx: Ctx, candidate: Candidate, body: schemas.DecisionIn) -> schemas.DecisionOut:
    hire = await hires.load(ctx, candidate.hire_id)
    if body.type in {"hire", "reject"} and not ctx.actor.human:
        draft_id = await approvals.save_requires_human_draft(
            ctx,
            action="hire" if body.type == "hire" else "reject_batch",
            hire_id=hire.id,
            summary=f"Agent suggestion: {'hire' if body.type == 'hire' else 'reject'} {candidate.display_name}",
            payload={
                "candidate_id": candidate.id,
                "type": body.type,
                "confirm_url": f"{ctx.rt.settings.web_url}/candidates/{candidate.id}",
            },
        )
        raise Problem(
            403,
            "requires-human",
            "Hires and final rejections can't be recorded by an assistant; the owner now has an approval card for it.",
            draft_id=draft_id,
        )
    ctx.require_power(Power.DECIDE if body.type in {"hire", "reject"} else None)
    if hire.state in {HireState.COMPLETED, HireState.CANCELLED}:
        raise Problem(409, "hire-not-active", state=hire.state)
    from_status = candidate.status
    if body.type == "hire":
        await _hire(ctx, hire, candidate)
    elif body.type == "reject":
        await _reject(ctx, hire, candidate)
    else:
        if candidate.status != CandidateStatus.SCREENED:
            raise Problem(
                409,
                "invalid-state-transition",
                "advance moves a screened candidate to the shortlist",
                current_status=candidate.status,
            )
        await candidates.set_status(ctx, candidate, CandidateStatus.SHORTLISTED)
    decision = Decision(
        id=new_id("dec"),
        tenant_id=ctx.tenant,
        hire_id=hire.id,
        candidate_id=candidate.id,
        type=body.type,
        from_status=from_status,
        decided_by=ctx.actor.id,
        decided_by_name=ctx.actor.name,
        decided_at=ctx.now,
        start_date=body.start_date,
        note=body.note,
    )
    ctx.session.add(decision)
    await ctx.session.flush()
    verb = {"hire": "hired", "reject": "rejected", "advance": "added to the shortlist"}[body.type]
    await ctx.log(
        f"decision_{body.type}",
        f"{candidate.display_name}: {verb}",
        hire_id=hire.id,
        undo={"type": "decision", "decision_id": decision.id} if body.type == "advance" else None,
    )
    pending = await candidates.pending_reject_count(ctx, hire.id)
    nxt = (
        schemas.DecisionNext(
            kind="confirm_rejections", pending_count=pending, preview_url=_preview_url(ctx, hire.id)
        )
        if body.type == "hire" and pending
        else None
    )
    return schemas.DecisionOut(
        decision_id=decision.id,
        candidate_status=candidate.status,
        hire_state=hire.state,
        next=nxt,
    )


async def _hire(ctx: Ctx, hire: HireProject, candidate: Candidate) -> None:
    if candidate.status in {CandidateStatus.SHORTLISTED, CandidateStatus.INTERVIEW_SCHEDULED}:
        booked = await ctx.session.scalar(
            select(Interview)
            .where(
                Interview.candidate_id == candidate.id,
                Interview.status.in_(["scheduled", "confirmed"]),
            )
            .order_by(Interview.starts_at.desc())
            .limit(1)
        )
        if booked is None:
            raise Problem(
                409,
                "invalid-state-transition",
                "Record the interview first",
                current_status=candidate.status,
            )
        booked.status = "completed"
        await candidates.set_status(ctx, candidate, CandidateStatus.INTERVIEWED)
    if candidate.status != CandidateStatus.INTERVIEWED:
        raise Problem(
            409,
            "invalid-state-transition",
            "only interviewed candidates can be hired",
            current_status=candidate.status,
        )
    if hire.hired_count >= hire.headcount and not hire.always_on:
        raise Problem(409, "invalid-state-transition", "headcount already filled")
    await candidates.set_status(ctx, candidate, CandidateStatus.HIRED)
    hire.hired_count += 1
    hire.version += 1
    if hire.state in {HireState.SHORTLIST_READY, HireState.INTERVIEWING}:
        hires.transition(hire, HireState.DECIDING)
    text = await messaging.render(ctx, "hired", candidate, hire)
    asks = hire_records.offerable(ctx, candidate)
    await messaging.to_candidate(
        ctx,
        candidate,
        kind="hired",
        text="\n\n".join([text, hire_records.question(ctx.biz.name)]) if asks else text,
        buttons=hire_records.buttons(candidate.id) if asks else None,
        urgent=True,
        sms_fallback=True,
    )


async def _reject(ctx: Ctx, hire: HireProject, candidate: Candidate) -> None:
    await candidates.set_status(ctx, candidate, CandidateStatus.REJECTED)
    for interview in (
        await ctx.session.scalars(
            select(Interview).where(
                Interview.candidate_id == candidate.id,
                Interview.status.in_(["proposed", "scheduled", "confirmed"]),
            )
        )
    ).all():
        interview.status = "cancelled"
    await messaging.to_candidate(
        ctx,
        candidate,
        kind="reject",
        text=await messaging.render(ctx, "reject", candidate, hire),
        sms_fallback=True,
    )
    await talent.offer(ctx, candidate)


async def undo(ctx: Ctx, decision: Decision) -> Decision:
    if decision.type != "advance":
        raise Problem(409, "invalid-state-transition", "only advance can be undone")
    if decision.decided_by != ctx.actor.id:
        raise Problem(403, "forbidden", "only the decision maker can undo")
    if decision.undone_at is not None or decision.decided_at + timedelta(minutes=10) < ctx.now:
        raise Problem(409, "invalid-state-transition", "undo window passed")
    candidate = await candidates.load(ctx, decision.candidate_id or "")
    if candidate.status == CandidateStatus.SHORTLISTED:
        candidate.status = decision.from_status
        candidate.version += 1
    decision.undone_at = ctx.now
    await ctx.log(
        "decision_undone", f"Decision for {candidate.display_name} undone", hire_id=decision.hire_id
    )
    return decision


async def rejection_candidates(ctx: Ctx, hire: HireProject) -> list[Candidate]:
    rows = (
        await ctx.session.scalars(
            select(Candidate)
            .where(
                Candidate.hire_id == hire.id,
                Candidate.status.in_(
                    ["screened", "shortlisted", "interview_scheduled", "interviewed"]
                ),
            )
            .order_by(Candidate.created_at)
        )
    ).all()
    return list(rows)


async def preview(ctx: Ctx, hire: HireProject) -> schemas.RejectionPreviewOut:
    ctx.require_power(Power.DECIDE)
    items = [
        schemas.RejectionPreviewItem(
            candidate_id=c.id,
            display_name=c.display_name or views.DEFAULT_NAME,
            status=c.status,
            message=await messaging.render(ctx, "reject", c, hire),
        )
        for c in await rejection_candidates(ctx, hire)
    ]
    return schemas.RejectionPreviewOut(items=items, count=len(items))


async def confirm_rejections(
    ctx: Ctx, hire: HireProject, candidate_ids: list[str]
) -> schemas.RejectionConfirmOut:
    if not ctx.actor.human:
        draft_id = await approvals.save_requires_human_draft(
            ctx,
            action="reject_batch",
            hire_id=hire.id,
            summary="Agent suggestion: final rejections for a group",
            payload={"candidate_ids": candidate_ids},
        )
        raise Problem(
            403,
            "requires-human",
            "Only the owner can confirm the rejection list.",
            draft_id=draft_id,
        )
    ctx.require_power(Power.DECIDE)
    if hire.state in {HireState.COMPLETED, HireState.CANCELLED}:
        raise Problem(409, "hire-not-active", state=hire.state)
    eligible = {c.id: c for c in await rejection_candidates(ctx, hire)}
    unknown = [cid for cid in candidate_ids if cid not in eligible]
    if unknown:
        raise Problem(
            422, "validation-error", "some candidates can't be rejected", candidate_ids=unknown
        )
    for cid in candidate_ids:
        candidate = eligible[cid]
        await _reject(ctx, hire, candidate)
        ctx.session.add(
            Decision(
                id=new_id("dec"),
                tenant_id=ctx.tenant,
                hire_id=hire.id,
                candidate_id=cid,
                type="reject",
                from_status=candidate.status,
                decided_by=ctx.actor.id,
                decided_by_name=ctx.actor.name,
                decided_at=ctx.now,
            )
        )
    await ctx.session.flush()
    await ctx.log(
        "rejections_confirmed",
        f"Final rejection list confirmed ({views.plural(len(candidate_ids), 'person', 'people')})",
        hire_id=hire.id,
    )
    outcome = None
    remaining = await candidates.pending_reject_count(ctx, hire.id)
    if (
        hire.hired_count >= 1
        and not hire.always_on
        and (hire.hired_count >= hire.headcount or remaining == 0)
    ):
        hires.transition(hire, HireState.COMPLETED)
        hire.paused_from = None
        await hires.close(ctx, hire, outcome="hired")
        outcome = "hired"
        await ctx.log("completed", f"“{hire.role_title}” closed with a hire", hire_id=hire.id)
    return schemas.RejectionConfirmOut(
        rejected=len(candidate_ids), hire_state=hire.state, outcome=outcome
    )


async def load_decision(ctx: Ctx, decision_id: str) -> Decision:
    decision = await get_or_404(ctx.session, Decision, decision_id, label="decision")
    return decision


@approvals.executor("hire")
async def _hire_approved(ctx: Ctx, pa: PendingAction) -> None:
    candidate_id = pa.payload.get("candidate_id")
    said = matches(Candidate.search_text, str(pa.payload.get("name") or ""))
    if not candidate_id and pa.hire_id and said is not None:
        found = (
            await ctx.session.scalars(
                select(Candidate.id).where(Candidate.hire_id == pa.hire_id, said).limit(2)
            )
        ).all()
        candidate_id = found[0] if len(found) == 1 else None
    if not candidate_id:
        raise Problem(
            409,
            "invalid-state-transition",
            "Open the candidate and record the hire there: the name does not point to one person.",
        )
    await decide(
        ctx, await candidates.load(ctx, str(candidate_id)), schemas.DecisionIn(type="hire")
    )


@approvals.executor("reject_batch")
async def _rejections_approved(ctx: Ctx, pa: PendingAction) -> None:
    if candidate_id := pa.payload.get("candidate_id"):
        candidate = await candidates.load(ctx, str(candidate_id))
        await decide(ctx, candidate, schemas.DecisionIn(type="reject"))
        return
    hire = await hires.load(ctx, str(pa.hire_id))
    await confirm_rejections(ctx, hire, [str(c) for c in pa.payload.get("candidate_ids") or []])
