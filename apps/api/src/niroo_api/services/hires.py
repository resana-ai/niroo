import asyncio
import json
import re
from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime, timedelta
from typing import Any

from pydantic import HttpUrl, ValidationError
from sqlalchemy import Select, and_, exists, func, or_, select

from niroo_api import schemas
from niroo_api.db import tenant_session
from niroo_api.models import (
    AbuseReport,
    BusinessMember,
    Candidate,
    HireProject,
    Interview,
    JobAd,
    OwnChannel,
    PendingAction,
    ProjectCredit,
    Publication,
    TrackingLink,
)
from niroo_api.services import approvals, companion, market, messaging, talent, views
from niroo_api.services.context import Ctx, check_if_match, get_or_404
from niroo_api.services.search import folded, matches
from niroo_common.ids import new_id, short_code
from niroo_common.integrations.llm import prompt
from niroo_common.problems import Problem
from niroo_common.telemetry import business_counter, get_logger
from niroo_domain import ad as ad_rules
from niroo_domain import bias, factsheet, intake, plans, screening
from niroo_domain.ad import AdOptions, Tone
from niroo_domain.autonomy import Power
from niroo_domain.intake import HireNeeds, IntakeState
from niroo_domain.states import (
    DRAFTING,
    OPEN,
    RUNNING,
    TERMINAL,
    HireState,
    InvalidTransition,
    hire_transition,
)
from niroo_domain.text import loose, parse_toman_amounts, search_key

log = get_logger("niroo.api.hires")
HIRES_STARTED = business_counter(
    "niroo_hires_started_total", "Hire projects approved and published"
)
HIRES_COMPLETED = business_counter(
    "niroo_hires_completed_total", "Hire projects completed", ("outcome",)
)


def transition(hire: HireProject, target: HireState) -> None:
    try:
        new = hire_transition(
            HireState(hire.state),
            target,
            paused_from=HireState(hire.paused_from) if hire.paused_from else None,
        )
    except InvalidTransition as exc:
        raise Problem(409, "invalid-state-transition", f"{exc.current} -> {exc.target}") from exc
    hire.state = new.value
    hire.version += 1


def ensure_active(hire: HireProject) -> None:
    if hire.state in {s.value for s in TERMINAL} or hire.state == HireState.PAUSED:
        raise Problem(409, "hire-not-active", state=hire.state)


CLOSED_STATES = [s.value for s in TERMINAL]
OPEN_STATES = [s.value for s in OPEN]


def eligible_managers(ctx: Ctx) -> Select[BusinessMember]:
    return select(BusinessMember).where(
        BusinessMember.tenant_id == ctx.tenant,
        BusinessMember.business_id == ctx.tenant,
        BusinessMember.status == "active",
        BusinessMember.resana_user_id.is_not(None),
        func.trim(BusinessMember.display_name) != "",
        or_(
            BusinessMember.role == "owner",
            and_(BusinessMember.role == "delegate", BusinessMember.powers.contains(["project"])),
        ),
    )


async def managers(
    ctx: Ctx,
    rows: Sequence[HireProject],
) -> dict[str, schemas.ProjectManager]:
    ids = {row.manager_member_id for row in rows if row.manager_member_id}
    if not ids:
        return {}
    members = await ctx.session.scalars(eligible_managers(ctx).where(BusinessMember.id.in_(ids)))
    return {m.id: schemas.ProjectManager(id=m.id, name=m.display_name) for m in members}


async def set_manager(
    ctx: Ctx, hire: HireProject, body: schemas.HirePatch, if_match: str | None
) -> None:
    if not ctx.actor.human:
        raise Problem(403, "forbidden")
    ctx.require_owner()
    if body.model_fields_set != {"manager_member_id"}:
        raise Problem(422, "validation-error", "Assign a project manager separately")
    # Serialize assignments with permission changes. An assignment never grants access.
    member_id = body.manager_member_id
    if member_id is not None:
        member = await ctx.session.scalar(
            eligible_managers(ctx).where(BusinessMember.id == member_id).with_for_update()
        )
        if member is None:
            raise Problem(404, "not-found", "No eligible project manager")
    await ctx.session.refresh(hire, with_for_update=True)
    check_if_match(if_match, hire.version)
    if hire.state in CLOSED_STATES:
        raise Problem(409, "hire-not-active")
    if member_id != hire.manager_member_id:
        hire.manager_member_id = member_id
        hire.version += 1
        await ctx.log(
            "project_manager",
            "Project manager assigned" if member_id else "Project manager cleared",
            hire_id=hire.id,
        )


def _found(ctx: Ctx, asked: schemas.HireFilter) -> Select[Any]:
    """The projects a filter asks for, over the whole stock of the business."""
    city = HireProject.needs["city"].astext
    stmt = select(HireProject).where(HireProject.business_id == ctx.tenant)
    match asked.state:
        case "all":
            pass
        case "open":
            stmt = stmt.where(HireProject.state.in_(OPEN_STATES))
        case "closed":
            stmt = stmt.where(HireProject.state.in_(CLOSED_STATES))
        case "active" | None:
            stmt = stmt.where(
                HireProject.state.in_([s for s in OPEN_STATES if s != HireState.PAUSED])
            )
        case state:
            stmt = stmt.where(HireProject.state == state)
    if asked.stage:
        stmt = stmt.where(HireProject.state == asked.stage)
    if asked.city:
        stmt = stmt.where(folded(city) == search_key(asked.city))
    if asked.q:
        managers = eligible_managers(ctx).subquery()
        stmt = stmt.outerjoin(managers, HireProject.manager_member_id == managers.c.id)
        text = func.concat_ws(
            " ",
            HireProject.role_title,
            city,
            HireProject.needs["area"].astext,
            managers.c.display_name,
        )
        where = matches(text, asked.q)
        if where is not None:
            stmt = stmt.where(where)
    vacant = HireProject.headcount - HireProject.hired_count
    if asked.capacity in {"vacant", "multiple"}:
        least = 2 if asked.capacity == "multiple" else 1
        stmt = stmt.where(HireProject.state.in_(OPEN_STATES), vacant >= least)
    elif asked.capacity == "no_applicants":
        stmt = stmt.where(~exists().where(Candidate.hire_id == HireProject.id))
    if asked.pending:
        stmt = stmt.where(
            or_(
                HireProject.state == HireState.AWAITING_PUBLISH_APPROVAL,
                exists().where(
                    PendingAction.hire_id == HireProject.id, PendingAction.status == "pending"
                ),
            )
        )
    return stmt


ORDERS: dict[str, tuple[Any, ...]] = {
    "newest": (HireProject.created_at.desc(), HireProject.id.desc()),
    "oldest": (HireProject.created_at.asc(), HireProject.id.asc()),
    "role": (func.lower(HireProject.role_title), HireProject.id),
    "closing": (HireProject.expires_at.asc().nulls_last(), HireProject.id),
}


async def search(
    ctx: Ctx, asked: schemas.HireFilter, *, first: int = 0, limit: int = 20
) -> tuple[Sequence[HireProject], int]:
    """One page of the projects asked for, and how many there are in all."""
    found = _found(ctx, asked)
    total = await ctx.session.scalar(select(func.count()).select_from(found.subquery()))
    rows = await ctx.session.scalars(found.order_by(*ORDERS[asked.sort]).offset(first).limit(limit))
    return rows.all(), int(total or 0)


async def cities(ctx: Ctx, state: str | None) -> tuple[list[str], bool]:
    """Return bounded suggestions from the entire authorized view and signal additional cities."""
    found = _found(ctx, schemas.HireFilter.model_validate({"state": state})).subquery()
    city = found.c.needs["city"].astext
    rows = await ctx.session.scalars(
        select(city).where(city.is_not(None), city != "").distinct().order_by(city).limit(201)
    )
    options = list(rows)
    return options[:200], len(options) > 200


async def load(ctx: Ctx, hire_id: str) -> HireProject:
    hire = await get_or_404(ctx.session, HireProject, hire_id, label="hire")
    if hire.business_id != ctx.tenant:
        raise Problem(404, "not-found", "hire not found")
    return hire


async def available_credit(ctx: Ctx) -> ProjectCredit | None:
    plus = await ctx.session.scalar(
        select(ProjectCredit)
        .where(
            ProjectCredit.business_id == ctx.tenant,
            ProjectCredit.kind == "plus",
            ProjectCredit.status == "active",
            ProjectCredit.expires_at > ctx.now,
        )
        .order_by(ProjectCredit.expires_at.desc(), ProjectCredit.id)
        .limit(1)
    )
    open_count = int(
        await ctx.session.scalar(
            select(func.count())
            .select_from(HireProject)
            .where(
                HireProject.business_id == ctx.tenant,
                HireProject.state.in_([s.value for s in OPEN]),
            )
        )
        or 0
    )
    if plus is not None:
        return plus if open_count < plans.quota("plus").concurrent_projects else None
    return await ctx.session.scalar(
        select(ProjectCredit)
        .where(
            ProjectCredit.business_id == ctx.tenant,
            ProjectCredit.status == "available",
            ProjectCredit.kind.in_(
                ("purchase", "refund") if open_count else ("free", "purchase", "refund")
            ),
            ProjectCredit.expires_at.is_(None) | (ProjectCredit.expires_at > ctx.now),
        )
        .order_by(ProjectCredit.kind == "free", ProjectCredit.created_at, ProjectCredit.id)
        .limit(1)
    )


async def credit_kind(ctx: Ctx, hire: HireProject) -> str:
    if hire.credit_id:
        credit = await ctx.session.get(ProjectCredit, hire.credit_id)
        if credit is not None:
            return credit.kind
    return "free"


async def create(ctx: Ctx, body: schemas.HireCreate) -> schemas.IntakeOut:
    """A project from a sentence. It is saved first, with what the rules read; only then is the
    model asked, and what the owner answered in the meantime stays."""
    ctx.require_power(Power.PROJECT)
    ctx.require_writable()
    hire_id, saved_version = await _save_first(ctx, body)
    extraction = await read_need(ctx, body.text, None)
    hire = await ctx.session.get(HireProject, hire_id, with_for_update=True)
    if hire is None:
        raise Problem(404, "not-found", "hire not found")
    if hire.version != saved_version:
        return views.intake_out(hire, views.current_intake(hire))
    state, understanding = intake.start(
        body.text, business_city=ctx.biz.city, industry=ctx.biz.industry, extraction=extraction
    )
    if body.headcount:
        state.needs.headcount = body.headcount
    reply = _understood_reply(understanding.understood(), state)
    return await _after_answer(
        ctx,
        hire,
        state,
        understood=understanding.understood(),
        reply=reply,
        said=body.text,
        warned=bool(state.refused),
    )


async def _reserve_credit(ctx: Ctx) -> ProjectCredit | None:
    """A credit nobody else can take before this transaction ends. When another project was
    faster, the next free one is tried."""
    await ctx.lock_allowance()
    while (credit := await available_credit(ctx)) is not None:
        await ctx.session.refresh(credit, with_for_update=True)
        if credit.kind == "plus" or credit.status == "available":
            break
    return credit


async def _save_first(ctx: Ctx, body: schemas.HireCreate) -> tuple[str, int]:
    """The project in a transaction of its own, so nothing that follows can lose it."""
    async with tenant_session(ctx.rt.sessionmaker, ctx.tenant) as session:
        saving = replace(ctx, session=session, events=[])
        credit = await _reserve_credit(saving)
        if credit is None:
            raise Problem(
                402,
                "project-credit-required",
                "Buy a project credit to start a new project.",
                checkout="/v1/billing/checkout",
            )
        state, _ = intake.start(body.text, business_city=ctx.biz.city, industry=ctx.biz.industry)
        if body.headcount:
            state.needs.headcount = body.headcount
        state.remember("owner", body.text)
        state.remember("niroo", views.question_text(state))
        hire = HireProject(
            id=new_id("hire"),
            tenant_id=ctx.tenant,
            business_id=ctx.tenant,
            role_title=state.needs.role_title or "",
            industry=state.needs.industry,
            headcount=state.needs.headcount,
            needs=state.needs.to_dict(),
            intake=state.to_dict(),
            channel_origin=body.channel_origin,
            created_by=ctx.actor.id,
            credit_id=credit.id,
        )
        session.add(hire)
        await session.flush()
        if credit.kind != "plus":
            credit.status = "reserved"
            credit.hire_id = hire.id
        await saving.log(
            "hire_created", f"New project: {hire.role_title or 'role not set yet'}", hire_id=hire.id
        )
        return hire.id, hire.version


def _understood_reply(understood: dict[str, Any], state: IntakeState) -> str:
    parts = [
        f"{v} shift" if k == "shift" else str(v)
        for k, v in understood.items()
        if k in {"role_title", "shift", "city", "area", "schedule", "salary"}
    ]
    reply = (
        "Got it: " + ", ".join(parts) + "." if parts else "Let's start with a few quick questions."
    )
    if state.refused:
        flags = [
            bias.BiasFlag(
                bias.Attribute(r["attribute"]),
                r["span"],
                bias.REASONS[bias.Attribute(r["attribute"])],
                r["alternative"],
            )
            for r in state.refused
        ]
        reply += " " + bias.explain(flags)
    return reply


async def answer_intake(ctx: Ctx, hire: HireProject, answer: str) -> schemas.IntakeOut:
    ctx.require_power(Power.PROJECT)
    if hire.state not in {HireState.INTAKE, HireState.SALARY}:
        raise Problem(
            409, "invalid-state-transition", "intake is already complete", state=hire.state
        )
    state = views.current_intake(hire)
    extraction = await read_need(ctx, answer, state)
    accepts = _accepts_suggestion(answer) or bool(
        extraction and extraction.get("accepts_suggestion")
    )
    suggestion = hire.salary_suggestion or {}
    if state.current == "salary" and suggestion.get("sufficient") and accepts:
        state.needs.salary.min_rial = suggestion["min"]
        state.needs.salary.max_rial = suggestion["max"]
        state.needs.salary.source = "suggestion"
        insurance = intake.parse_salary(answer, require_context=False)
        if insurance is not None and insurance.insurance is not None:
            state.needs.salary.insurance = insurance.insurance
        state.current = None
        intake.advance(state)
        outcome = intake.AnswerOutcome(True, None, [], None)
    else:
        outcome = intake.answer(state, answer, today=ctx.now.date(), extraction=extraction)
    reply = outcome.follow_up or ""
    if outcome.flags:
        reply = bias.explain(outcome.flags) + (" " + reply if reply else "")
    return await _after_answer(
        ctx, hire, state, reply=reply, said=answer, warned=bool(outcome.flags)
    )


# The project is saved before the model is asked. A model that needs longer than this is not
# waited for, and what the rules read stays.
INTAKE_WAIT = 8.0


async def read_need(ctx: Ctx, text: str, state: IntakeState | None) -> dict[str, Any] | None:
    if not ctx.rt.ai.available:
        return None
    content = json.dumps(
        {
            "business": {"city": ctx.biz.city, "industry": ctx.biz.industry},
            "current_question": state.current if state else None,
            "known": state.needs.to_dict() if state else {},
            "message": text,
        },
        ensure_ascii=False,
    )
    try:
        async with asyncio.timeout(INTAKE_WAIT):
            return await ctx.rt.ai.json(prompt("intake"), content)
    except TimeoutError:
        log.info("intake.model_too_slow", after=INTAKE_WAIT)
        return None


ACCEPT_WORDS = frozenset(
    {
        "بله",
        "همین",
        "قبول",
        "باشه",
        "اوکی",
        "درسته",
        "همون",
        "yes",
        "yeah",
        "yep",
        "ok",
        "okay",
        "sure",
        "fine",
        "agreed",
        "deal",
        "accept",
        "accepted",
    }
)
ACCEPT_PHRASES = (
    "همین بازه",
    "that range",
    "this range",
    "sounds good",
    "works for me",
    "go with that",
)


def _accepts_suggestion(answer: str) -> bool:
    norm = loose(answer)
    if parse_toman_amounts(norm):
        return False
    words = set(re.findall(r"\w+", norm))
    return bool(words & ACCEPT_WORDS) or any(p in norm for p in ACCEPT_PHRASES)


async def _after_answer(
    ctx: Ctx,
    hire: HireProject,
    state: IntakeState,
    *,
    understood: dict[str, Any] | None = None,
    reply: str = "",
    said: str = "",
    warned: bool = False,
) -> schemas.IntakeOut:
    state.remember("owner", said)
    hire.needs = state.needs.to_dict()
    hire.role_title = state.needs.role_title or hire.role_title
    hire.industry = state.needs.industry
    hire.headcount = state.needs.headcount
    salary_text = None
    if state.current == "salary" or (
        state.done and state.needs.salary.known and not hire.salary_suggestion
    ):
        suggestion = await suggest_salary(ctx, state.needs)
        hire.salary_suggestion = suggestion
        salary_text = suggestion["text"]
        if state.current == "salary" and hire.state == HireState.INTAKE:
            transition(hire, HireState.SALARY)
    if not state.done:
        state.remember("niroo", reply, "warning" if warned else "")
        state.remember("niroo", views.question_text(state, salary_text))
        hire.intake = state.to_dict()
        hire.version += 1
        return views.intake_out(
            hire, state, understood=understood, reply=reply, salary_text=salary_text
        )
    done_reply = (
        reply + " " if reply else ""
    ) + "Your draft ad and screening questions are ready. Please take a look and approve them."
    state.remember("niroo", done_reply, "warning" if warned else "")
    hire.intake = state.to_dict()
    hire.version += 1
    pa = await finish_intake(ctx, hire, state)
    summary = intake.summary(state.needs)
    return views.intake_out(
        hire,
        state,
        understood=understood,
        reply=done_reply,
        summary=summary,
        pending_action_id=pa.id,
    )


async def suggest_salary(ctx: Ctx, needs: HireNeeds) -> dict[str, Any]:
    return await market.suggest(ctx, needs)


async def finish_intake(ctx: Ctx, hire: HireProject, state: IntakeState) -> PendingAction:
    if hire.state == HireState.INTAKE:
        transition(hire, HireState.SALARY)
    if hire.state == HireState.SALARY:
        transition(hire, HireState.AD_DRAFT)
    await ctx.log("intake_done", "Intake finished", hire_id=hire.id)
    ad = await draft_ad(ctx, hire, change_note="First draft")
    return await request_publish(ctx, hire, ad)


async def primary_link(ctx: Ctx, hire: HireProject) -> TrackingLink:
    link = await ctx.session.scalar(
        select(TrackingLink).where(
            TrackingLink.hire_id == hire.id,
            TrackingLink.channel == "resana",
            TrackingLink.kind == "web",
        )
    )
    if link is None:
        link = TrackingLink(
            id=new_id("trk"),
            tenant_id=ctx.tenant,
            hire_id=hire.id,
            code=await unique_code(ctx),
            kind="web",
            channel="resana",
        )
        ctx.session.add(link)
        await ctx.session.flush()
    return link


async def unique_code(ctx: Ctx) -> str:
    for _ in range(10):
        code = short_code(6)
        exists = await ctx.session.scalar(
            select(func.count()).select_from(TrackingLink).where(TrackingLink.code == code)
        )
        if not exists:
            return code
    raise Problem(500, "internal-error", "could not allocate a tracking code")


def public_url(ctx: Ctx, code: str) -> str:
    return f"{ctx.rt.settings.web_url}/j/{code}"


async def latest_ad(ctx: Ctx, hire_id: str) -> JobAd | None:
    ad: JobAd | None = await ctx.session.scalar(
        select(JobAd).where(JobAd.hire_id == hire_id).order_by(JobAd.version.desc()).limit(1)
    )
    return ad


async def live_ad(ctx: Ctx, hire_id: str) -> JobAd | None:
    ad: JobAd | None = await ctx.session.scalar(
        select(JobAd)
        .where(JobAd.hire_id == hire_id, JobAd.status == "approved")
        .order_by(JobAd.version.desc())
        .limit(1)
    )
    return ad


def options_from(data: dict[str, Any]) -> AdOptions:
    return AdOptions(
        tone=Tone(data.get("tone", "friendly")),
        short=bool(data.get("short", False)),
        show_salary=bool(data.get("show_salary", True)),
    )


async def draft_ad(
    ctx: Ctx,
    hire: HireProject,
    *,
    change_note: str,
    options: AdOptions | None = None,
    sheet: factsheet.FactSheet | None = None,
    questions: list[screening.QuestionSpec] | None = None,
    variants: dict[str, dict[str, str]] | None = None,
) -> JobAd:
    needs = HireNeeds.from_dict(hire.needs)
    previous = await latest_ad(ctx, hire.id)
    if options is None:
        options = (
            options_from(previous.options)
            if previous and previous.options
            else AdOptions(tone=Tone(ctx.biz.tone), show_salary=hire.show_salary)
        )
    if sheet is None:
        sheet = factsheet.build(needs, business_name=ctx.biz.name, show_salary=options.show_salary)
        if previous is not None:
            sheet.extra = factsheet.FactSheet.from_dict(previous.fact_sheet).extra
    if questions is None:
        questions = (
            [screening.QuestionSpec.from_dict(q) for q in previous.screening_questions]
            if previous and previous.screening_questions
            else screening.generate(needs)
        )
    link = await primary_link(ctx, hire)
    written = {
        k: v.to_dict()
        for k, v in ad_rules.write_all(sheet, public_url(ctx, link.code), options).items()
    }
    if variants:
        for channel, variant in variants.items():
            written[channel] = {
                "channel": channel,
                "title": variant["title"],
                "body": variant["body"],
            }
    check = ad_rules.check(
        sheet,
        {
            k: ad_rules.Variant(ad_rules.Channel(k), v["title"], v["body"])
            for k, v in written.items()
        },
    )
    if check.bias_flags:
        flag = check.bias_flags[0]
        raise Problem(
            422,
            "discriminatory-request",
            bias.explain(check.bias_flags),
            span=flag.span,
            attribute=flag.attribute.value,
        )
    if check.abuse.blocked:
        async with tenant_session(ctx.rt.sessionmaker, ctx.tenant) as side:
            side.add(
                AbuseReport(
                    id=new_id("rep"),
                    tenant_id=ctx.tenant,
                    hire_id=hire.id,
                    source="abuse_detector",
                    reason=check.abuse.reasons[0].value,
                    details="; ".join(check.abuse.spans),
                )
            )
        raise Problem(
            422,
            "prohibited-content",
            "The ad must not ask candidates for money, SMS codes or ID documents.",
            reasons=[r.value for r in check.abuse.reasons],
        )
    for previous_draft in (
        await ctx.session.scalars(
            select(JobAd).where(JobAd.hire_id == hire.id, JobAd.status == "draft")
        )
    ).all():
        previous_draft.status = "superseded"
    version = (previous.version + 1) if previous else 1
    ad = JobAd(
        id=new_id("ad"),
        tenant_id=ctx.tenant,
        hire_id=hire.id,
        version=version,
        status="draft",
        fact_sheet=sheet.to_dict(),
        variants=written,
        options={
            "tone": options.tone.value,
            "short": options.short,
            "show_salary": options.show_salary,
        },
        screening_questions=[q.to_dict() for q in questions],
        change_note=change_note,
    )
    ctx.session.add(ad)
    await ctx.session.flush()
    await ctx.log("ad_drafted", f"Ad version {version} drafted", hire_id=hire.id)
    return ad


async def request_publish(ctx: Ctx, hire: HireProject, ad: JobAd) -> PendingAction:
    if hire.state == HireState.AD_DRAFT:
        transition(hire, HireState.AWAITING_PUBLISH_APPROVAL)
    variants = ad.variants
    summary = f"Publish the “{hire.role_title}” ad (version {ad.version})"
    channels = await planned_channels(ctx, hire)
    payload = {
        "ad_version": ad.version,
        "ad_id": ad.id,
        "title": variants.get("resana", {}).get("title", ""),
        "preview": variants.get("channel", {}).get("body", ""),
        "channels": channels,
        "modes": {c: companion.mode_for(ctx, c) for c in channels},
        "salary": ad.fact_sheet.get("salary_text"),
        "questions": [q["text"] for q in ad.screening_questions],
    }
    pa = await approvals.open_action(
        ctx, action="publish", hire_id=hire.id, summary=summary, payload=payload
    )
    if ctx.biz.pool_enabled and hire.published_at is None:
        link = await primary_link(ctx, hire)
        await talent.suggest(ctx, hire, public_url(ctx, link.code))
    return pa


async def planned_channels(ctx: Ctx, hire: HireProject) -> list[str]:
    allowed = plans.quota(await credit_kind(ctx, hire)).channels
    channels = ["resana"]
    owned = (
        await ctx.session.scalars(
            select(OwnChannel).where(
                OwnChannel.business_id == ctx.tenant, OwnChannel.status == "active"
            )
        )
    ).all()
    channels.extend(f"own_{c.platform}" for c in owned if f"own_{c.platform}" in allowed)
    boards = companion.PLANNED if companion.available(ctx) else ("divar", "boards")
    channels.extend(c for c in boards if c in allowed)
    return list(dict.fromkeys(channels))


@approvals.executor("publish")
async def execute_publish(ctx: Ctx, pa: PendingAction) -> None:
    hire = await load(ctx, pa.hire_id or "")
    if not ctx.biz.verified_phone:
        raise Problem(
            409,
            "phone-not-verified",
            "The ad can't go live until the owner's mobile number is verified.",
        )
    ad = await get_or_404(ctx.session, JobAd, pa.payload["ad_id"], label="ad")
    edits = (pa.payload.get("edits") or {}).get("variants")
    if edits:
        ad = await draft_ad(ctx, hire, change_note="Edited on the approval card", variants=edits)
    for older in (
        await ctx.session.scalars(
            select(JobAd).where(JobAd.hire_id == hire.id, JobAd.status == "approved")
        )
    ).all():
        older.status = "superseded"
    ad.status = "approved"
    ad.approved_by = pa.decided_by or ctx.actor.id
    ad.approved_at = ctx.now
    first = hire.state == HireState.AWAITING_PUBLISH_APPROVAL
    if first:
        await _first_publish(ctx, hire, ad, pa)
    elif hire.state in {s.value for s in RUNNING} or hire.state == HireState.PAUSED:
        for channel in pa.payload.get("channels") or []:
            await ensure_publication(
                ctx,
                hire,
                channel,
                ad,
                primary=await primary_link(ctx, hire),
                mode=(pa.payload.get("modes") or {}).get(channel),
            )
        ctx.emit("niroo.job.published", hire.id, await job_published_data(ctx, hire, ad))
        await ctx.log(
            "ad_updated",
            f"Ad version {ad.version} published",
            hire_id=hire.id,
            approval_ref=pa.id,
        )
    else:
        raise Problem(409, "invalid-state-transition", state=hire.state)


async def _first_publish(ctx: Ctx, hire: HireProject, ad: JobAd, pa: PendingAction) -> None:
    transition(hire, HireState.PUBLISHED)
    kind = await credit_kind(ctx, hire)
    hire.started_at = hire.started_at or ctx.now
    hire.published_at = ctx.now
    hire.expires_at = plans.expires_at(kind, ctx.now)
    hire.collecting = True
    if hire.credit_id:
        credit = await ctx.session.get(ProjectCredit, hire.credit_id)
        if credit is not None and credit.kind != "plus":
            credit.status = "consumed"
            credit.hire_id = hire.id
    link = await primary_link(ctx, hire)
    for channel in pa.payload.get("channels") or ["resana"]:
        await ensure_publication(
            ctx, hire, channel, ad, primary=link, mode=(pa.payload.get("modes") or {}).get(channel)
        )
    for kind_name, channel in (
        ("bale_deeplink", "bale_bot"),
        ("telegram_deeplink", "telegram_bot"),
        ("qr", "poster"),
    ):
        exists = await ctx.session.scalar(
            select(TrackingLink).where(
                TrackingLink.hire_id == hire.id, TrackingLink.kind == kind_name
            )
        )
        if exists is None:
            ctx.session.add(
                TrackingLink(
                    id=new_id("trk"),
                    tenant_id=ctx.tenant,
                    hire_id=hire.id,
                    code=await unique_code(ctx),
                    kind=kind_name,
                    channel=channel,
                )
            )
    await ctx.session.flush()
    transition(hire, HireState.COLLECTING)
    await talent.release(ctx, hire)
    ctx.emit(
        "niroo.hire.started",
        hire.id,
        {
            "hire_id": hire.id,
            "business_id": ctx.tenant,
            "role_title": hire.role_title,
            "city": HireNeeds.from_dict(hire.needs).city,
            "channel_origin": hire.channel_origin,
            "autonomy_profile": "act_with_approval",
            "started_at": hire.started_at.isoformat() if hire.started_at else None,
        },
    )
    ctx.emit("niroo.job.published", hire.id, await job_published_data(ctx, hire, ad))
    HIRES_STARTED.inc()
    await ctx.log(
        "published", f"The “{hire.role_title}” ad is live", hire_id=hire.id, approval_ref=pa.id
    )
    published = (
        await ctx.session.scalars(select(Publication).where(Publication.hire_id == hire.id))
    ).all()
    manual = [pub for pub in published if pub.mode == "guided_manual"]
    boards = [pub for pub in published if pub.mode == companion.COMPANION]
    lines = [
        f"Your “{hire.role_title}” ad is live ✅",
        f"Apply link: {public_url(ctx, link.code)}",
        f"Poster and QR code for your shop window: {ctx.rt.settings.web_url}/hires/{hire.id}/ad",
    ]
    if boards:
        lines.append(
            "Your browser connected to Resana posts it on "
            + ", ".join(companion.board_name(pub.channel) for pub in boards)
            + " with your own accounts."
        )
    lines.extend(
        f"For {approvals.channel_label(pub.channel)}: the ready-made text and steps are on the ad page."
        for pub in manual
    )
    await messaging.to_owner(
        ctx,
        kind="published",
        text="\n".join(lines),
        hire_id=hire.id,
        buttons=[[{"text": "Posted it", "data": f"pub:{pub.id}:posted"}] for pub in manual],
    )


async def ensure_publication(
    ctx: Ctx,
    hire: HireProject,
    channel: str,
    ad: JobAd,
    *,
    primary: TrackingLink | None = None,
    mode: str | None = None,
) -> Publication:
    existing = await ctx.session.scalar(
        select(Publication).where(Publication.hire_id == hire.id, Publication.channel == channel)
    )
    mode = companion.mode_for(ctx, channel, mode)
    if existing is not None:
        if existing.status == "removed" or (
            existing.mode == companion.COMPANION and existing.status == "failed"
        ):
            existing.mode = mode
            existing.status = "awaiting_manual" if mode == "guided_manual" else "queued"
            existing.removed_at = None
            existing.error = None
            existing.attempts += 1
            existing.url = existing.posted_at = existing.external_ref = None
            existing.companion_task = None
            existing.board_links = {}
            existing.guide = None
            if mode == "guided_manual" and existing.tracking_code:
                existing.guide = posting_guide(ctx, ad, channel, existing.tracking_code, primary)
        return existing
    link = primary if channel == "resana" and primary is not None else None
    if link is None:
        link = TrackingLink(
            id=new_id("trk"),
            tenant_id=ctx.tenant,
            hire_id=hire.id,
            code=await unique_code(ctx),
            kind="web",
            channel=channel,
        )
        ctx.session.add(link)
        await ctx.session.flush()
    pub = Publication(
        id=new_id("pub"),
        tenant_id=ctx.tenant,
        hire_id=hire.id,
        channel=channel,
        mode=mode,
        status="awaiting_manual" if mode == "guided_manual" else "queued",
        tracking_code=link.code,
    )
    if mode == "guided_manual":
        pub.guide = posting_guide(ctx, ad, channel, link.code, primary)
    ctx.session.add(pub)
    link.publication_id = pub.id
    await ctx.session.flush()
    return pub


def posting_guide(
    ctx: Ctx, ad: JobAd, channel: str, code: str, primary: TrackingLink | None
) -> dict[str, Any]:
    variant = ad.variants.get("divar" if channel == "divar" else "boards", {})
    url = public_url(ctx, code)
    return {
        "title": variant.get("title", ""),
        "body": variant.get("body", "").replace(
            public_url(ctx, primary.code) if primary else "\0", url
        ),
        "link": url,
        "steps": [
            "Copy the title and text below.",
            "Post the ad from your own "
            + ("Divar" if channel == "divar" else "job board")
            + " account.",
            "Send the ad link here or tap “Posted it”.",
            "If anyone phones about the job, just send them this link.",
        ],
    }


async def mark_posted(ctx: Ctx, publication_id: str, url: str | None = None) -> Publication:
    ctx.require_power(Power.PUBLISH)
    pub = await ctx.session.get(Publication, publication_id, with_for_update=True)
    if pub is None or pub.tenant_id != ctx.tenant:
        raise Problem(404, "not-found")
    if pub.status == "published" and pub.mode == "guided_manual" and pub.url == url:
        return pub
    ensure_active(await load(ctx, pub.hire_id))
    guided = pub.mode == "guided_manual" and pub.status == "awaiting_manual"
    # Owners may also supply the link to a post they made in their own channel.
    own = pub.mode == "own_channel" and pub.status == "queued" and url and not pub.external_ref
    if not (guided or own) or pub.removed_at:
        raise Problem(409, "invalid-state-transition", "No manual posting is pending")
    if url is not None:
        try:
            parsed = HttpUrl(url)
        except ValidationError as exc:
            raise Problem(422, "validation-error", "Enter the public ad URL") from exc
        if parsed.username or parsed.password:
            raise Problem(422, "validation-error", "Enter a URL without credentials")
    pub.status, pub.url, pub.posted_at = "published", url, ctx.now
    await ctx.log(
        "manual_posted", f"Ad posted on {approvals.channel_label(pub.channel)}", hire_id=pub.hire_id
    )
    return pub


async def job_published_data(ctx: Ctx, hire: HireProject, ad: JobAd) -> dict[str, Any]:
    pubs = (
        await ctx.session.scalars(select(Publication).where(Publication.hire_id == hire.id))
    ).all()
    needs = HireNeeds.from_dict(hire.needs)
    link = await primary_link(ctx, hire)
    sal = needs.salary
    return {
        "hire_id": hire.id,
        "business_id": ctx.tenant,
        "title": ad.variants.get("resana", {}).get("title", hire.role_title),
        "body": ad.variants.get("resana", {}).get("body", ""),
        "location": {"city": needs.city, "area": needs.area},
        "salary": {"min": sal.min_rial, "max": sal.max_rial, "currency": "IRR", "period": "monthly"}
        if ad.fact_sheet.get("show_salary", True)
        else None,
        "employment_type": needs.schedule.employment_type or "full_time",
        "channels": [
            {"channel": p.channel, "mode": p.mode, "url": p.url, "publication_id": p.id}
            for p in pubs
        ],
        "apply_link": public_url(ctx, link.code),
        "variants": {k: v for k, v in ad.variants.items() if k == "channel"},
        "published_at": (hire.published_at or ctx.now).isoformat(),
    }


@approvals.rejector("publish")
async def reject_publish(ctx: Ctx, pa: PendingAction) -> None:
    hire = await load(ctx, pa.hire_id or "")
    if hire.state == HireState.AWAITING_PUBLISH_APPROVAL:
        transition(hire, HireState.AD_DRAFT)


async def set_paused(
    ctx: Ctx, hire: HireProject, paused: bool, *, reason: str = "owner"
) -> HireProject:
    ctx.require_power(Power.PROJECT)
    if paused:
        if hire.state == HireState.PAUSED:
            return hire
        if hire.state not in {s.value for s in RUNNING}:
            raise Problem(
                409,
                "invalid-state-transition",
                "only a running project can be paused",
                state=hire.state,
            )
        hire.paused_from = hire.state
        transition(hire, HireState.PAUSED)
        await ctx.log(
            "paused",
            "Project paused" if reason == "owner" else "Project paused because nobody replied",
            hire_id=hire.id,
        )
    else:
        if hire.state != HireState.PAUSED:
            return hire
        target = HireState(hire.paused_from or HireState.COLLECTING)
        transition(hire, target)
        hire.paused_from = None
        await ctx.log("resumed", "Project resumed", hire_id=hire.id)
    return hire


async def stop_collecting(ctx: Ctx, hire: HireProject) -> HireProject:
    ctx.require_power(Power.PROJECT)
    hire.collecting = False
    hire.version += 1
    await ctx.log(
        "collecting_stopped",
        "Stopped collecting candidates; chats already under way will carry on",
        hire_id=hire.id,
    )
    return hire


async def cancel(ctx: Ctx, hire: HireProject) -> HireProject:
    ctx.require_power(Power.PROJECT)
    if hire.state in {s.value for s in TERMINAL}:
        raise Problem(409, "invalid-state-transition", state=hire.state)
    transition(hire, HireState.CANCELLED)
    await close(ctx, hire, outcome="cancelled")
    await ctx.log("cancelled", "Project cancelled", hire_id=hire.id)
    return hire


async def close(ctx: Ctx, hire: HireProject, *, outcome: str) -> None:
    hire.outcome = outcome
    hire.collecting = False
    hire.completed_at = ctx.now
    if hire.credit_id and outcome == "cancelled" and hire.published_at is None:
        credit = await ctx.session.get(ProjectCredit, hire.credit_id)
        if credit is not None and credit.status == "reserved":
            credit.status = "available"
            credit.hire_id = None
    for pa in (
        await ctx.session.scalars(
            select(PendingAction).where(
                PendingAction.hire_id == hire.id, PendingAction.status == "pending"
            )
        )
    ).all():
        pa.status = "expired"
    for interview in (
        await ctx.session.scalars(
            select(Interview).where(
                Interview.hire_id == hire.id, Interview.status.in_(["proposed"])
            )
        )
    ).all():
        interview.status = "expired"
    time_to_shortlist = (
        (hire.shortlist_at - hire.published_at).total_seconds() / 3600
        if hire.shortlist_at and hire.published_at
        else None
    )
    time_to_hire = (
        (ctx.now - hire.published_at).total_seconds() / 86400
        if hire.published_at and outcome == "hired"
        else None
    )
    for pub in (
        await ctx.session.scalars(
            select(Publication).where(
                Publication.hire_id == hire.id, Publication.mode == companion.COMPANION
            )
        )
    ).all():
        await companion.take_down(ctx, pub)
    if hire.published_at is not None:
        ctx.emit(
            "niroo.hire.completed",
            hire.id,
            {
                "hire_id": hire.id,
                "business_id": ctx.tenant,
                "outcome": outcome,
                "hired_count": hire.hired_count,
                "time_to_shortlist_h": round(time_to_shortlist, 1)
                if time_to_shortlist is not None
                else None,
                "time_to_hire_d": round(time_to_hire, 1) if time_to_hire is not None else None,
            },
        )
        HIRES_COMPLETED.labels(outcome).inc()


async def extend(ctx: Ctx, hire: HireProject) -> HireProject:
    ctx.require_owner()
    if hire.state in {s.value for s in TERMINAL} or hire.expires_at is None:
        raise Problem(409, "hire-not-active", state=hire.state)
    raise Problem(
        402,
        "project-credit-required",
        "A 30-day extension needs a payment.",
        checkout="/v1/billing/checkout",
        product="extension",
    )


async def apply_extension(ctx: Ctx, hire: HireProject) -> None:
    base = max(hire.expires_at or ctx.now, ctx.now)
    hire.expires_at = base + timedelta(days=plans.EXTENSION_DAYS)
    hire.expiry_warned_at = None
    await ctx.log("extended", "Project extended by 30 days", hire_id=hire.id)


async def renew_always_on(ctx: Ctx, hire: HireProject) -> None:
    hire.expires_at = plans.always_on_until(hire.expires_at or ctx.now, ctx.now)
    hire.expiry_warned_at = None
    hire.version += 1
    await ctx.log(
        "always_on_renewed", "Always-on role: the ad stays open for another month", hire_id=hire.id
    )


async def duplicate(ctx: Ctx, hire: HireProject) -> HireProject:
    ctx.require_power(Power.PROJECT)
    credit = await _reserve_credit(ctx)
    if credit is None:
        raise Problem(402, "project-credit-required", checkout="/v1/billing/checkout")
    needs = HireNeeds.from_dict(hire.needs)
    state = IntakeState(needs=needs, asked=list(intake.QUESTIONS), current=None)
    clone = HireProject(
        id=new_id("hire"),
        tenant_id=ctx.tenant,
        business_id=ctx.tenant,
        role_title=hire.role_title,
        industry=hire.industry,
        headcount=hire.headcount,
        needs=needs.to_dict(),
        intake=state.to_dict(),
        salary_suggestion=hire.salary_suggestion,
        show_salary=hire.show_salary,
        channel_origin="web",
        created_by=ctx.actor.id,
        credit_id=credit.id,
        state=HireState.INTAKE.value,
    )
    if credit.kind != "plus":
        credit.status = "reserved"
        credit.hire_id = clone.id
    ctx.session.add(clone)
    await ctx.session.flush()
    source_ad = await live_ad(ctx, hire.id) or await latest_ad(ctx, hire.id)
    sheet = factsheet.FactSheet.from_dict(source_ad.fact_sheet) if source_ad else None
    questions = (
        [screening.QuestionSpec.from_dict(q) for q in source_ad.screening_questions]
        if source_ad
        else None
    )
    transition(clone, HireState.SALARY)
    transition(clone, HireState.AD_DRAFT)
    ad = await draft_ad(
        ctx, clone, change_note=f"Copied from project {hire.id}", sheet=sheet, questions=questions
    )
    await request_publish(ctx, clone, ad)
    await ctx.log("hire_duplicated", f"New project based on “{hire.role_title}”", hire_id=clone.id)
    return clone


async def patch(
    ctx: Ctx, hire: HireProject, body: schemas.HirePatch, if_match: str | None
) -> HireProject:
    if "manager_member_id" in body.model_fields_set:
        await set_manager(ctx, hire, body, if_match)
        return hire
    ctx.require_power(Power.PROJECT)
    check_if_match(if_match, hire.version)
    ensure_active(hire)
    needs = HireNeeds.from_dict(hire.needs)
    text_fields = " ".join(
        x for x in (body.role_title, *(body.must_have or []), *(body.nice_to_have or [])) if x
    )
    flags = bias.check(text_fields)
    if flags:
        raise Problem(422, "discriminatory-request", bias.explain(flags), span=flags[0].span)
    if body.role_title:
        needs.role_title = body.role_title
        hire.role_title = body.role_title
    if body.headcount:
        needs.headcount = body.headcount
        hire.headcount = body.headcount
    if body.area is not None:
        needs.area = body.area or None
    if body.city:
        needs.city = body.city
    if body.hours:
        schedule = intake.parse_schedule(body.hours)
        if schedule.days:
            needs.schedule.days = schedule.days
        if schedule.start is not None:
            needs.schedule.start = schedule.start
            needs.schedule.end = schedule.end
            needs.schedule.shift = schedule.shift
        elif schedule.shift and not needs.schedule.start:
            needs.schedule.shift = schedule.shift
        if schedule.employment_type is not None:
            needs.schedule.employment_type = schedule.employment_type
    if body.salary_min is not None:
        needs.salary.min_rial = body.salary_min
    if body.salary_max is not None:
        needs.salary.max_rial = body.salary_max
    if (
        needs.salary.min_rial is not None
        and needs.salary.max_rial is not None
        and needs.salary.min_rial > needs.salary.max_rial
    ):
        raise Problem(422, "validation-error", "The lowest pay is more than the highest pay")
    if body.salary_negotiable is not None:
        needs.salary.negotiable = body.salary_negotiable
    if body.insurance is not None:
        needs.salary.insurance = body.insurance
    if body.experience_min_years is not None:
        needs.experience_min_years = body.experience_min_years
    if body.start is not None:
        needs.start = body.start
    if body.must_have is not None:
        needs.must_have = body.must_have
    if body.nice_to_have is not None:
        needs.nice_to_have = body.nice_to_have
    if body.show_salary is not None:
        hire.show_salary = body.show_salary
    if body.shortlist_size is not None:
        hire.shortlist_size = body.shortlist_size
    if body.shortlist_quorum is not None:
        hire.shortlist_quorum = body.shortlist_quorum
    if body.always_on is not None and body.always_on != hire.always_on:
        if body.always_on and ctx.biz.current_plan(ctx.now) != "plus":
            raise Problem(
                402,
                "project-credit-required",
                "Always-on roles come with the “Niroo Plus” plan.",
                product="plus",
            )
        hire.always_on = body.always_on
        await ctx.log(
            "always_on",
            f"“{hire.role_title}” is now always on: the ad stays open with a monthly shortlist"
            if body.always_on
            else f"“{hire.role_title}” is no longer always on",
            hire_id=hire.id,
        )
    hire.needs = needs.to_dict()
    if hire.intake:
        hire.intake = {**hire.intake, "needs": hire.needs}
    hire.version += 1
    affects_ad = any(
        v is not None
        for v in (
            body.role_title,
            body.headcount,
            body.area,
            body.city,
            body.hours,
            body.salary_min,
            body.salary_max,
            body.salary_negotiable,
            body.insurance,
            body.experience_min_years,
            body.start,
            body.must_have,
            body.nice_to_have,
            body.show_salary,
        )
    )
    if affects_ad and hire.state not in {HireState.INTAKE, HireState.SALARY}:
        previous = await latest_ad(ctx, hire.id)
        options = options_from(previous.options) if previous and previous.options else AdOptions()
        if body.show_salary is not None:
            options = AdOptions(
                tone=options.tone, short=options.short, show_salary=body.show_salary
            )
        sheet = factsheet.build(needs, business_name=ctx.biz.name, show_salary=options.show_salary)
        if previous is not None:
            sheet.extra = factsheet.FactSheet.from_dict(previous.fact_sheet).extra
        ad = await draft_ad(
            ctx,
            hire,
            change_note="Needs edited",
            options=options,
            sheet=sheet,
            questions=screening.generate(needs),
        )
        await request_publish(ctx, hire, ad)
    await ctx.log("hire_edited", "Project needs edited", hire_id=hire.id)
    return hire


async def summary(ctx: Ctx, hire: HireProject) -> schemas.HireSummaryOut:
    links = (
        await ctx.session.scalars(select(TrackingLink).where(TrackingLink.hire_id == hire.id))
    ).all()
    pubs = {
        p.id: p
        for p in (
            await ctx.session.scalars(select(Publication).where(Publication.hire_id == hire.id))
        ).all()
    }
    counts = await views.hire_counts(ctx.session, hire.id)
    hired = await ctx.session.scalar(
        select(func.count())
        .select_from(Candidate)
        .where(Candidate.hire_id == hire.id, Candidate.status == "hired")
    )
    by_channel: dict[str, schemas.ChannelStat] = {}
    for link in links:
        pub = pubs.get(link.publication_id or "")
        stat = by_channel.setdefault(
            link.channel,
            schemas.ChannelStat(
                channel=link.channel,
                mode=pub.mode if pub else link.kind,
                status=pub.status if pub else "active",
                clicks=0,
                starts=0,
                completions=0,
            ),
        )
        stat.clicks += link.clicks
        stat.starts += link.starts
        stat.completions += link.completions
    funnel = schemas.FunnelOut(
        views=sum(link.clicks for link in links),
        starts=sum(link.starts for link in links),
        completions=sum(link.completions for link in links),
        shortlisted=counts.shortlisted,
        interviews=counts.interviews,
        hired=int(hired or 0),
    )
    publish_minutes = (
        (hire.published_at - hire.created_at).total_seconds() / 60 if hire.published_at else None
    )
    shortlist_hours = (
        (hire.shortlist_at - hire.published_at).total_seconds() / 3600
        if hire.shortlist_at and hire.published_at
        else None
    )
    hire_days = (
        (hire.completed_at - hire.published_at).total_seconds() / 86400
        if hire.completed_at and hire.published_at and hire.outcome == "hired"
        else None
    )
    return schemas.HireSummaryOut(
        hire_id=hire.id,
        funnel=funnel,
        channels=list(by_channel.values()),
        time_to_publish_minutes=round(publish_minutes, 1) if publish_minutes is not None else None,
        time_to_shortlist_hours=round(shortlist_hours, 1) if shortlist_hours is not None else None,
        time_to_hire_days=round(hire_days, 1) if hire_days is not None else None,
    )


async def advance_on_completion(ctx: Ctx, hire: HireProject) -> None:
    if hire.state == HireState.COLLECTING:
        transition(hire, HireState.SCREENING)


def drafting(hire: HireProject) -> bool:
    return hire.state in {s.value for s in DRAFTING}


async def request_channels(
    ctx: Ctx, hire: HireProject, wanted: list[tuple[str, str | None]]
) -> PendingAction:
    """Ask the owner to publish the hire's ad on more channels: one approval card. Before the
    first publish the channels join the card that is already waiting; afterwards a new card is
    opened. Nothing is posted until the owner approves."""
    ctx.require_power(Power.PUBLISH)
    ensure_active(hire)
    allowed = plans.quota(await credit_kind(ctx, hire)).channels
    refused = [channel for channel, _ in wanted if channel not in allowed]
    if refused:
        raise Problem(
            402,
            "project-credit-required",
            "This channel isn't included in the free plan.",
            channel=refused[0],
        )
    modes = {channel: companion.mode_for(ctx, channel, mode) for channel, mode in wanted}
    if hire.state == HireState.AWAITING_PUBLISH_APPROVAL:
        waiting = await ctx.session.scalar(
            select(PendingAction).where(
                PendingAction.hire_id == hire.id,
                PendingAction.action == "publish",
                PendingAction.status == "pending",
            )
        )
        if waiting is not None:
            channels = list(dict.fromkeys([*(waiting.payload.get("channels") or []), *modes]))
            waiting.payload = {
                **waiting.payload,
                "channels": channels,
                "modes": {**(waiting.payload.get("modes") or {}), **modes},
            }
            waiting.version += 1
            return waiting
    if drafting(hire):
        raise Problem(409, "ad-not-approved")
    ad = await live_ad(ctx, hire.id)
    if ad is None:
        raise Problem(409, "ad-not-approved")
    return await approvals.open_action(
        ctx,
        action="publish",
        hire_id=hire.id,
        summary=f"Publish “{hire.role_title}” on a new channel",
        payload={
            "ad_version": ad.version,
            "ad_id": ad.id,
            "channels": list(modes),
            "modes": modes,
            "add_channel": True,
            "title": ad.variants["resana"]["title"],
            "preview": ad.variants["channel"]["body"],
        },
    )


def expiry_due(hire: HireProject, now: datetime) -> bool:
    return (
        hire.expires_at is not None
        and hire.expires_at <= now
        and hire.state not in {s.value for s in TERMINAL}
    )
