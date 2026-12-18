from collections import Counter
from datetime import datetime, time
from zoneinfo import ZoneInfo

from sqlalchemy import select

from niroo_api import schemas
from niroo_api.models import Candidate, HireProject, Interview, ShortlistItem
from niroo_api.services.context import Ctx
from niroo_domain import insights as rules
from niroo_domain.assessment import Band
from niroo_domain.states import DRAFTING, CandidateStatus, InterviewStatus, Outcome


async def overview(ctx: Ctx, days: int) -> schemas.InsightsOut:
    zone = ZoneInfo(ctx.biz.timezone)
    starts = rules.buckets(ctx.now.astimezone(zone).date(), days)
    since = datetime.combine(starts[0], time.min, zone)
    candidates = (
        await ctx.session.execute(
            select(
                Candidate.id,
                Candidate.created_at,
                Candidate.completed_at,
                Candidate.status,
                Candidate.band,
                Candidate.source,
            ).where(Candidate.created_at >= since)
        )
    ).all()
    shortlisted = set(
        await ctx.session.scalars(
            select(ShortlistItem.candidate_id)
            .join(Candidate, Candidate.id == ShortlistItem.candidate_id)
            .where(Candidate.created_at >= since)
            .distinct()
        )
    )
    interviewed = set(
        await ctx.session.scalars(
            select(Interview.candidate_id)
            .join(Candidate, Candidate.id == Interview.candidate_id)
            .where(Candidate.created_at >= since, Interview.status == InterviewStatus.COMPLETED)
            .distinct()
        )
    )
    series = [schemas.InsightBucket(start=start, applied=0, screened=0) for start in starts]
    sources: dict[str, schemas.InsightSource] = {}
    bands: Counter[str] = Counter()
    for c in candidates:
        source = sources.setdefault(
            c.source,
            schemas.InsightSource(source=c.source, applied=0, screened=0, strong=0, hired=0),
        )
        source.applied += 1
        index = rules.bucket_index(starts, c.created_at.astimezone(zone).date())
        if index is not None:
            series[index].applied += 1
        if c.completed_at is not None:
            source.screened += 1
            screened_at = rules.bucket_index(starts, c.completed_at.astimezone(zone).date())
            if screened_at is not None:
                series[screened_at].screened += 1
            if c.band:
                bands[c.band] += 1
        if c.band == Band.STRONG:
            source.strong += 1
        if c.status == CandidateStatus.HIRED:
            source.hired += 1
    hires = (
        await ctx.session.scalars(select(HireProject).where(HireProject.created_at >= since))
    ).all()
    published = (
        await ctx.session.scalars(select(HireProject).where(HireProject.published_at >= since))
    ).all()
    interviews = Counter(
        await ctx.session.scalars(
            select(Interview.status).where(
                Interview.starts_at >= since,
                Interview.starts_at <= ctx.now,
                Interview.status.in_([InterviewStatus.COMPLETED, InterviewStatus.NO_SHOW]),
            )
        )
    )
    held, no_show = interviews[InterviewStatus.COMPLETED], interviews[InterviewStatus.NO_SHOW]
    return schemas.InsightsOut(
        days=days,
        since=starts[0],
        bucket_days=rules.PERIODS[days][0],
        hires=schemas.InsightHires(
            active=sum(1 for h in hires if h.outcome is None and h.state not in DRAFTING),
            drafts=sum(1 for h in hires if h.outcome is None and h.state in DRAFTING),
            filled=sum(1 for h in hires if h.outcome == Outcome.HIRED),
            unfilled=sum(1 for h in hires if h.outcome == Outcome.CLOSED_UNFILLED),
            cancelled=sum(1 for h in hires if h.outcome == Outcome.CANCELLED),
        ),
        funnel=schemas.InsightFunnel(
            applied=len(candidates),
            screened=sum(1 for c in candidates if c.completed_at is not None),
            shortlisted=len(shortlisted),
            interviewed=len(interviewed),
            hired=sum(1 for c in candidates if c.status == CandidateStatus.HIRED),
        ),
        bands=schemas.InsightBands(
            strong=bands[Band.STRONG], possible=bands[Band.POSSIBLE], weak=bands[Band.WEAK]
        ),
        sources=sorted(sources.values(), key=lambda s: (-s.strong, -s.applied, s.source)),
        series=series,
        interviews=schemas.InsightInterviews(
            held=held, no_show=no_show, show_rate=rules.rate(held, held + no_show)
        ),
        median_hours_to_shortlist=rules.median(
            (h.shortlist_at - h.published_at).total_seconds() / 3600
            for h in published
            if h.shortlist_at and h.published_at
        ),
        median_days_to_hire=rules.median(
            (h.completed_at - h.published_at).total_seconds() / 86400
            for h in published
            if h.completed_at and h.published_at and h.outcome == Outcome.HIRED
        ),
    )
