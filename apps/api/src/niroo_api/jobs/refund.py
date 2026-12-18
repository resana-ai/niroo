from datetime import timedelta

from sqlalchemy import func, select

from niroo_api.db import set_tenant
from niroo_api.jobs._run import main as run_job
from niroo_api.models import Business, Candidate, HireProject, ProjectCredit
from niroo_api.services import messaging
from niroo_api.services.context import Ctx
from niroo_common.ids import new_id
from niroo_domain import plans


async def refund(ctx: Ctx) -> dict[str, int]:
    refunded = 0
    rows = (
        await ctx.session.execute(
            select(HireProject, ProjectCredit)
            .join(ProjectCredit, ProjectCredit.id == HireProject.credit_id)
            .where(HireProject.refund_checked_at.is_(None), HireProject.published_at.is_not(None))
        )
    ).all()
    for hire, credit in rows:
        await set_tenant(ctx.session, hire.tenant_id)
        ctx.business = await ctx.session.get(Business, hire.tenant_id)
        if hire.published_at is None:
            continue
        completed = int(
            await ctx.session.scalar(
                select(func.count())
                .select_from(Candidate)
                .where(Candidate.hire_id == hire.id, Candidate.completed_at.is_not(None))
            )
            or 0
        )
        if ctx.now - hire.published_at < timedelta(days=plans.REFUND_CHECK_DAY):
            continue
        hire.refund_checked_at = ctx.now
        if plans.refund_due(
            kind=credit.kind,
            started=hire.published_at,
            now=ctx.now,
            completed_conversations=completed,
        ):
            ctx.session.add(
                ProjectCredit(
                    id=new_id("crd"),
                    tenant_id=hire.tenant_id,
                    business_id=hire.tenant_id,
                    kind="refund",
                    status="available",
                )
            )
            await ctx.log(
                "credit_refunded",
                "Project credit refunded (no finished chats in 14 days)",
                hire_id=hire.id,
            )
            await messaging.to_owner(
                ctx,
                kind="credit_refunded",
                text=f"Nobody finished a chat for “{hire.role_title}” in 14 days, so we've given your project credit back.",
                hire_id=hire.id,
            )
            refunded += 1
    return {"refunded": refunded}


def main() -> None:
    run_job(refund, "refund")


if __name__ == "__main__":
    main()
