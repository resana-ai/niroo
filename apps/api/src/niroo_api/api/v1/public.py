from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Query, Request, Response, UploadFile, status
from fastapi.responses import RedirectResponse

from niroo_api import schemas
from niroo_api.api.deps import PublicCtx, client_ip, public_limit, runtime
from niroo_api.api.v1.candidates import store_file
from niroo_api.services import billing, candidates, captcha, public, talent
from niroo_api.services.context import Ctx
from niroo_common import tickets
from niroo_common.ids import new_id
from niroo_common.platform import PlatformError, PlatformUnavailable
from niroo_common.problems import Problem

router = APIRouter(prefix="/public", tags=["public"])
Limited = Annotated[None, Depends(public_limit)]


@router.get("/captcha", summary="Self-hosted proof-of-work challenge")
async def get_captcha(ctx: PublicCtx) -> schemas.CaptchaOut:
    settings = ctx.rt.settings
    return schemas.CaptchaOut(
        challenge=captcha.issue(
            settings.captcha_secret.get_secret_value(), settings.captcha_difficulty
        ),
        difficulty=settings.captcha_difficulty,
    )


@router.get(
    "/payments/zarinpal",
    status_code=status.HTTP_303_SEE_OTHER,
    response_class=RedirectResponse,
    summary="Zarinpal return address: verify the payment, grant the credit, back to billing",
)
async def zarinpal_return(
    request: Request,
    payment: str,
    authority: Annotated[str, Query(alias="Authority", max_length=80)],
    outcome: Annotated[str, Query(alias="Status", max_length=10)],
    _: Limited,
) -> RedirectResponse:
    rt = runtime(request)
    paid = await billing.settle(rt, payment, authority, outcome)
    return RedirectResponse(
        f"{rt.settings.web_url}/settings/billing?paid={1 if paid else 0}",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.get("/jobs/{code}", summary="Published fact sheet of an ad (no exact address)")
async def get_job(code: str, ctx: PublicCtx) -> schemas.PublicJobOut:
    return await public.job_page(ctx, code)


@router.get(
    "/t/{code}",
    status_code=status.HTTP_307_TEMPORARY_REDIRECT,
    response_class=RedirectResponse,
    summary="Count a tracking-link or QR click and redirect",
)
async def track(code: str, ctx: PublicCtx) -> RedirectResponse:
    return RedirectResponse(
        await public.track(ctx, code), status_code=status.HTTP_307_TEMPORARY_REDIRECT
    )


@router.post(
    "/apply/{code}",
    status_code=status.HTTP_201_CREATED,
    summary="Start a candidate's web conversation (captcha)",
)
async def apply(code: str, body: schemas.ApplyIn, ctx: PublicCtx, _: Limited) -> schemas.ApplyOut:
    return await public.apply(ctx, code, body)


@router.get("/candidates/{token}", summary="Candidate's own status page")
async def candidate_status(token: str, ctx: PublicCtx) -> schemas.PublicCandidateOut:
    candidate = await public.candidate_by_token(ctx, token)
    return await public.candidate_status(ctx, candidate)


@router.post(
    "/candidates/{token}/messages",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Candidate web chat message (HTTP fallback of the WebSocket)",
)
async def candidate_message(
    token: str, body: schemas.PublicMessageIn, ctx: PublicCtx
) -> dict[str, Any]:
    candidate = await public.candidate_by_token(ctx, token)
    try:
        result: dict[str, Any] = await ctx.rt.chat.call(
            "POST",
            "/internal/v1/web-turns",
            json={
                "turn_id": new_id("turn"),
                "party": "candidate",
                "conversation": candidate.conversation_ref or f"cand:{candidate.id}",
                "candidate_id": candidate.id,
                "business_id": candidate.tenant_id,
                "text": body.text,
                "action": body.action,
            },
            timeout=50,
        )
    except (PlatformError, PlatformUnavailable) as exc:
        raise Problem(503, "upstream-unavailable") from exc
    return result


@router.post(
    "/candidates/{token}/chat-ticket",
    status_code=status.HTTP_201_CREATED,
    summary="Short-lived ticket for the live chat WebSocket",
)
async def candidate_chat_ticket(token: str, ctx: PublicCtx) -> schemas.ChatTicketOut:
    candidate = await public.candidate_by_token(ctx, token)
    return chat_ticket(
        ctx,
        conversation=candidate.conversation_ref or f"cand:{candidate.id}",
        party="candidate",
        business_id=candidate.tenant_id,
        subject=candidate.id,
    )


def chat_ticket(
    ctx: Ctx, *, conversation: str, party: str, business_id: str, subject: str
) -> schemas.ChatTicketOut:
    settings = ctx.rt.settings
    ttl = 900
    ticket = tickets.issue(
        settings.chat_ticket_secret.get_secret_value(),
        conversation=conversation,
        party=party,
        business_id=business_id,
        subject=subject,
        ttl=ttl,
    )
    base = settings.chat_public_url.rstrip("/")
    ws_base = base.replace("https://", "wss://").replace("http://", "ws://")
    return schemas.ChatTicketOut(
        ticket=ticket,
        conversation=conversation,
        ws_url=f"{ws_base}/v1/chat/ws",
        poll_url=f"{base}/v1/chat/poll",
        expires_in=ttl,
    )


@router.post(
    "/candidates/{token}/uploads",
    status_code=status.HTTP_201_CREATED,
    summary="Upload a CV or certificate photo (≤10 MB)",
)
async def candidate_upload(
    token: str, ctx: PublicCtx, file: Annotated[UploadFile, File()]
) -> schemas.StatusOut:
    candidate = await public.candidate_by_token(ctx, token)
    await store_file(ctx, candidate, file)
    await candidates.record_message(ctx, candidate, "in", f"[File: {file.filename}]")
    return schemas.StatusOut(status="stored")


@router.get("/candidates/{token}/interview", summary="Time, address or link of the interview")
async def candidate_interview(token: str, ctx: PublicCtx) -> dict[str, Any] | None:
    candidate = await public.candidate_by_token(ctx, token)
    return public.interview_view(await public._open_interview(ctx, candidate))


@router.get("/candidates/{token}/interview/ics", response_class=Response)
async def candidate_ics(token: str, ctx: PublicCtx) -> Response:
    candidate = await public.candidate_by_token(ctx, token)
    return Response(
        content=await public.interview_ics(ctx, candidate),
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="niroo-interview.ics"'},
    )


@router.post("/candidates/{token}/interview/pick", summary="Pick one of the proposed times")
async def candidate_pick(token: str, body: schemas.PickIn, ctx: PublicCtx) -> dict[str, Any] | None:
    candidate = await public.candidate_by_token(ctx, token)
    return await public.interview_action(ctx, candidate, "pick", body.slot_index)


@router.post("/candidates/{token}/interview/confirm", summary="“I'll be there”")
async def candidate_confirm(token: str, ctx: PublicCtx) -> dict[str, Any] | None:
    return await public.interview_action(
        ctx, await public.candidate_by_token(ctx, token), "confirm"
    )


@router.post(
    "/candidates/{token}/interview/reschedule", summary="Ask for other times (at most twice)"
)
async def candidate_reschedule(token: str, ctx: PublicCtx) -> dict[str, Any] | None:
    return await public.interview_action(
        ctx, await public.candidate_by_token(ctx, token), "reschedule"
    )


@router.post("/candidates/{token}/interview/cancel")
async def candidate_cancel(token: str, ctx: PublicCtx) -> dict[str, Any] | None:
    return await public.interview_action(ctx, await public.candidate_by_token(ctx, token), "cancel")


@router.post("/candidates/{token}/withdraw")
async def candidate_withdraw(token: str, ctx: PublicCtx) -> schemas.StatusOut:
    candidate = await public.candidate_by_token(ctx, token)
    await candidates.withdraw(ctx, candidate)
    return schemas.StatusOut(status=candidate.status)


@router.post("/candidates/{token}/unsubscribe", summary="Stop non-essential messages")
async def candidate_unsubscribe(token: str, ctx: PublicCtx) -> schemas.StatusOut:
    candidate = await public.candidate_by_token(ctx, token)
    candidate.unsubscribed = True
    await talent.leave(ctx, candidate)
    return schemas.StatusOut(status="unsubscribed")


@router.post(
    "/candidates/{token}/pool",
    summary="Join or leave the business's talent pool (separate consent, 12 months at most)",
)
async def candidate_pool(
    token: str, body: schemas.PoolAnswerIn, ctx: PublicCtx
) -> schemas.PoolAnswerOut:
    return await talent.answer(ctx, await public.candidate_by_token(ctx, token), body.join)


@router.post(
    "/candidates/{token}/human-review",
    status_code=status.HTTP_201_CREATED,
    summary="Ask a human to review the decision",
)
async def candidate_review(
    token: str, body: schemas.PublicMessageIn, ctx: PublicCtx
) -> schemas.StatusOut:
    candidate = await public.candidate_by_token(ctx, token)
    await candidates.handoff(
        ctx,
        candidate,
        message=body.text,
        kind="decision_review" if candidate.status == "rejected" else "human_contact",
    )
    return schemas.StatusOut(status="sent")


@router.post(
    "/candidates/{token}/data-request",
    status_code=status.HTTP_201_CREATED,
    summary="Export or erase my data — sends an SMS code",
)
async def candidate_data_request(
    token: str, body: schemas.DataRequestIn, ctx: PublicCtx, _: Limited
) -> schemas.DataRequestOut:
    del body
    return await public.data_request(ctx, await public.candidate_by_token(ctx, token))


@router.post(
    "/candidates/{token}/data-request/verify",
    summary="Verify the SMS code and run the export or erasure",
)
async def candidate_data_verify(
    token: str, body: schemas.DataVerifyIn, ctx: PublicCtx, _: Limited
) -> dict[str, Any]:
    return await public.data_verify(ctx, await public.candidate_by_token(ctx, token), body)


@router.post(
    "/reports", status_code=status.HTTP_201_CREATED, summary="Report a suspicious ad (captcha)"
)
async def report(
    body: schemas.ReportIn, ctx: PublicCtx, request: Request, _: Limited
) -> schemas.StatusOut:
    row = await public.report(ctx, body, reporter=client_ip(request))
    return schemas.StatusOut(status="received", detail=row.id)
