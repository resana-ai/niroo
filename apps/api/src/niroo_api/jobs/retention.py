from datetime import timedelta

from sqlalchemy import delete, select

from niroo_api.db import set_tenant
from niroo_api.jobs._run import main as run_job
from niroo_api.models import (
    Business,
    Candidate,
    ConversationMessage,
    Export,
    HireProject,
    PoolEntry,
)
from niroo_api.services import candidates, talent
from niroo_api.services.context import Ctx
from niroo_domain.states import TERMINAL


async def retention(ctx: Ctx) -> dict[str, int]:
    erased = 0
    await set_tenant(ctx.session, "__system__")
    expired = await talent.expire(ctx)
    pooled = frozenset(
        await ctx.session.scalars(
            select(PoolEntry.candidate_id).where(PoolEntry.expires_at > ctx.now)
        )
    )
    hires = (
        await ctx.session.scalars(
            select(HireProject).where(
                HireProject.state.in_([s.value for s in TERMINAL]),
                HireProject.completed_at.is_not(None),
            )
        )
    ).all()
    for hire in hires:
        await set_tenant(ctx.session, hire.tenant_id)
        business = await ctx.session.get(Business, hire.tenant_id)
        ctx.business = business
        months = business.retention_months if business else 6
        if hire.completed_at is None or hire.completed_at + timedelta(days=30 * months) > ctx.now:
            continue
        for candidate in (
            await ctx.session.scalars(select(Candidate).where(Candidate.hire_id == hire.id))
        ).all():
            if candidate.id in pooled:
                continue
            await candidates.erase(ctx, candidate, reason="retention")
            erased += 1
    await set_tenant(ctx.session, "__system__")
    voice = await ctx.session.execute(
        delete(ConversationMessage)
        .where(
            ConversationMessage.audio_file_key.is_not(None),
            ConversationMessage.created_at < ctx.now - timedelta(days=30),
        )
        .returning(ConversationMessage.id)
    )
    await ctx.session.execute(delete(Export).where(Export.expires_at < ctx.now - timedelta(days=7)))
    return {
        "candidates_erased": erased,
        "voice_files_dropped": len(voice.all()),
        "pool_entries_expired": expired,
    }


def main() -> None:
    run_job(retention, "retention")


if __name__ == "__main__":
    main()
