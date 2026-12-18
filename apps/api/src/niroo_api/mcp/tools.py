from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import date
from typing import Annotated, Any, Literal

import jwt
from mcp.server.mcpserver import Context, MCPServer
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import CallToolResult
from pydantic import AwareDatetime, BaseModel, Field
from sqlalchemy import or_, select
from starlette.applications import Starlette

from niroo_api import schemas
from niroo_api.db import SYSTEM_TENANT, tenant_session
from niroo_api.mcp.once import HEADER, Once, RedisKeep
from niroo_api.mcp.rows import Rows, RowsFrom
from niroo_api.models import Business, BusinessMember, HireProject
from niroo_api.runtime import Runtime
from niroo_api.services import (
    activity,
    ads,
    billing,
    business,
    candidates,
    hires,
    imported,
    insights,
    interviews,
    shortlists,
    talent,
    views,
    workforce,
)
from niroo_api.services.approvals import save_requires_human_draft
from niroo_api.services.context import Actor, Ctx
from niroo_common.problems import Problem
from niroo_common.security import ActorType, Principal, principal_from_claims
from niroo_common.spare import shared
from niroo_domain import bias
from niroo_domain.autonomy import MemberRole
from niroo_domain.commands import OwnerIntent, parse_owner
from niroo_domain.insights import PERIODS
from niroo_domain.states import OPEN, HireState

SCOPES = {
    "ask_niroo": "niroo.hires:write",
    "get_shortlist": "niroo.candidates:read",
    "search_records": "niroo.hires:read",
    "list_hires": "niroo.hires:read",
    "set_shortlist_choice": "niroo.candidates:write",
    "get_hire": "niroo.hires:read",
    "get_hire_summary": "niroo.hires:read",
    "get_ad": "niroo.hires:read",
    "list_candidates": "niroo.candidates:read",
    "list_candidate_questions": "niroo.hires:write",
    "list_interviews": "niroo.interviews:read",
    "list_approvals": "niroo.approvals:write",
    "list_activity": "niroo.hires:read",
    "get_insights": "niroo.hires:read",
    "list_talent_pool": "niroo.settings:read",
    "get_business": "niroo.hires:read",
    "get_plan": "niroo.billing:write",
    "pause_hire": "niroo.hires:write",
    "resume_hire": "niroo.hires:write",
    "answer_candidate_question": "niroo.hires:write",
    "import_candidate": "niroo.candidates:write",
    "publish_ad": "niroo.hires:write",
}
CLASSES: dict[str, Literal["read", "write", "outward", "critical"]] = {
    "ask_niroo": "write",
    "get_shortlist": "read",
    "search_records": "read",
    "list_hires": "read",
    "set_shortlist_choice": "write",
    "get_hire": "read",
    "get_hire_summary": "read",
    "get_ad": "read",
    "list_candidates": "read",
    "list_candidate_questions": "read",
    "list_interviews": "read",
    "list_approvals": "read",
    "list_activity": "read",
    "get_insights": "read",
    "list_talent_pool": "read",
    "get_business": "read",
    "get_plan": "read",
    "pause_hire": "write",
    "resume_hire": "write",
    "answer_candidate_question": "outward",
    "import_candidate": "write",
    "publish_ad": "outward",
}


async def _caller(headers: Mapping[str, str]) -> str | None:
    """Who calls, from a verified token; None: the tool itself refuses the call."""
    scheme, _, token = headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        return None
    try:
        claims, _ = await _claims(_runtime["rt"], token)
        principal = principal_from_claims(claims, headers.get("x-resana-org"))
    except Problem:
        return None
    return f"{principal.org_id}|{principal.sub}"


class Server(MCPServer[Any]):
    once = Once()

    async def call_tool(
        self, name: str, arguments: dict[str, Any], context: Context[Any, Any] | None = None
    ) -> Any:
        async def run() -> Any:
            result = await super(Server, self).call_tool(name, arguments, context)
            # Preserve the application problem for clients while marking the protocol call
            # unsuccessful. Otherwise Core records e.g. a scoped 404 as a completed read.
            if isinstance(result, CallToolResult) and (result.structured_content or {}).get(
                "error"
            ):
                return result.model_copy(update={"is_error": True})
            return result

        kind = CLASSES.get(name)
        headers = {k.lower(): v for k, v in ((context.headers if context else None) or {}).items()}
        who = await _caller(headers) if kind else None
        if who is None:
            return await run()
        tool = self._tool_manager.get_tool(name)
        return await self.once(
            RedisKeep(shared(_runtime["rt"].kv)),
            run,
            who=who,
            tool=name,
            arguments=arguments,
            key=headers.get(HEADER) if kind != "read" else None,
            output=tool.output_schema if tool is not None else None,
            approved=kind in ("outward", "critical"),
        )


server: MCPServer[Any] = Server(
    "niroo",
    title="Niroo",
    description="AI recruiter for small businesses — from a need to a shortlist, in chat.",
    instructions=(
        "Only the owner can assign a project manager on the project page. Outward actions return "
        "pending_approval; critical actions (decisions about people, interviews, messages, "
        "settings, deletions) change nothing and return requires_human with a page where the "
        "person confirms. Never fill in a decision the owner did not state. No tool returns a phone number, a file or a chat "
        "transcript, and no tool approves anything: the owner decides every card."
    ),
)
# A viewer may change these: they are about the person, not the business.
OWN_SETTINGS = frozenset({"set_my_notifications"})
_runtime: dict[str, Runtime] = {}
_app: dict[str, Any] = {}


def bind(rt: Runtime, app: Any = None) -> None:
    _runtime["rt"] = rt
    _app["app"] = app


async def _claims(rt: Runtime, token: str) -> tuple[dict[str, Any], bool]:
    """The token's claims and whether Resana Core signed it: on the stack Core's MCP gateway
    calls with an agent token for the person (Copilot, the browser companion)."""
    if rt.core_verifier is not None:
        try:
            issuer = str(jwt.decode(token, options={"verify_signature": False}).get("iss") or "")
        except jwt.PyJWTError:
            issuer = ""
        if issuer and issuer.rstrip("/") == rt.core_verifier.issuer:
            claims = await rt.core_verifier.verify(token, audience=rt.settings.oidc_audience)
            return claims, True
    return await rt.verifier.verify(token, audience=rt.settings.oidc_audience), False


async def _business_for(rt: Runtime, org: str) -> str | None:
    """The business an X-Resana-Org names: its own id, or the Core company it is linked to."""
    async with tenant_session(rt.sessionmaker, SYSTEM_TENANT) as session:
        found: str | None = await session.scalar(
            select(Business.id).where(or_(Business.id == org, Business.resana_org_id == org))
        )
    return found


@asynccontextmanager
async def tool_call(
    headers: Mapping[str, str] | None, tool: str
) -> AsyncIterator[tuple[Ctx, Principal, Any]]:
    """The checked caller of a tool: the context, the principal for the business's own routes
    and the application they run in."""
    rt = _runtime["rt"]
    lowered = {k.lower(): v for k, v in (headers or {}).items()}
    scheme, _, token = lowered.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise Problem(401, "unauthenticated")
    claims, from_core = await _claims(rt, token)
    principal = principal_from_claims(claims, lowered.get("x-resana-org"))
    if not principal.has(SCOPES[tool]):
        raise Problem(403, "insufficient-scope", required_scope=SCOPES[tool])
    if not principal.org_id:
        raise Problem(422, "validation-error", "X-Resana-Org header is required")
    if from_core and principal.product not in (None, "niroo"):
        raise Problem(403, "forbidden", "This token is for another Resana product.")
    if principal.orgs and principal.org_id not in principal.orgs:
        raise Problem(403, "forbidden", "This token was not issued for that company.")
    found = await _business_for(rt, principal.org_id)
    if found is None:
        raise Problem(403, "forbidden")
    async with tenant_session(rt.sessionmaker, found) as session:
        business = await session.get(Business, found)
        member = await session.scalar(
            select(BusinessMember).where(
                BusinessMember.business_id == found,
                BusinessMember.resana_user_id == principal.sub,
                BusinessMember.status == "active",
            )
        )
        if business is None or member is None:
            raise Problem(403, "forbidden")
        if (
            CLASSES[tool] != "read"
            and tool not in OWN_SETTINGS
            and member.role == MemberRole.VIEWER
        ):
            raise Problem(
                403, "forbidden", "Read-only colleagues can look but not change anything."
            )
        kind = "agent" if principal.actor is ActorType.AGENT else "user"
        ctx = Ctx(
            session=session,
            rt=rt,
            actor=Actor(kind, principal.sub, principal.name or "", token),
            business=business,
            member=member,
        )
        yield ctx, replace(principal, org_id=found), _app["app"]


@asynccontextmanager
async def tool_ctx(headers: Mapping[str, str] | None, tool: str) -> AsyncIterator[Ctx]:
    async with tool_call(headers, tool) as (ctx, _, _):
        yield ctx


def problem(exc: Problem) -> dict[str, Any]:
    return {"error": exc.slug, "status": exc.status, "detail": exc.detail, **exc.extra}


async def _active_hire(ctx: Ctx, hire_id: str | None) -> HireProject | None:
    if hire_id:
        return await hires.load(ctx, hire_id)
    hire: HireProject | None = await ctx.session.scalar(
        select(HireProject)
        .where(
            HireProject.business_id == ctx.tenant, HireProject.state.in_([s.value for s in OPEN])
        )
        .order_by(HireProject.created_at.desc())
        .limit(1)
    )
    return hire


@server.tool(
    name="ask_niroo",
    description="Natural-language command or question to Niroo; creates or updates hiring projects. Outward actions still need approval.",
)
async def ask_niroo(
    text: str, ctx: Context, hire_id: str | None = None, locale: Literal["en", "fa"] = "en"
) -> dict[str, Any]:
    del locale
    if len(text) > 2000:
        return {"error": "validation-error", "detail": "text is limited to 2000 characters"}
    try:
        async with tool_ctx(ctx.headers, "ask_niroo") as c:
            flags = bias.check(text)
            hire = await _active_hire(c, hire_id)
            in_intake = hire is not None and hire.state in {HireState.INTAKE, HireState.SALARY}
            command = parse_owner(text, in_intake=in_intake)
            if command.intent is OwnerIntent.NEW_HIRE or (
                hire is None and command.intent is OwnerIntent.ANSWER
            ):
                intake = await hires.create(c, schemas.HireCreate(text=text, channel_origin="mcp"))
                return _intake_reply(intake, refused=bool(flags))
            if command.intent is OwnerIntent.ANSWER and in_intake and hire is not None:
                intake = await hires.answer_intake(c, hire, text)
                return _intake_reply(intake, refused=bool(flags))
            if hire is None:
                return {
                    "reply": "You don't have a project yet; tell me who you need to hire.",
                    "needs_input": True,
                    "actions": [],
                }
            if command.intent is OwnerIntent.HIRE:
                draft = await _hire_draft(c, hire, command.slots.get("name", ""))
                return {
                    "reply": "Recording a hire is up to you; please confirm it with the link below.",
                    "hire_id": hire.id,
                    "state": hire.state,
                    "actions": [{"kind": "record_hire", "status": "requires_human", **draft}],
                }
            if command.intent in {
                OwnerIntent.PAUSE,
                OwnerIntent.RESUME,
                OwnerIntent.STOP_COLLECTING,
                OwnerIntent.CANCEL,
            }:
                if command.intent is OwnerIntent.PAUSE:
                    await hires.set_paused(c, hire, True)
                elif command.intent is OwnerIntent.RESUME:
                    await hires.set_paused(c, hire, False)
                elif command.intent is OwnerIntent.STOP_COLLECTING:
                    await hires.stop_collecting(c, hire)
                else:
                    await hires.cancel(c, hire)
                return {
                    "reply": "Done.",
                    "hire_id": hire.id,
                    "state": hire.state,
                    "actions": [{"kind": command.intent.value, "status": "done"}],
                }
            counts = await views.hire_counts(c.session, hire.id)
            out = views.hire_out(hire, counts)
            reply = (
                f"“{hire.role_title}”: {out.next_step.text}. "
                f"{views.plural(counts.candidates, 'candidate')}, "
                f"{views.plural(counts.completed, 'finished chat')}, "
                f"{views.plural(counts.pending_approvals, 'item')} waiting for your approval."
            )
            return {
                "reply": reply,
                "hire_id": hire.id,
                "state": hire.state,
                "needs_input": False,
                "refused": bool(flags),
                "actions": [],
            }
    except Problem as exc:
        return problem(exc)


async def _hire_draft(ctx: Ctx, hire: HireProject, name: str) -> dict[str, Any]:
    draft_id = await save_requires_human_draft(
        ctx,
        action="hire",
        hire_id=hire.id,
        summary=f"Record the hire of “{name}”",
        payload={"name": name},
    )
    return {
        "draft_id": draft_id,
        "confirm_url": f"{ctx.rt.settings.web_url}/hires/{hire.id}/candidates?q={name}",
    }


def _intake_reply(intake: schemas.IntakeOut, *, refused: bool) -> dict[str, Any]:
    actions = []
    if intake.pending_action_id:
        actions.append(
            {
                "kind": "publish",
                "status": "pending_approval",
                "approval_id": intake.pending_action_id,
            }
        )
    return {
        "reply": " ".join(
            x
            for x in (intake.reply, intake.next_question.text if intake.next_question else "")
            if x
        ),
        "hire_id": intake.hire_id,
        "state": intake.state,
        "needs_input": intake.next_question is not None,
        "question": intake.next_question.model_dump() if intake.next_question else None,
        "refused": refused or bool(intake.refused),
        "actions": actions,
    }


@server.tool(
    name="get_shortlist",
    description="Shortlist of a hiring project with reasons (no phone numbers, files or transcripts)",
)
async def get_shortlist(
    hire_id: str, ctx: Context, include_rest_summary: bool = True
) -> dict[str, Any]:
    try:
        async with tool_ctx(ctx.headers, "get_shortlist") as c:
            view = await shortlists.view(c, await hires.load(c, hire_id))
            data = view.model_dump(mode="json")
            if not include_rest_summary:
                data.pop("rest_summary", None)
            return data
    except Problem as exc:
        return problem(exc)


@server.tool(
    name="search_records",
    description="Search hiring projects visible to this caller. Returns the total and links to open.",
)
async def search_records(
    ctx: Context,
    q: Annotated[str, Field(min_length=2, max_length=80)],
    limit: Annotated[int, Field(ge=1, le=20)] = 6,
) -> dict[str, Any]:
    try:
        async with tool_ctx(ctx.headers, "search_records") as c:
            filters = schemas.HireFilter(state="all", q=q)
            rows, total = await hires.search(c, filters, limit=limit)
            base = c.rt.settings.web_url.rstrip("/")
            return {
                "total": total,
                "items": [
                    {
                        "id": row.id,
                        "kind": "hire",
                        "title": row.role_title or row.id,
                        "note": "",
                        "url": f"{base}/hires/{row.id}",
                    }
                    for row in rows
                ],
            }
    except Problem as exc:
        return problem(exc)


@server.tool(
    name="list_hires",
    description=(
        "Hiring projects with state, counts and the next step. Searches and filters all projects: "
        "words of the role, location or assigned manager, one stage, city, open positions, waiting for an approval."
    ),
)
async def list_hires(
    ctx: Context,
    state: Literal[
        "active", "open", "paused", "completed", "cancelled", "closed", "all"
    ] = "active",
    q: Annotated[str | None, Field(max_length=80)] = None,
    stage: schemas.HireStateName | None = None,
    city: Annotated[str | None, Field(max_length=80)] = None,
    capacity: schemas.HireCapacity | None = None,
    pending: bool = False,
    sort: schemas.HireSort = "newest",
    limit: int = 20,
    rows_from: RowsFrom = 1,
) -> dict[str, Any]:
    try:
        async with tool_ctx(ctx.headers, "list_hires") as c:
            asked = schemas.HireFilter(
                state="all" if stage else state,
                q=q,
                stage=stage,
                city=city,
                capacity=capacity,
                pending=pending,
                sort=sort,
            )
            most = min(max(limit, 1), 50)
            rows, total = await hires.search(c, asked, first=rows_from - 1, limit=most)
            items = []
            counted = await views.counts_of(c.session, [h.id for h in rows])
            for h in rows:
                counts = counted[h.id]
                out = views.hire_out(h, counts)
                items.append(
                    {
                        "hire_id": h.id,
                        "role_title": h.role_title,
                        "city": out.city,
                        "state": h.state,
                        "headcount": h.headcount,
                        "hired_count": h.hired_count,
                        "candidates_count": counts.candidates,
                        "completed_count": counts.completed,
                        "shortlist_ready": h.shortlist_at is not None,
                        "pending_approvals": counts.pending_approvals,
                        "next_step": out.next_step.text,
                        "expires_at": h.expires_at.isoformat() if h.expires_at else None,
                    }
                )
            shown: dict[str, Any] = {"items": items, "total": total, "next_cursor": None}
            if total > len(items):
                last = rows_from - 1 + len(items)
                shown["rows_shown"] = {
                    "items": f"{rows_from} to {last} of {total}" if items else f"none of {total}"
                }
                if items and last < total:
                    shown["more"] = f"Call again with rows_from={last + 1} for the next rows."
            return shown
    except Problem as exc:
        return problem(exc)


@server.tool(
    name="set_shortlist_choice",
    description="Record interview / later / no on a shortlist item; outward follow-ups still need approval",
)
async def set_shortlist_choice(
    shortlist_item_id: str,
    choice: Literal["interview", "later", "no"],
    ctx: Context,
    note: str | None = None,
) -> dict[str, Any]:
    try:
        async with tool_ctx(ctx.headers, "set_shortlist_choice") as c:
            item = await shortlists.load_item(c, shortlist_item_id)
            result = await shortlists.choose(c, item, choice, note)
            next_actions = [a.model_dump() for a in result.next_actions]
            if choice == "interview":
                try:
                    proposal = await interviews.propose(
                        c,
                        await hires.load(c, item.hire_id),
                        schemas.ProposeIn(candidate_ids=[item.candidate_id]),
                    )
                    next_actions = [
                        {
                            "kind": "invite_batch",
                            "status": "pending_approval",
                            "approval_id": proposal.pending_action_id,
                        }
                    ]
                except Problem as exc:
                    next_actions = [{"kind": "propose_slots", "status": exc.slug}]
            return {"shortlist_item_id": item.id, "choice": choice, "next_actions": next_actions}
    except Problem as exc:
        return problem(exc)


@server.tool(
    name="get_hire",
    description=(
        "One hiring project in full: the role, what it needs, the schedule and pay it offers, "
        "its state, how many people applied and finished the chat, and what happens next."
    ),
)
async def get_hire(hire_id: str, ctx: Context) -> dict[str, Any]:
    try:
        async with tool_ctx(ctx.headers, "get_hire") as c:
            hire = await hires.load(c, hire_id)
            counts = await views.hire_counts(c.session, hire.id)
            out = views.hire_out(hire, counts).model_dump(mode="json")
            return {
                "hire_id": hire.id,
                "role_title": out["role_title"],
                "state": out["state"],
                "outcome": out["outcome"],
                "headcount": out["headcount"],
                "hired_count": out["hired_count"],
                "city": out["city"],
                "area": out["area"],
                "schedule": out["schedule"],
                "salary": out["salary"] if out["show_salary"] else None,
                "experience_min_years": out["experience_min_years"],
                "must_have": out["must_have"],
                "nice_to_have": out["nice_to_have"],
                "collecting": out["collecting"],
                "candidates_count": counts.candidates,
                "completed_count": counts.completed,
                "pending_approvals": counts.pending_approvals,
                "shortlist_ready": hire.shortlist_at is not None,
                "next_step": out["next_step"]["text"],
                "published_at": out["published_at"],
                "expires_at": out["expires_at"],
                "url": f"{c.rt.settings.web_url}/hires/{hire.id}",
            }
    except Problem as exc:
        return problem(exc)


@server.tool(
    name="get_hire_summary",
    description=(
        "How one hiring project went: the funnel from visits to hires, each channel's clicks, "
        "started and finished chats, and the time to publish, to a shortlist and to a hire."
    ),
)
async def get_hire_summary(hire_id: str, ctx: Context) -> dict[str, Any]:
    try:
        async with tool_ctx(ctx.headers, "get_hire_summary") as c:
            out = await hires.summary(c, await hires.load(c, hire_id))
            return out.model_dump(mode="json")
    except Problem as exc:
        return problem(exc)


@server.tool(
    name="get_ad",
    description=(
        "The current ad of a hiring project: its status, the fact sheet, the text for Resana, "
        "wording the fairness check flagged with an alternative, and the public link once it "
        "is approved."
    ),
)
async def get_ad(hire_id: str, ctx: Context) -> dict[str, Any]:
    try:
        async with tool_ctx(ctx.headers, "get_ad") as c:
            hire = await hires.load(c, hire_id)
            out = await ads.ad_out(c, hire, await ads.current(c, hire))
            main = out.variants.get("resana") or next(iter(out.variants.values()), None)
            return {
                "hire_id": hire.id,
                "version": out.version,
                "status": out.status,
                "title": main.title if main else None,
                "body": main.body if main else None,
                "channels": sorted(out.variants),
                "fact_sheet": out.fact_sheet,
                "screening_questions": len(out.screening_questions),
                "bias_flags": [flag.model_dump() for flag in out.checks.bias_flags],
                "waiting_for_approval": out.pending_action_id is not None,
                "public_url": out.public_url,
            }
    except Problem as exc:
        return problem(exc)


@server.tool(
    name="list_candidates",
    description=(
        "People who applied to a hiring project: display name, status, the band Niroo placed "
        "them in, where they came from and whether they finished the chat. Never a phone "
        "number, a file or a transcript. Search visible display names only with q. "
        "Filter by source, status, band or completed."
    ),
)
async def list_candidates(
    hire_id: str,
    ctx: Context,
    q: Annotated[str | None, Field(max_length=80)] = None,
    source: Annotated[str | None, Field(max_length=80)] = None,
    status: str | None = None,
    band: str | None = None,
    completed: bool | None = None,
    limit: int = 25,
    cursor: str | None = None,
) -> dict[str, Any]:
    try:
        async with tool_ctx(ctx.headers, "list_candidates") as c:
            page = await candidates.list_for_hire(
                c,
                await hires.load(c, hire_id),
                status=status,
                band=band,
                source=source,
                completed=completed,
                q=q,
                display_name_only=True,
                limit=min(max(limit, 1), 50),
                cursor=cursor,
            )
            return {
                "items": [
                    {
                        "candidate_id": item.id,
                        "display_name": item.display_name,
                        "status": item.status,
                        "band": item.band,
                        "source": item.source,
                        "channel": item.channel,
                        "completed": item.completed,
                        "has_cv": item.has_cv,
                        "assessment_pending": item.assessment_pending,
                        "applied_at": item.created_at.isoformat(),
                    }
                    for item in page.items
                ],
                "next_cursor": page.next_cursor,
            }
    except Problem as exc:
        return problem(exc)


@server.tool(
    name="list_candidate_questions",
    description=(
        "Questions candidates asked that the ad's fact sheet does not answer, with how many "
        "people asked each. answer_candidate_question takes a question id."
    ),
)
async def list_candidate_questions(
    hire_id: str, ctx: Context, waiting_only: bool = True
) -> dict[str, Any]:
    try:
        async with tool_ctx(ctx.headers, "list_candidate_questions") as c:
            rows = await ads.candidate_questions(c, await hires.load(c, hire_id))
            return {
                "items": [
                    {
                        "question_id": q.id,
                        "display_name": q.display_name,
                        "text": q.text,
                        "status": q.status,
                        "asked_count": q.asked_count,
                        "asked_at": q.created_at.isoformat(),
                    }
                    for q in rows
                    if not waiting_only or q.status == "pending_owner"
                ]
            }
    except Problem as exc:
        return problem(exc)


@server.tool(
    name="list_interviews",
    description=(
        "Interviews of the business or of one hiring project: who, when, the status "
        "(proposed, scheduled, confirmed, done, cancelled, no_show) and how often it was moved."
    ),
)
async def list_interviews(
    ctx: Context,
    hire_id: str | None = None,
    status: str | None = None,
    start: AwareDatetime | None = None,
    end: AwareDatetime | None = None,
    rows_from: RowsFrom = 1,
) -> dict[str, Any]:
    try:
        async with tool_ctx(ctx.headers, "list_interviews") as c:
            view = Rows(rows_from, 50)
            if hire_id:
                await hires.load(c, hire_id)
            rows = await interviews.listing(c, hire_id=hire_id, status=status, start=start, end=end)
            return {
                "items": [
                    {
                        "interview_id": i.id,
                        "hire_id": i.hire_id,
                        "candidate_id": i.candidate_id,
                        "display_name": i.display_name,
                        "status": i.status,
                        "kind": i.kind,
                        "starts_at": i.starts_at.isoformat() if i.starts_at else None,
                        "ends_at": i.ends_at.isoformat() if i.ends_at else None,
                        "label": i.label,
                        "proposed_slots": len(i.proposed_slots),
                        "reschedule_count": i.reschedule_count,
                    }
                    for i in view.cut("items", list(rows))
                ],
                **view.told(),
            }
    except Problem as exc:
        return problem(exc)


@server.tool(
    name="list_approvals",
    description=(
        "The approval cards waiting for the owner: what Niroo wants to do (publish the ad, "
        "send first messages, invite to interviews, send final rejections), for which project "
        "and whether this person may decide it. Nothing here approves a card: that is done in "
        "the app or the bot."
    ),
)
async def list_approvals(ctx: Context) -> dict[str, Any]:
    try:
        async with tool_ctx(ctx.headers, "list_approvals") as c:
            rows = await activity.approvals_listing(c, status="pending")
            return {
                "items": [
                    {
                        "approval_id": a.id,
                        "action": a.action,
                        "hire_id": a.hire_id,
                        "role_title": a.role_title,
                        "summary": a.summary,
                        "can_decide": a.can_decide,
                        "waiting_since": a.created_at.isoformat(),
                        "url": f"{c.rt.settings.web_url}/approvals",
                    }
                    for a in rows
                ]
            }
    except Problem as exc:
        return problem(exc)


@server.tool(
    name="list_activity",
    description=(
        "What Niroo did, newest first: each action with who did it (Niroo, the "
        "owner, a colleague) and the approval behind it."
    ),
)
async def list_activity(
    ctx: Context, hire_id: str | None = None, limit: int = 20, cursor: str | None = None
) -> dict[str, Any]:
    try:
        async with tool_ctx(ctx.headers, "list_activity") as c:
            page = await activity.listing(
                c, hire_id=hire_id, limit=min(max(limit, 1), 50), cursor=cursor
            )
            return {
                "items": [
                    {
                        "kind": a.kind,
                        "summary": a.summary,
                        "actor": a.actor,
                        "actor_name": a.actor_name,
                        "hire_id": a.hire_id,
                        "approval_id": a.approval_ref,
                        "at": a.at.isoformat(),
                    }
                    for a in page.items
                ],
                "next_cursor": page.next_cursor,
            }
    except Problem as exc:
        return problem(exc)


@server.tool(
    name="get_insights",
    description=(
        "How hiring went over the last 30, 90 or 365 days: projects filled and unfilled, the "
        "funnel from applied to hired, where candidates came from, interviews held and "
        "missed, and the median time to a shortlist and to a hire. "
        "Set staffing=true to count approved seats, active hires and shortfalls for a branch, "
        "shift or date. This requires project permission and returns no pay or individual records."
    ),
)
async def get_insights(
    ctx: Context,
    days: int = 90,
    staffing: bool = False,
    branch: Annotated[str | None, Field(min_length=1, max_length=100)] = None,
    shift: schemas.Shift | None = None,
    as_of: date | None = None,
) -> dict[str, Any]:
    if days not in PERIODS:
        return {"error": "validation-error", "detail": "days must be 30, 90 or 365"}
    try:
        async with tool_call(ctx.headers, "get_insights") as (c, principal, _):
            if (staffing or branch or shift or as_of) and not principal.has(
                "niroo.candidates:read"
            ):
                return problem(
                    Problem(403, "insufficient-scope", required_scope="niroo.candidates:read")
                )
            out = await insights.overview(c, days)
            response = out.model_dump(mode="json", exclude={"series"})
            if staffing or branch or shift or as_of:
                response["staffing"] = await workforce.staffing_totals(c, as_of, branch, shift)
            return response
    except Problem as exc:
        return problem(exc)


@server.tool(
    name="list_talent_pool",
    description=(
        "Past candidates who agreed to hear about future openings: display name, the role "
        "they applied for, the band and until when the consent lasts. Never a phone number."
    ),
)
async def list_talent_pool(ctx: Context, rows_from: RowsFrom = 1) -> dict[str, Any]:
    view = Rows(rows_from, 100)
    try:
        async with tool_ctx(ctx.headers, "list_talent_pool") as c:
            rows = await talent.listing(c)
            return {
                "items": [
                    {
                        "entry_id": e.id,
                        "candidate_id": e.candidate_id,
                        "display_name": e.display_name,
                        "role_title": e.role_title,
                        "city": e.city,
                        "band": e.band,
                        "joined_at": e.joined_at.isoformat(),
                        "expires_at": e.expires_at.isoformat(),
                        "last_invited_at": e.last_invited_at.isoformat()
                        if e.last_invited_at
                        else None,
                    }
                    for e in view.cut("items", list(rows))
                ],
                **view.told(),
            }
    except Problem as exc:
        return problem(exc)


@server.tool(
    name="get_business",
    description=(
        "The business Niroo hires for: name, city, industry, size, the tone it writes in, the "
        "plan and whether the talent pool is on."
    ),
)
async def get_business(ctx: Context) -> dict[str, Any]:
    try:
        async with tool_ctx(ctx.headers, "get_business") as c:
            out = business.business_out(c.biz)
            return {
                "business_id": out.id,
                "name": out.name,
                "city": out.city,
                "area": out.area,
                "industry": out.industry,
                "size": out.size,
                "tone": out.tone,
                "plan": out.plan,
                "status": out.status,
                "timezone": out.timezone,
                "pool_enabled": out.pool_enabled,
            }
    except Problem as exc:
        return problem(exc)


@server.tool(
    name="get_plan",
    description=(
        "The plan of the business, for its owner: project credits and when they run out, how "
        "many projects may run at once and what was used."
    ),
)
async def get_plan(ctx: Context) -> dict[str, Any]:
    try:
        async with tool_ctx(ctx.headers, "get_plan") as c:
            out = await billing.plan(c)
            return out.model_dump(mode="json", exclude={"prices"})
    except Problem as exc:
        return problem(exc)


async def _set_paused(ctx: Context, tool: str, hire_id: str, paused: bool) -> dict[str, Any]:
    try:
        async with tool_ctx(ctx.headers, tool) as c:
            hire = await hires.set_paused(c, await hires.load(c, hire_id), paused)
            counts = await views.hire_counts(c.session, hire.id)
            return {
                "hire_id": hire.id,
                "state": hire.state,
                "next_step": views.hire_out(hire, counts).next_step.text,
            }
    except Problem as exc:
        return problem(exc)


@server.tool(
    name="pause_hire",
    description=(
        "Pause a hiring project: Niroo stops taking new candidates and sending anything until "
        "it is resumed. People already in a chat can finish it."
    ),
)
async def pause_hire(hire_id: str, ctx: Context) -> dict[str, Any]:
    return await _set_paused(ctx, "pause_hire", hire_id, True)


@server.tool(
    name="resume_hire",
    description="Resume a paused hiring project from where it stopped.",
)
async def resume_hire(hire_id: str, ctx: Context) -> dict[str, Any]:
    return await _set_paused(ctx, "resume_hire", hire_id, False)


@server.tool(
    name="answer_candidate_question",
    description=(
        "Draft the employer's answer to a question candidates asked. Outward: it becomes an "
        "approval card, and only when the owner approves it is the answer sent to everyone who "
        "asked that question. add_to_fact_sheet also adds it to the ad for future candidates. "
        "Write only what the owner told you."
    ),
)
async def answer_candidate_question(
    question_id: str, answer: str, ctx: Context, add_to_fact_sheet: bool = False
) -> dict[str, Any]:
    text = " ".join(answer.split())
    if not 1 <= len(text) <= 1000:
        return {"error": "validation-error", "detail": "an answer is 1 to 1000 characters"}
    try:
        async with tool_ctx(ctx.headers, "answer_candidate_question") as c:
            flags = bias.check(text)
            if flags:
                return {
                    "error": "validation-error",
                    "detail": "the answer mentions a protected attribute; reword it",
                    "flags": [flag.attribute for flag in flags],
                }
            question = await ads.load_question(c, question_id)
            pending = await ads.propose_answer(
                c,
                question,
                schemas.CandidateQuestionAnswer(answer=text, add_to_fact_sheet=add_to_fact_sheet),
            )
            return {
                "status": "pending_approval",
                "approval_id": pending.id,
                "question_id": question.id,
                "question": question.text,
                "url": f"{c.rt.settings.web_url}/approvals",
            }
    except Problem as exc:
        return problem(exc)


class FoundCandidate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=32)
    email: str | None = Field(default=None, max_length=200)
    profile_url: str | None = Field(default=None, max_length=500, pattern=r"^https?://")
    note: str | None = Field(default=None, max_length=2000)


class FoundOn(BaseModel):
    provider: str = Field(min_length=2, max_length=30, pattern=r"^[a-z0-9-]+$")
    url: str = Field(min_length=8, max_length=1000, pattern=r"^https?://")


@server.tool(
    name="import_candidate",
    description=(
        "Bring a person who answered a hire's ad somewhere else (a job board, a messenger) into "
        "the hire: candidate is what the page showed (name, mobile, profile link, a note), "
        "source is the site and the page address. They join as a new candidate and nothing is "
        "sent to them; the same page or the same mobile never makes a second candidate. Niroo "
        "keeps a mobile, not an email. Returns the candidate id, never the mobile."
    ),
)
async def import_candidate(
    hire_id: str, candidate: FoundCandidate, source: FoundOn, ctx: Context
) -> dict[str, Any]:
    try:
        async with tool_ctx(ctx.headers, "import_candidate") as c:
            hire = await hires.load(c, hire_id)
            person, created = await imported.import_found(
                c,
                hire,
                name=candidate.name,
                phone=candidate.phone,
                profile_url=candidate.profile_url,
                note=candidate.note,
                provider=source.provider,
                url=source.url,
            )
            return {
                "candidate_id": person.id,
                "created": created,
                "display_name": person.display_name,
                "url": f"{c.rt.settings.web_url}/hires/{hire.id}/candidates",
            }
    except Problem as exc:
        return problem(exc)


class AdChannel(BaseModel):
    channel: Literal[
        "resana",
        "own_bale",
        "own_telegram",
        "divar",
        "jobinja",
        "e-estekhdam",
        "karboom",
        "jobvision",
        "irantalent",
        "boards",
    ]
    mode: Literal["companion", "guided_manual"] | None = None


@server.tool(
    name="publish_ad",
    description=(
        "Publish a hire's approved ad on more channels: Resana, the business's own Bale or "
        "Telegram channel, or a job board (Divar, Jobinja, e-Estekhdam, Karboom, JobVision, "
        "IranTalent), where the browser the business connected to Resana posts it with the "
        "business's own account (mode companion; guided_manual only when asked for). Outward: "
        "it becomes the owner's approval card, joining the card that already waits before the "
        "first publish, and nothing is posted until the owner approves."
    ),
)
async def publish_ad(hire_id: str, channels: list[AdChannel], ctx: Context) -> dict[str, Any]:
    if not 1 <= len(channels) <= 10:
        return {"error": "validation-error", "detail": "name 1 to 10 channels"}
    try:
        async with tool_ctx(ctx.headers, "publish_ad") as c:
            hire = await hires.load(c, hire_id)
            card = await hires.request_channels(
                c, hire, [(item.channel, item.mode) for item in channels]
            )
            modes = card.payload.get("modes") or {}
            return {
                "status": "pending_approval",
                "approval_id": card.id,
                "hire_id": hire.id,
                "channels": [
                    {"channel": item.channel, "mode": modes.get(item.channel)} for item in channels
                ],
                "url": f"{c.rt.settings.web_url}/approvals",
            }
    except Problem as exc:
        return problem(exc)


def http_app() -> tuple[Starlette, StreamableHTTPSessionManager]:
    app = server.streamable_http_app(
        streamable_http_path="/",
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
    return app, server.session_manager
