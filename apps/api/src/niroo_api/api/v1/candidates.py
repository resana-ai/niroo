from typing import Annotated

from fastapi import APIRouter, File, Form, Query, UploadFile, status

from niroo_api import schemas
from niroo_api.api.deps import biz
from niroo_api.models import Candidate
from niroo_api.services import candidates, hires, views
from niroo_api.services.context import Ctx
from niroo_common.pagination import Page
from niroo_common.platform import PlatformError, PlatformUnavailable
from niroo_common.problems import Problem
from niroo_domain.autonomy import MemberRole

router = APIRouter(tags=["candidates"])
Reader = Annotated[Ctx, biz("niroo.candidates:read")]
Writer = Annotated[Ctx, biz("niroo.candidates:write")]
MAX_FILE = 10 * 1024 * 1024
FILE_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "image/jpeg",
    "image/png",
    "image/webp",
}


async def _owned(ctx: Ctx, candidate_id: str) -> Candidate:
    candidate = await candidates.load(ctx, candidate_id)
    await hires.load(ctx, candidate.hire_id)
    return candidate


@router.get("/hires/{hire_id}/candidates", summary="Candidates with status and summary")
async def list_candidates(
    hire_id: str,
    ctx: Reader,
    status_: Annotated[str | None, Query(alias="status")] = None,
    band: str | None = None,
    source: str | None = None,
    completed: bool | None = None,
    q: Annotated[str | None, Query(max_length=80)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: str | None = None,
) -> Page[schemas.CandidateListItem]:
    hire = await hires.load(ctx, hire_id)
    return await candidates.list_for_hire(
        ctx,
        hire,
        status=status_,
        band=band,
        source=source,
        completed=completed,
        q=q,
        limit=limit,
        cursor=cursor,
    )


@router.post(
    "/hires/{hire_id}/candidates",
    status_code=status.HTTP_201_CREATED,
    summary="Add a walk-in or phone candidate (SMS link goes to an approval card)",
)
async def add_candidate(
    hire_id: str, body: schemas.CandidateCreate, ctx: Writer
) -> schemas.CandidateCreateOut:
    return await candidates.add_manual(ctx, await hires.load(ctx, hire_id), body)


@router.post(
    "/hires/{hire_id}/forwards",
    status_code=status.HTTP_201_CREATED,
    summary="Register a CV or message the owner forwarded",
)
async def forward(
    hire_id: str,
    ctx: Writer,
    name: Annotated[str, Form(min_length=2, max_length=120)],
    phone: Annotated[str | None, Form(max_length=20)] = None,
    note: Annotated[str | None, Form(max_length=2000)] = None,
    file: Annotated[UploadFile | None, File()] = None,
) -> schemas.CandidateListItem:
    hire = await hires.load(ctx, hire_id)
    ctx.require_power(None)
    candidate, _, _ = await candidates.create_candidate(
        ctx, hire, name=name, phone=phone, channel="web", source="forward", added_by="owner"
    )
    if file is not None:
        await store_file(ctx, candidate, file)
    if note:
        await candidates.add_note(ctx, candidate, note)
    await ctx.log(
        "candidate_forwarded",
        f"Forwarded CV added: {candidate.display_name}",
        hire_id=hire.id,
    )
    return views.candidate_item(candidate)


async def store_file(ctx: Ctx, candidate: Candidate, file: UploadFile) -> None:
    content = await file.read()
    if len(content) > MAX_FILE:
        raise Problem(413, "media-too-large", "Files can be up to 10 MB")
    content_type = file.content_type or "application/octet-stream"
    if content_type not in FILE_TYPES:
        raise Problem(422, "validation-error", "Only PDF, DOCX or image files")
    try:
        stored = await ctx.rt.sourcing.call(
            "POST",
            "/internal/v1/files",
            files={"file": (file.filename or "cv", content, content_type)},
            data={"candidate_id": candidate.id, "kind": "cv"},
            headers={"x-niroo-business": ctx.tenant},
            timeout=40,
        )
    except (PlatformError, PlatformUnavailable) as exc:
        raise Problem(503, "upstream-unavailable", "The file can't be stored right now") from exc
    candidate.cv_file_key = stored["key"]
    candidate.cv_file_name = file.filename
    candidate.extraction = stored.get("extraction")


@router.get(
    "/candidates/{candidate_id}", summary="Full profile: answers, CV, evidence and timeline"
)
async def get_candidate(candidate_id: str, ctx: Reader) -> schemas.CandidateDetail:
    return await candidates.detail(ctx, await _owned(ctx, candidate_id))


@router.get(
    "/candidates/{candidate_id}/transcript",
    summary="Whole conversation including voice transcripts",
)
async def get_transcript(candidate_id: str, ctx: Writer) -> list[schemas.TranscriptItem]:
    if ctx.role is MemberRole.VIEWER:
        raise Problem(403, "forbidden")
    return await candidates.transcript(ctx, await _owned(ctx, candidate_id))


@router.get(
    "/candidates/{candidate_id}/files/{file_id}",
    summary="Short-lived signed link to a file (5 minutes, audited)",
)
async def get_file(candidate_id: str, file_id: str, ctx: Writer) -> schemas.FileLinkOut:
    if ctx.role is MemberRole.VIEWER:
        raise Problem(
            403,
            "forbidden",
            "Read-only colleagues don't open candidates' files, which carry their contact details.",
        )
    candidate = await _owned(ctx, candidate_id)
    if candidate.cv_file_key != file_id:
        raise Problem(404, "not-found")
    try:
        result = await ctx.rt.sourcing.call(
            "GET", f"/internal/v1/files/{file_id}/url", headers={"x-niroo-business": ctx.tenant}
        )
    except (PlatformError, PlatformUnavailable) as exc:
        raise Problem(503, "upstream-unavailable") from exc
    await ctx.log(
        "file_viewed", f"{candidate.display_name}'s file was viewed", hire_id=candidate.hire_id
    )
    return schemas.FileLinkOut(url=result["url"], expires_in=300)


@router.post(
    "/candidates/{candidate_id}/notes",
    status_code=status.HTTP_201_CREATED,
    summary="Private owner note (never reaches the model)",
)
async def add_note(candidate_id: str, body: schemas.NoteIn, ctx: Writer) -> schemas.NoteOut:
    note = await candidates.add_note(ctx, await _owned(ctx, candidate_id), body.body)
    return schemas.NoteOut(
        id=note.id,
        author_name=note.author_name,
        body=note.body,
        created_at=note.created_at or ctx.now,
    )


@router.post(
    "/candidates/{candidate_id}/messages",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Free message from the owner, labelled “Message from …”",
)
async def send_message(
    candidate_id: str, body: schemas.MessageIn, ctx: Writer
) -> schemas.StatusOut:
    message = await candidates.owner_message(ctx, await _owned(ctx, candidate_id), body.text)
    return schemas.StatusOut(status="queued" if message else "skipped")


@router.delete(
    "/candidates/{candidate_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a candidate (audited)",
)
async def delete_candidate(candidate_id: str, ctx: Writer) -> None:
    ctx.require_owner()
    await candidates.erase(ctx, await _owned(ctx, candidate_id), reason="owner")
