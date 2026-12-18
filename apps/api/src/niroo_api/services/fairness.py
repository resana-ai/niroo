import hashlib
import hmac
from collections import Counter
from datetime import timedelta
from typing import Any

from sqlalchemy import func, select

from niroo_api import schemas
from niroo_api.db import SYSTEM_TENANT, set_tenant
from niroo_api.models import (
    Candidate,
    FairnessCheck,
    Feedback,
    HireProject,
    JobAd,
    ScreeningSession,
)
from niroo_api.services.context import Ctx
from niroo_common.ids import new_id
from niroo_common.kv import first_time
from niroo_common.problems import Problem
from niroo_common.telemetry import business_gauge, get_logger
from niroo_domain import fairness
from niroo_domain.screening import QuestionSpec

log = get_logger("niroo.api.fairness")
FLIPS = business_gauge(
    "niroo_fairness_flips", "Assessments that changed when a protected attribute was added"
)
SAMPLED = business_gauge("niroo_fairness_sampled", "Screenings in the latest fairness check")
CHECK_EVERY = timedelta(days=7)
SAMPLE = 200
SURVEY_KIND = "candidate_fairness"
SURVEY_MIN_SAMPLE = 20


async def _questions(ctx: Ctx, hire_id: str, version: int) -> list[QuestionSpec]:
    ad = await ctx.session.scalar(
        select(JobAd)
        .where(JobAd.hire_id == hire_id, JobAd.version <= version)
        .order_by(JobAd.version.desc())
        .limit(1)
    )
    return [QuestionSpec.from_dict(q) for q in ad.screening_questions] if ad else []


async def run_check(ctx: Ctx, sample: int = SAMPLE) -> FairnessCheck:
    await set_tenant(ctx.session, SYSTEM_TENANT)
    rows = (
        await ctx.session.execute(
            select(ScreeningSession, Candidate.hire_id, HireProject.role_title)
            .join(Candidate, Candidate.id == ScreeningSession.candidate_id)
            .join(HireProject, HireProject.id == Candidate.hire_id)
            .where(ScreeningSession.state == "completed")
            .order_by(ScreeningSession.completed_at.desc())
            .limit(sample)
        )
    ).all()
    perturbations = 0
    details: list[dict[str, Any]] = []
    by_attribute: Counter[str] = Counter()
    sampled = 0
    for session, hire_id, role_title in rows:
        questions = await _questions(ctx, hire_id, session.ad_version)
        texts = {
            str(a["question_id"]): str(a["text"])
            for a in session.answers
            if a.get("question_id") and a.get("text")
        }
        if not questions or not texts:
            continue
        sampled += 1
        check = fairness.counterfactual(questions, texts, role_title=role_title)
        perturbations += check.perturbations
        for flip in check.flips:
            by_attribute[flip.attribute] += 1
            details.append({"hire_id": hire_id, **flip.to_dict()})
    row = FairnessCheck(
        id=new_id("fair"),
        run_at=ctx.now,
        sampled=sampled,
        perturbations=perturbations,
        flips=len(details),
        by_attribute=dict(by_attribute),
        details=details[:200],
    )
    ctx.session.add(row)
    await ctx.session.flush()
    publish(row)
    log.info("fairness.checked", sampled=sampled, perturbations=perturbations, flips=len(details))
    return row


def publish(row: FairnessCheck | None) -> None:
    FLIPS.set(row.flips if row else 0)
    SAMPLED.set(row.sampled if row else 0)


async def latest(ctx: Ctx) -> FairnessCheck | None:
    await set_tenant(ctx.session, SYSTEM_TENANT)
    row: FairnessCheck | None = await ctx.session.scalar(
        select(FairnessCheck).order_by(FairnessCheck.run_at.desc()).limit(1)
    )
    return row


async def weekly(ctx: Ctx) -> int:
    last = await latest(ctx)
    if last is not None and ctx.now - last.run_at < CHECK_EVERY:
        publish(last)
        return 0
    await run_check(ctx)
    return 1


async def checks(ctx: Ctx, limit: int = 10) -> list[schemas.FairnessCheckOut]:
    await set_tenant(ctx.session, SYSTEM_TENANT)
    rows = (
        await ctx.session.scalars(
            select(FairnessCheck).order_by(FairnessCheck.run_at.desc()).limit(limit)
        )
    ).all()
    return [schemas.FairnessCheckOut.model_validate(r) for r in rows]


def _voter(ctx: Ctx, candidate_id: str, hire_id: str) -> str:
    secret = ctx.rt.settings.link_secret.get_secret_value().encode()
    return hmac.new(secret, f"survey:{hire_id}:{candidate_id}".encode(), hashlib.sha256).hexdigest()


async def record_survey(ctx: Ctx, candidate: Candidate, score: int) -> bool:
    if not 1 <= score <= 5:
        raise Problem(422, "validation-error", "The score must be between 1 and 5")
    key = f"survey:candidate:{_voter(ctx, candidate.id, candidate.hire_id)}"
    if not await first_time(ctx.rt.kv, key, ttl=int(timedelta(days=60).total_seconds())):
        return False
    ctx.session.add(
        Feedback(
            id=new_id("fb"),
            tenant_id=ctx.tenant,
            kind=SURVEY_KIND,
            hire_id=None,
            score=score,
            anonymous=True,
        )
    )
    return True


async def survey(ctx: Ctx) -> schemas.FairnessSurveyOut:
    await set_tenant(ctx.session, SYSTEM_TENANT)
    rows = (
        await ctx.session.execute(
            select(Feedback.score, func.count())
            .where(Feedback.kind == SURVEY_KIND)
            .group_by(Feedback.score)
        )
    ).all()
    counts = {int(score): int(count) for score, count in rows}
    total = sum(counts.values())
    if total < SURVEY_MIN_SAMPLE:
        return schemas.FairnessSurveyOut(
            responses=total, minimum=SURVEY_MIN_SAMPLE, average=None, distribution=None
        )
    return schemas.FairnessSurveyOut(
        responses=total,
        minimum=SURVEY_MIN_SAMPLE,
        average=round(sum(s * c for s, c in counts.items()) / total, 2),
        distribution={str(s): counts.get(s, 0) for s in range(1, 6)},
    )
