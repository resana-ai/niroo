from sqlalchemy import select

from niroo_api.db import set_tenant
from niroo_api.jobs._run import main as run_job
from niroo_api.models import Business, HireProject
from niroo_api.services import hires, messaging, shortlists
from niroo_api.services.context import Ctx
from niroo_domain import plans
from niroo_domain.jalali import format_date
from niroo_domain.states import TERMINAL, HireState


async def deadline(ctx: Ctx) -> dict[str, int]:
    warned = closed = renewed = 0
    rows = (
        await ctx.session.scalars(
            select(HireProject).where(
                HireProject.expires_at.is_not(None),
                HireProject.state.not_in([s.value for s in TERMINAL]),
            )
        )
    ).all()
    for hire in rows:
        await set_tenant(ctx.session, hire.tenant_id)
        ctx.business = await ctx.session.get(Business, hire.tenant_id)
        if hire.expires_at is None:
            continue
        always_on = (
            hire.always_on
            and ctx.biz.current_plan(ctx.now) == "plus"
            and hire.published_at is not None
        )
        if always_on and hire.expires_at <= ctx.now:
            await hires.renew_always_on(ctx, hire)
            sent = await shortlists.monthly(ctx, hire) if hire.state != HireState.PAUSED else None
            await messaging.to_owner(
                ctx,
                kind="always_on_renewed",
                text=(
                    f"“{hire.role_title}” is always on: the ad stays open until "
                    f"{format_date(hire.expires_at.date())}."
                    + ("" if sent else " Nobody new finished the chat this month.")
                ),
                hire_id=hire.id,
            )
            renewed += 1
        elif hire.expires_at <= ctx.now:
            hires.transition(hire, HireState.COMPLETED)
            await hires.close(ctx, hire, outcome="closed_unfilled")
            await ctx.log(
                "expired", "The project's time ran out and its ads were closed", hire_id=hire.id
            )
            await messaging.to_owner(
                ctx,
                kind="project_expired",
                text=f"Time's up for “{hire.role_title}”: the project has ended and its ads are closed.",
                hire_id=hire.id,
            )
            closed += 1
        elif (
            not always_on
            and plans.expiry_warning_due(hire.expires_at, ctx.now)
            and hire.expiry_warned_at is None
        ):
            hire.expiry_warned_at = ctx.now
            await messaging.to_owner(
                ctx,
                kind="expiry_warning",
                text=f"“{hire.role_title}” ends on {format_date(hire.expires_at.date())}. You can extend it by 30 days at half price.",
                hire_id=hire.id,
                buttons=[
                    [
                        {
                            "text": "Extend",
                            "url": f"{ctx.rt.settings.web_url}/settings/billing?extend={hire.id}",
                        }
                    ]
                ],
            )
            warned += 1
    return {"warned": warned, "closed": closed, "renewed": renewed}


def main() -> None:
    run_job(deadline, "deadline")


if __name__ == "__main__":
    main()
