from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Header, Query, Response, status

from niroo_api import schemas
from niroo_api.api.deps import biz
from niroo_api.services import candidates, hires, interviews, shortlists, views
from niroo_api.services.context import Ctx, etag

router = APIRouter()
CandRead = Annotated[Ctx, biz("niroo.candidates:read")]
CandWrite = Annotated[Ctx, biz("niroo.candidates:write")]
Decide = Annotated[Ctx, biz("niroo.decisions:write")]
IntRead = Annotated[Ctx, biz("niroo.interviews:read")]
IntWrite = Annotated[Ctx, biz("niroo.interviews:write")]


@router.get("/hires/{hire_id}/shortlist", tags=["shortlist"], summary="Shortlist with reasons")
async def get_shortlist(hire_id: str, ctx: CandRead) -> schemas.ShortlistOut:
    return await shortlists.view(ctx, await hires.load(ctx, hire_id))


@router.post(
    "/hires/{hire_id}/shortlist/refresh",
    tags=["shortlist"],
    summary="Build or refresh the shortlist now (even before quorum)",
)
async def refresh_shortlist(hire_id: str, ctx: CandWrite) -> schemas.ShortlistOut:
    ctx.require_power(None)
    hire = await hires.load(ctx, hire_id)
    await shortlists.build(ctx, hire)
    return await shortlists.view(ctx, hire)


@router.post(
    "/shortlist-items/{item_id}/choice", tags=["shortlist"], summary="interview / later / no"
)
async def choose(item_id: str, body: schemas.ChoiceIn, ctx: CandWrite) -> schemas.ChoiceOut:
    return await shortlists.choose(
        ctx, await shortlists.load_item(ctx, item_id), body.choice, body.note
    )


@router.post(
    "/candidates/{candidate_id}/decisions",
    tags=["decisions"],
    status_code=status.HTTP_201_CREATED,
    summary="advance / reject / hire — reject and hire only with a human token",
)
async def decide(candidate_id: str, body: schemas.DecisionIn, ctx: Decide) -> schemas.DecisionOut:
    candidate = await candidates.load(ctx, candidate_id)
    await hires.load(ctx, candidate.hire_id)
    return await shortlists.decide(ctx, candidate, body)


@router.post(
    "/decisions/{decision_id}/undo", tags=["decisions"], summary="Undo an advance within 10 minutes"
)
async def undo_decision(decision_id: str, ctx: Decide) -> schemas.StatusOut:
    await shortlists.undo(ctx, await shortlists.load_decision(ctx, decision_id))
    return schemas.StatusOut(status="undone")


@router.get(
    "/hires/{hire_id}/rejections/preview",
    tags=["decisions"],
    summary="Final rejection list with each message",
)
async def rejections_preview(hire_id: str, ctx: Decide) -> schemas.RejectionPreviewOut:
    return await shortlists.preview(ctx, await hires.load(ctx, hire_id))


@router.post(
    "/hires/{hire_id}/rejections/confirm",
    tags=["decisions"],
    summary="Owner confirms the final rejection list (human only)",
)
async def rejections_confirm(
    hire_id: str, body: schemas.RejectionConfirmIn, ctx: Decide
) -> schemas.RejectionConfirmOut:
    return await shortlists.confirm_rejections(
        ctx, await hires.load(ctx, hire_id), body.candidate_ids
    )


@router.get("/interviews", tags=["interviews"])
async def list_interviews(
    ctx: IntRead,
    hire_id: str | None = None,
    status_: Annotated[str | None, Query(alias="status")] = None,
    from_: Annotated[datetime | None, Query(alias="from")] = None,
    to: datetime | None = None,
) -> list[schemas.InterviewOut]:
    return await interviews.listing(ctx, hire_id=hire_id, status=status_, start=from_, end=to)


@router.post(
    "/interviews",
    tags=["interviews"],
    status_code=status.HTTP_201_CREATED,
    summary="Schedule an interview at a fixed time",
)
async def create_interview(
    body: schemas.InterviewCreate, ctx: IntWrite, response: Response
) -> schemas.InterviewOut:
    interview = await interviews.create(ctx, body)
    candidate = await candidates.load(ctx, interview.candidate_id)
    response.headers["ETag"] = etag(interview.version)
    return views.interview_out(interview, candidate.display_name)


@router.patch(
    "/interviews/{interview_id}",
    tags=["interviews"],
    summary="Move or cancel an interview (If-Match)",
)
async def patch_interview(
    interview_id: str,
    body: schemas.InterviewPatch,
    ctx: IntWrite,
    response: Response,
    if_match: Annotated[str | None, Header()] = None,
) -> schemas.InterviewOut:
    interview = await interviews.patch(
        ctx, await interviews.load(ctx, interview_id), body, if_match
    )
    candidate = await candidates.load(ctx, interview.candidate_id)
    response.headers["ETag"] = etag(interview.version)
    return views.interview_out(interview, candidate.display_name)


@router.post(
    "/hires/{hire_id}/interview-slots/propose",
    tags=["interviews"],
    status_code=status.HTTP_201_CREATED,
    summary="Propose 3 times per chosen candidate (batch approval card)",
)
async def propose(hire_id: str, body: schemas.ProposeIn, ctx: IntWrite) -> schemas.ProposeOut:
    return await interviews.propose(ctx, await hires.load(ctx, hire_id), body)


@router.post(
    "/interviews/{interview_id}/outcome", tags=["interviews"], summary="Attended or no-show"
)
async def interview_outcome(
    interview_id: str, body: schemas.OutcomeIn, ctx: IntWrite
) -> schemas.InterviewOut:
    interview = await interviews.outcome(ctx, await interviews.load(ctx, interview_id), body)
    candidate = await candidates.load(ctx, interview.candidate_id)
    return views.interview_out(interview, candidate.display_name)


@router.get("/interviews/{interview_id}/ics", tags=["interviews"], response_class=Response)
async def interview_ics(interview_id: str, ctx: IntWrite) -> Response:
    interview = await interviews.load(ctx, interview_id)
    candidate = await candidates.load(ctx, interview.candidate_id)
    hire = await hires.load(ctx, interview.hire_id)
    body = interviews.ics(ctx, interview, hire, candidate)
    return Response(
        content=body,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{interview.id}.ics"'},
    )
