"""The hire record Pazira prepares the first day from, kept in Resana Core.

Core gets it only after the hired person agrees: the "hired" message asks, and the answer is a
grant for ``pazira.onboarding`` on ``hire:niroo:<candidate>`` that Core checks on every read.
"""

from sqlalchemy import select

from niroo_api.models import Candidate, Decision, HireProject
from niroo_api.services.companion import core_org
from niroo_api.services.context import Ctx
from niroo_api.services.messaging import Buttons
from niroo_common.platform import PlatformError, PlatformUnavailable
from niroo_common.problems import Problem
from niroo_common.telemetry import get_logger
from niroo_domain.intake import HireNeeds
from niroo_domain.states import CandidateStatus

log = get_logger("niroo.api.hire_records")

PURPOSE = "pazira.onboarding"


def buttons(candidate_id: str) -> Buttons:
    """An old message must never approve a different application in the same chat."""
    return [
        [
            {"text": "Yes, share them", "data": f"onboard:yes:{candidate_id}"},
            {"text": "No, thanks", "data": f"onboard:no:{candidate_id}"},
        ]
    ]


def question(business: str) -> str:
    return (
        f"To prepare your first day, may {business} use your name, mobile number, job and start date in "
        "Resana Pazira? This is optional."
    )


def offerable(ctx: Ctx, candidate: Candidate) -> bool:
    if candidate.claimed_phone_hash:  # Core would record the hire for whoever owns the number
        return False
    return bool(ctx.rt.settings.resana and candidate.phone_e164 and candidate.full_name)


async def share(ctx: Ctx, candidate: Candidate, hire: HireProject) -> None:
    await ctx.session.refresh(candidate, with_for_update=True)
    if candidate.status != CandidateStatus.HIRED or not offerable(ctx, candidate):
        raise Problem(409, "invalid-state-transition", "There is nothing to share for this person.")
    decision = await ctx.session.scalar(
        select(Decision)
        .where(
            Decision.candidate_id == candidate.id,
            Decision.hire_id == hire.id,
            Decision.type == "hire",
            Decision.undone_at.is_(None),
        )
        .with_for_update()
    )
    if decision is None:
        raise Problem(409, "invalid-state-transition", "This hiring decision is no longer active.")
    if decision.onboarding_shared_at is not None:
        return
    org = core_org(ctx)
    try:
        grant = await ctx.rt.platform.grant(
            candidate_id=candidate.id,
            phone=str(candidate.phone_e164),
            purpose=PURPOSE,
            tenant=org,
            kind="hire",
            idempotency_key=f"niroo-onboard-{decision.id}",
        )
        if not grant.get("id"):  # no recorded consent, no record of the hire
            raise PlatformError(502, "Core answered without a consent id")  # noqa: TRY301
        await ctx.rt.platform.put_hire(
            candidate.id,
            {
                "name": candidate.full_name,
                "mobile": candidate.phone_e164,
                "position_title": hire.role_title,
                "employment_type": HireNeeds.from_dict(hire.needs).schedule.employment_type,
                "start_date": decision.start_date.isoformat() if decision.start_date else None,
                "consent_grant_id": grant["id"],
            },
            org=org,
        )
    except (PlatformError, PlatformUnavailable) as exc:
        log.warning("hire.not_recorded", candidate_id=candidate.id, error=str(exc))
        raise Problem(
            503,
            "upstream-unavailable",
            "Your details could not be shared just now. Press the button again later.",
        ) from exc
    decision.onboarding_shared_at = ctx.now
    await ctx.log(
        "hire_shared",
        f"{candidate.display_name} agreed to share their details for the first day",
        hire_id=hire.id,
    )
