from datetime import datetime
from typing import Any

from sqlalchemy import select

from niroo_api import schemas
from niroo_api.db import SYSTEM_TENANT, set_tenant
from niroo_api.models import (
    AbuseReport,
    Business,
    BusinessMember,
    Candidate,
    HireProject,
    Interview,
    TrackingLink,
)
from niroo_api.services import candidates, captcha, hires, interviews, otp, talent
from niroo_api.services.context import Ctx
from niroo_common.ids import new_id
from niroo_common.problems import Problem
from niroo_domain.abuse import ANTI_FRAUD_LINE
from niroo_domain.factsheet import FactSheet
from niroo_domain.intake import EMPLOYMENT_LABELS
from niroo_domain.jalali import format_datetime
from niroo_domain.states import CANDIDATE_STATUS_TEXT, COLLECTING_CANDIDATES
from niroo_domain.text import mask_phone


async def _enter_tenant(ctx: Ctx, tenant_id: str) -> None:
    await set_tenant(ctx.session, tenant_id)
    ctx.business = await ctx.session.get(Business, tenant_id)
    ctx.member = await ctx.session.scalar(
        select(BusinessMember).where(
            BusinessMember.business_id == tenant_id, BusinessMember.role == "owner"
        )
    )


async def resolve_link(ctx: Ctx, code: str) -> tuple[TrackingLink, HireProject]:
    await set_tenant(ctx.session, SYSTEM_TENANT)
    link = await ctx.session.scalar(select(TrackingLink).where(TrackingLink.code == code.upper()))
    if link is None:
        raise Problem(404, "not-found", "We couldn't find this job ad")
    await _enter_tenant(ctx, link.tenant_id)
    hire = await ctx.session.get(HireProject, link.hire_id)
    if hire is None:
        raise Problem(404, "not-found")
    return link, hire


async def job_page(ctx: Ctx, code: str, *, count_view: bool = True) -> schemas.PublicJobOut:
    link, hire = await resolve_link(ctx, code)
    ad = await hires.live_ad(ctx, hire.id)
    if ad is None:
        raise Problem(404, "not-found", "This job ad hasn't been published yet")
    if count_view:
        link.clicks += 1
    sheet = FactSheet.from_dict(ad.fact_sheet)
    is_open = (
        hire.state in {s.value for s in COLLECTING_CANDIDATES}
        and hire.collecting
        and ctx.biz.status == "active"
    )
    settings = ctx.rt.settings
    return schemas.PublicJobOut(
        code=link.code,
        title=ad.variants.get("resana", {}).get("title", hire.role_title),
        open=is_open,
        facts=schemas.PublicFacts(
            role_title=sheet.role_title,
            business_name=sheet.business_name,
            duties=sheet.duties,
            days_hours=sheet.days_hours,
            employment_type=EMPLOYMENT_LABELS.get(sheet.employment_type or ""),
            salary=sheet.salary_text if sheet.show_salary else None,
            insurance=sheet.insurance,
            location=sheet.location_text,
            requirements=sheet.requirements,
            nice_to_have=sheet.nice_to_have,
            benefits=sheet.benefits,
            start=sheet.start,
        ),
        body=ad.variants.get("resana", {}).get("body", ""),
        bale_url=f"https://ble.ir/{settings.bale_bot}?start=j_{link.code}",
        telegram_url=f"https://t.me/{settings.telegram_bot}?start=j_{link.code}",
        anti_fraud=ANTI_FRAUD_LINE,
        published_at=hire.published_at,
    )


async def track(ctx: Ctx, code: str) -> str:
    link, _ = await resolve_link(ctx, code)
    link.clicks += 1
    settings = ctx.rt.settings
    if link.kind == "bale_deeplink":
        return f"https://ble.ir/{settings.bale_bot}?start=j_{link.code}"
    if link.kind == "telegram_deeplink":
        return f"https://t.me/{settings.telegram_bot}?start=j_{link.code}"
    primary = await hires.primary_link(ctx, await hires.load(ctx, link.hire_id))
    target = link.code if link.kind == "web" else primary.code
    return f"{settings.web_url}/j/{target}?src={link.code}"


async def apply(ctx: Ctx, code: str, body: schemas.ApplyIn) -> schemas.ApplyOut:
    captcha.verify(
        ctx.rt.settings.captcha_secret.get_secret_value(),
        body.captcha.challenge,
        body.captcha.nonce,
    )
    link, hire = await resolve_link(ctx, code)
    if ctx.biz.status != "active":
        raise Problem(409, "hire-not-active")
    if not hire.collecting:
        raise Problem(409, "hire-not-active", "This job isn't taking new applications anymore")
    candidate, resumed, token = await candidates.create_candidate(
        ctx,
        hire,
        name=body.name,
        phone=body.phone,
        channel="web",
        source=link.channel,
        added_by="self",
        link=link,
        phone_unproven=True,
    )
    return schemas.ApplyOut(
        candidate_token=token,
        conversation=candidate.conversation_ref or f"cand:{candidate.id}",
        status_url=f"{ctx.rt.settings.web_url}/c/{token}",
        resumed=resumed,
    )


async def candidate_by_token(ctx: Ctx, token: str) -> Candidate:
    await set_tenant(ctx.session, SYSTEM_TENANT)
    candidate = await candidates.by_token(ctx, token)
    await _enter_tenant(ctx, candidate.tenant_id)
    return candidate


async def _open_interview(ctx: Ctx, candidate: Candidate) -> Interview | None:
    row: Interview | None = await ctx.session.scalar(
        select(Interview)
        .where(
            Interview.candidate_id == candidate.id,
            Interview.status.in_(["proposed", "scheduled", "confirmed"]),
        )
        .order_by(Interview.created_at.desc())
        .limit(1)
    )
    return row


def interview_view(interview: Interview | None) -> dict[str, Any] | None:
    if interview is None:
        return None
    booked = interview.status in {"scheduled", "confirmed"}
    return {
        "id": interview.id,
        "status": interview.status,
        "kind": interview.kind,
        "starts_at": interview.starts_at.isoformat() if interview.starts_at else None,
        "label": format_datetime(interview.starts_at) if interview.starts_at else None,
        "place": interview.place if booked and interview.kind == "in_person" else None,
        "meeting_url": interview.meeting_url if booked else None,
        "slots": [
            {**s, "label": format_datetime(datetime.fromisoformat(s["starts_at"]))}
            for s in interview.proposed_slots
        ],
        "reschedule_left": max(0, 2 - interview.reschedule_count),
    }


async def candidate_status(ctx: Ctx, candidate: Candidate) -> schemas.PublicCandidateOut:
    session = await candidates.session_of(ctx, candidate)
    hire = await hires.load(ctx, candidate.hire_id)
    ad = await hires.live_ad(ctx, hire.id)
    total = len(ad.screening_questions) if ad else 0
    member = await talent.membership(ctx, candidate)
    return schemas.PublicCandidateOut(
        display_name=candidate.display_name or "",
        status=candidate.status,
        status_text=CANDIDATE_STATUS_TEXT[candidate.status],
        role_title=hire.role_title,
        business_name=ctx.biz.name,
        session_state=session.state,
        progress={"answered": len(session.answers), "total": total},
        interview=interview_view(await _open_interview(ctx, candidate)),
        can_withdraw=candidate.status not in {"hired", "rejected", "withdrawn", "interviewed"},
        unsubscribed=candidate.unsubscribed,
        pool_offer=member is None and talent.offerable(ctx, candidate),
        pool_until=member.expires_at if member else None,
    )


async def interview_action(
    ctx: Ctx, candidate: Candidate, action: str, slot_index: int | None = None
) -> dict[str, Any] | None:
    interview = await _open_interview(ctx, candidate)
    if interview is None:
        raise Problem(404, "not-found", "You don't have an interview booked")
    if action == "pick":
        await interviews.pick(ctx, interview, slot_index or 0)
    elif action == "confirm":
        await interviews.confirm(ctx, interview)
    elif action == "reschedule":
        await interviews.reschedule_by_candidate(ctx, interview)
    elif action == "cancel":
        await interviews.cancel_by_candidate(ctx, interview)
    return interview_view(interview if interview.status != "cancelled" else None)


async def interview_ics(ctx: Ctx, candidate: Candidate) -> str:
    interview = await _open_interview(ctx, candidate)
    if interview is None or interview.starts_at is None:
        raise Problem(404, "not-found")
    hire = await hires.load(ctx, candidate.hire_id)
    return interviews.ics(ctx, interview, hire, candidate)


async def data_request(ctx: Ctx, candidate: Candidate) -> schemas.DataRequestOut:
    if not candidate.phone_e164:
        raise Problem(
            422,
            "validation-error",
            "This request needs a mobile number on your application. Write “human” and the employer will help.",
        )
    otp_id = await otp.issue(
        ctx, phone=candidate.phone_e164, purpose="niroo.dsr", candidate_id=candidate.id
    )
    return schemas.DataRequestOut(otp_id=otp_id, masked_phone=mask_phone(candidate.phone_e164))


async def data_verify(ctx: Ctx, candidate: Candidate, body: schemas.DataVerifyIn) -> dict[str, Any]:
    await otp.verify(ctx, body.otp_id, body.code, purpose="niroo.dsr")
    if body.kind == "export":
        return {"kind": "export", "data": await candidates.export(ctx, candidate)}
    report = await candidates.erase(ctx, candidate, reason="candidate")
    return {
        "kind": "erase",
        "erased": report["erased"],
        "files_deleted": len(report["files"]),
    }


async def report(ctx: Ctx, body: schemas.ReportIn, *, reporter: str) -> AbuseReport:
    captcha.verify(
        ctx.rt.settings.captcha_secret.get_secret_value(),
        body.captcha.challenge,
        body.captcha.nonce,
    )
    link, hire = await resolve_link(ctx, body.code)
    row = AbuseReport(
        id=new_id("rep"),
        tenant_id=link.tenant_id,
        hire_id=hire.id,
        source="public",
        reporter_ref=reporter,
        reason=body.reason,
        details=body.details,
    )
    ctx.session.add(row)
    await ctx.session.flush()
    return row
