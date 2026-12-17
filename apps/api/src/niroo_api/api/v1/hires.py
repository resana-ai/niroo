from typing import Annotated, Literal

from fastapi import APIRouter, Header, Query, Response, status
from sqlalchemy import select

from niroo_api import schemas
from niroo_api.api.deps import biz
from niroo_api.models import HireProject, PendingAction, Publication, TrackingLink
from niroo_api.services import ads, approvals, companion, hires, kadr, views
from niroo_api.services.context import Ctx, etag
from niroo_common.pagination import decode_offset, encode_offset
from niroo_common.platform import PlatformError, PlatformUnavailable
from niroo_common.problems import Problem
from niroo_domain.autonomy import Power
from niroo_domain.intake import HireNeeds

router = APIRouter(tags=["hires"])
Reader = Annotated[Ctx, biz("niroo.hires:read")]
Writer = Annotated[Ctx, biz("niroo.hires:write")]


@router.get("/hires", summary="Hiring projects: search, filters and order over all of them")
async def list_hires(
    ctx: Reader,
    asked: Annotated[schemas.HireListQuery, Query()],
) -> schemas.HirePage:
    first = decode_offset(asked.cursor) if asked.cursor else (asked.page - 1) * asked.limit
    rows, total = await hires.search(ctx, asked, first=first, limit=asked.limit)
    counts = await views.counts_of(ctx.session, [h.id for h in rows])
    managers = await hires.managers(ctx, rows)
    after = first + len(rows)
    cities, truncated = await hires.cities(ctx, asked.state)
    return schemas.HirePage(
        items=[
            views.hire_out(h, counts[h.id], manager=managers.get(h.manager_member_id or ""))
            for h in rows
        ],
        next_cursor=encode_offset(after) if rows and after < total else None,
        total=total,
        page=first // asked.limit + 1,
        pages=max(1, -(-total // asked.limit)),
        cities=cities,
        cities_truncated=truncated,
    )


@router.post(
    "/hires",
    status_code=status.HTTP_201_CREATED,
    summary="Start a hiring project from a sentence (chat calls the same)",
)
async def create_hire(body: schemas.HireCreate, ctx: Writer) -> schemas.IntakeOut:
    return await hires.create(ctx, body)


@router.get("/hires/{hire_id}", summary="Hiring project with counts and next step")
async def get_hire(hire_id: str, ctx: Reader, response: Response) -> schemas.HireOut:
    hire = await hires.load(ctx, hire_id)
    response.headers["ETag"] = etag(hire.version)
    publish = (
        await ctx.session.scalar(
            select(PendingAction.id)
            .where(
                PendingAction.hire_id == hire.id,
                PendingAction.action == "publish",
                PendingAction.status == "pending",
            )
            .order_by(PendingAction.created_at.desc())
            .limit(1)
        )
        if hire.state == "awaiting_publish_approval"
        else None
    )
    return views.hire_out(
        hire,
        await views.hire_counts(ctx.session, hire.id),
        manager=(await hires.managers(ctx, [hire])).get(hire.manager_member_id or ""),
        with_intake=True,
        publish_action=publish,
    )


@router.patch(
    "/hires/{hire_id}", summary="Edit needs (If-Match); changes to the ad need a new approval"
)
async def patch_hire(
    hire_id: str,
    body: schemas.HirePatch,
    ctx: Writer,
    response: Response,
    if_match: Annotated[str | None, Header()] = None,
) -> schemas.HireOut:
    hire = await hires.patch(ctx, await hires.load(ctx, hire_id), body, if_match)
    response.headers["ETag"] = etag(hire.version)
    return await _updated(ctx, hire)


async def _updated(ctx: Ctx, hire: HireProject) -> schemas.HireOut:
    return views.hire_out(
        hire,
        await views.hire_counts(ctx.session, hire.id),
        manager=(await hires.managers(ctx, [hire])).get(hire.manager_member_id or ""),
    )


@router.post("/hires/{hire_id}/intake", summary="Answer the current intake question")
async def answer_intake(hire_id: str, body: schemas.IntakeAnswer, ctx: Writer) -> schemas.IntakeOut:
    return await hires.answer_intake(ctx, await hires.load(ctx, hire_id), body.answer)


@router.post("/hires/{hire_id}/cancel")
async def cancel_hire(hire_id: str, ctx: Writer) -> schemas.HireOut:
    hire = await hires.cancel(ctx, await hires.load(ctx, hire_id))
    return await _updated(ctx, hire)


@router.post("/hires/{hire_id}/pause")
async def pause_hire(hire_id: str, ctx: Writer) -> schemas.HireOut:
    hire = await hires.set_paused(ctx, await hires.load(ctx, hire_id), True)
    return await _updated(ctx, hire)


@router.post("/hires/{hire_id}/resume")
async def resume_hire(hire_id: str, ctx: Writer) -> schemas.HireOut:
    hire = await hires.set_paused(ctx, await hires.load(ctx, hire_id), False)
    return await _updated(ctx, hire)


@router.post(
    "/hires/{hire_id}/stop-collecting",
    summary="Stop new candidates; started conversations continue",
)
async def stop_collecting(hire_id: str, ctx: Writer) -> schemas.HireOut:
    hire = await hires.stop_collecting(ctx, await hires.load(ctx, hire_id))
    return await _updated(ctx, hire)


@router.post("/hires/{hire_id}/extend", summary="30-day extension (paid through billing)")
async def extend_hire(hire_id: str, ctx: Writer) -> schemas.HireOut:
    hire = await hires.extend(ctx, await hires.load(ctx, hire_id))
    return await _updated(ctx, hire)


@router.post("/hires/{hire_id}/duplicate", status_code=status.HTTP_201_CREATED)
async def duplicate_hire(hire_id: str, ctx: Writer) -> schemas.HireOut:
    clone = await hires.duplicate(ctx, await hires.load(ctx, hire_id))
    return views.hire_out(clone, await views.hire_counts(ctx.session, clone.id))


@router.get("/hires/{hire_id}/summary", summary="Funnel, times and channel performance")
async def hire_summary(hire_id: str, ctx: Reader) -> schemas.HireSummaryOut:
    return await hires.summary(ctx, await hires.load(ctx, hire_id))


@router.post(
    "/hires/{hire_id}/salary-suggestion", summary="Salary range with source, window and sample size"
)
async def salary_suggestion(hire_id: str, ctx: Writer) -> schemas.SalarySuggestionOut:
    hire = await hires.load(ctx, hire_id)
    suggestion = await hires.suggest_salary(ctx, HireNeeds.from_dict(hire.needs))
    hire.salary_suggestion = suggestion
    return schemas.SalarySuggestionOut(**suggestion)


@router.get("/hires/{hire_id}/export-to-kadr", summary="Review a private Kadr draft")
async def preview_kadr(hire_id: str, ctx: Writer) -> kadr.DraftReview:
    return kadr.review(ctx, await hires.load(ctx, hire_id))


@router.get("/hires/{hire_id}/kadr-status", summary="How the Kadr job of this project is doing")
async def kadr_status(hire_id: str, ctx: Reader) -> kadr.KadrStatus:
    return await kadr.status(ctx, await hires.load(ctx, hire_id))


@router.post("/hires/{hire_id}/export-to-kadr", summary="Confirm a reviewed private Kadr draft")
async def export_to_kadr(hire_id: str, ctx: Writer, body: kadr.Confirmation) -> kadr.Receipt:
    return await kadr.export(ctx, await hires.load(ctx, hire_id), body)


@router.get(
    "/hires/{hire_id}/ad", tags=["ads"], summary="Ad, fact sheet, channel variants and checks"
)
async def get_ad(hire_id: str, ctx: Reader, response: Response) -> schemas.AdOut:
    hire = await hires.load(ctx, hire_id)
    ad = await ads.current(ctx, hire)
    response.headers["ETag"] = etag(ad.version)
    return await ads.ad_out(ctx, hire, ad)


@router.put(
    "/hires/{hire_id}/ad", tags=["ads"], summary="Edit the ad (new version, needs approval)"
)
async def put_ad(
    hire_id: str,
    body: schemas.AdPut,
    ctx: Writer,
    response: Response,
    if_match: Annotated[str | None, Header()] = None,
) -> schemas.AdOut:
    hire = await hires.load(ctx, hire_id)
    ad = await ads.put(ctx, hire, body, if_match)
    response.headers["ETag"] = etag(ad.version)
    return await ads.ad_out(ctx, hire, ad)


@router.post(
    "/hires/{hire_id}/ad/approve",
    tags=["ads"],
    summary="Approve the ad and questions (publish permission, human only)",
)
async def approve_ad(hire_id: str, ctx: Writer) -> schemas.AdOut:
    hire = await hires.load(ctx, hire_id)
    await ads.approve(ctx, hire)
    return await ads.ad_out(ctx, hire, await ads.current(ctx, hire))


@router.post(
    "/hires/{hire_id}/ad/regenerate",
    tags=["ads"],
    summary="Rewrite with an instruction (“shorter”, “more formal”)",
)
async def regenerate_ad(hire_id: str, body: schemas.AdRegenerate, ctx: Writer) -> schemas.AdOut:
    hire = await hires.load(ctx, hire_id)
    ad = await ads.regenerate(ctx, hire, body.instruction)
    return await ads.ad_out(ctx, hire, ad)


@router.get("/hires/{hire_id}/ad/versions", tags=["ads"])
async def ad_versions(hire_id: str, ctx: Reader) -> list[schemas.AdVersionOut]:
    return await ads.versions(ctx, await hires.load(ctx, hire_id))


@router.get("/hires/{hire_id}/screening-questions", tags=["ads"])
async def get_questions(hire_id: str, ctx: Reader) -> schemas.QuestionsOut:
    return await ads.questions(ctx, await hires.load(ctx, hire_id))


@router.put(
    "/hires/{hire_id}/screening-questions",
    tags=["ads"],
    summary="Replace screening questions (3–6, re-approval)",
)
async def put_questions(
    hire_id: str, body: schemas.QuestionsPut, ctx: Writer
) -> schemas.QuestionsOut:
    return await ads.put_questions(ctx, await hires.load(ctx, hire_id), body.items)


@router.get(
    "/hires/{hire_id}/poster",
    tags=["ads"],
    summary="A4 poster with QR (PDF)",
    response_class=Response,
)
async def poster(hire_id: str, ctx: Writer, size: Literal["a4", "a5"] = "a4") -> Response:
    ctx.require_power(Power.PROJECT)
    hire = await hires.load(ctx, hire_id)
    ad = await hires.live_ad(ctx, hire.id)
    if ad is None:
        raise Problem(409, "ad-not-approved")
    qr = await ctx.session.scalar(
        select(TrackingLink).where(TrackingLink.hire_id == hire.id, TrackingLink.kind == "qr")
    )
    target = (
        f"{ctx.rt.settings.web_url}/api/v1/public/t/{qr.code}"
        if qr
        else hires.public_url(ctx, (await hires.primary_link(ctx, hire)).code)
    )
    try:
        pdf = await ctx.rt.sourcing.call(
            "POST",
            "/internal/v1/posters",
            json={
                "hire_id": hire.id,
                "size": size,
                "title": ad.variants["resana"]["title"],
                "business": ctx.biz.name,
                "facts": ad.fact_sheet,
                "url": target,
            },
            headers={"x-niroo-business": ctx.tenant},
            timeout=30,
        )
    except (PlatformError, PlatformUnavailable) as exc:
        raise Problem(503, "upstream-unavailable", "The poster can't be made right now") from exc
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="niroo-poster-{hire.id}.pdf"'},
    )


@router.get(
    "/hires/{hire_id}/candidate-questions",
    tags=["ads"],
    summary="Candidate questions the fact sheet doesn't answer",
)
async def candidate_questions(hire_id: str, ctx: Writer) -> list[schemas.CandidateQuestionOut]:
    return await ads.candidate_questions(ctx, await hires.load(ctx, hire_id))


@router.post("/candidate-questions/{question_id}/answer", tags=["ads"])
async def answer_candidate_question(
    question_id: str, body: schemas.CandidateQuestionAnswer, ctx: Writer
) -> schemas.CandidateQuestionOut:
    question = await ads.answer_question(ctx, await ads.load_question(ctx, question_id), body)
    return ads.question_out(question, "")


async def _publication_out(ctx: Ctx, pub: Publication) -> schemas.PublicationOut:
    links = (
        await ctx.session.scalars(select(TrackingLink).where(TrackingLink.publication_id == pub.id))
    ).all()
    return schemas.PublicationOut(
        id=pub.id,
        channel=pub.channel,
        mode=pub.mode,
        status=pub.status,
        url=pub.url,
        tracking_code=pub.tracking_code,
        guide=pub.guide,
        posted_at=pub.posted_at,
        error=pub.error,
        board_links=dict(pub.board_links or {}) if pub.mode == companion.COMPANION else {},
        synced_at=pub.synced_at,
        links=[
            schemas.TrackingOut(
                kind=t.kind,
                code=t.code,
                url=hires.public_url(ctx, t.code),
                clicks=t.clicks,
                starts=t.starts,
                completions=t.completions,
            )
            for t in links
        ],
    )


@router.get("/hires/{hire_id}/publications", tags=["publications"])
async def list_publications(hire_id: str, ctx: Reader) -> list[schemas.PublicationOut]:
    hire = await hires.load(ctx, hire_id)
    rows = (
        await ctx.session.scalars(
            select(Publication)
            .where(Publication.hire_id == hire.id)
            .order_by(Publication.created_at)
        )
    ).all()
    return [await _publication_out(ctx, p) for p in rows]


@router.get(
    "/hires/{hire_id}/companion",
    tags=["publications"],
    summary="What the paired browser is doing for this hire's board ads",
)
async def hire_companion(hire_id: str, ctx: Reader) -> schemas.HireCompanionOut:
    hire = await hires.load(ctx, hire_id)
    refs = set(
        (
            await ctx.session.scalars(
                select(Publication.id).where(
                    Publication.hire_id == hire.id, Publication.mode == companion.COMPANION
                )
            )
        ).all()
    )
    if not companion.available(ctx):
        return schemas.HireCompanionOut(available=False, tasks=[])
    try:
        org = companion.core_org(ctx)
        status = await ctx.rt.platform.companion_status(org)
        tasks = [t for t in await ctx.rt.platform.companion_tasks(org) if t.get("ref") in refs]
    except PlatformError, PlatformUnavailable:
        return schemas.HireCompanionOut(available=False, tasks=[])
    return schemas.HireCompanionOut(
        available=status is not None,
        status=status,
        tasks=[
            schemas.CompanionTaskOut(
                id=str(t["id"]),
                publication_id=t.get("ref"),
                kind=str(t.get("kind")),
                provider=str(t.get("provider")),
                status=str(t.get("status")),
                progress=t.get("progress"),
                attention=t.get("attention"),
                error=t.get("error"),
                created_at=t.get("created_at"),
            )
            for t in tasks
        ],
    )


@router.post(
    "/publications/{publication_id}/sync",
    tags=["publications"],
    status_code=status.HTTP_202_ACCEPTED,
    summary="Read the board ad's applicants now (the paired browser does it)",
)
async def sync_publication(publication_id: str, ctx: Writer) -> schemas.SyncOut:
    pub = await ctx.session.get(Publication, publication_id)
    if pub is None or pub.tenant_id != ctx.tenant:
        raise Problem(404, "not-found")
    try:
        task_id = await companion.request_sync(ctx, pub)
    except (PlatformError, PlatformUnavailable) as exc:
        raise Problem(503, "upstream-unavailable", "Resana Core isn't answering") from exc
    if task_id is None:
        raise Problem(
            409,
            "conflict",
            "Only a live board ad posted by your connected browser, whose applicants page is known, "
            "is read",
        )
    return schemas.SyncOut(publication_id=pub.id, queued=True, task_id=task_id)


@router.get(
    "/hires/{hire_id}/links",
    tags=["publications"],
    summary="All tracking links: web, deep links and QR",
)
async def list_links(hire_id: str, ctx: Reader) -> list[schemas.TrackingOut]:
    hire = await hires.load(ctx, hire_id)
    rows = (
        await ctx.session.scalars(
            select(TrackingLink)
            .where(TrackingLink.hire_id == hire.id)
            .order_by(TrackingLink.created_at)
        )
    ).all()
    settings = ctx.rt.settings

    def url(t: TrackingLink) -> str:
        if t.kind == "bale_deeplink":
            return f"https://ble.ir/{settings.bale_bot}?start=j_{t.code}"
        if t.kind == "telegram_deeplink":
            return f"https://t.me/{settings.telegram_bot}?start=j_{t.code}"
        if t.kind == "qr":
            return f"{settings.web_url}/api/v1/public/t/{t.code}"
        return hires.public_url(ctx, t.code)

    return [
        schemas.TrackingOut(
            kind=t.kind,
            code=t.code,
            url=url(t),
            clicks=t.clicks,
            starts=t.starts,
            completions=t.completions,
        )
        for t in rows
    ]


@router.post(
    "/hires/{hire_id}/publications",
    tags=["publications"],
    status_code=status.HTTP_201_CREATED,
    summary="Add a channel after the first publish (approval card)",
)
async def add_publication(
    hire_id: str, body: schemas.PublicationCreate, ctx: Writer
) -> schemas.ApprovalOut:
    hire = await hires.load(ctx, hire_id)
    if hires.drafting(hire):
        raise Problem(409, "ad-not-approved")
    pa = await hires.request_channels(ctx, hire, [(body.channel, body.mode)])
    return approvals.approval_out(pa, hire, can=True)


@router.post(
    "/publications/{publication_id}/mark-posted",
    tags=["publications"],
    summary="Record a guided manual post (e.g. the Divar link)",
)
async def mark_posted(
    publication_id: str, body: schemas.MarkPosted, ctx: Writer
) -> schemas.PublicationOut:
    pub = await hires.mark_posted(ctx, publication_id, body.url)
    return await _publication_out(ctx, pub)


@router.delete(
    "/publications/{publication_id}", tags=["publications"], status_code=status.HTTP_204_NO_CONTENT
)
async def remove_publication(publication_id: str, ctx: Writer) -> None:
    ctx.require_power(Power.PUBLISH)
    pub = await ctx.session.get(Publication, publication_id)
    if pub is None or pub.tenant_id != ctx.tenant:
        raise Problem(404, "not-found")
    label = approvals.channel_label(pub.channel)
    if pub.mode == companion.COMPANION:
        await companion.take_down(ctx, pub)
        summary = f"Closing the ad on {label}"
    elif (
        pub.mode == "own_channel"
        and pub.status in ("published", "removing")
        and (pub.url or pub.external_ref)
    ):
        # the sourcing worker takes the post down and marks the publication removed
        pub.status, pub.error = "removing", None
        summary = f"Taking the ad down from {label}"
    else:
        pub.status = "removed"
        pub.removed_at = ctx.now
        summary = f"Ad removed from {label}"
    ctx.emit(
        "niroo.int.publication.removed",
        pub.id,
        {"publication_id": pub.id, "hire_id": pub.hire_id, "channel": pub.channel},
    )
    await ctx.log("publication_removed", summary, hire_id=pub.hire_id)
