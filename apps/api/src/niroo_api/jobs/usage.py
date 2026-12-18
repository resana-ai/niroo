from sqlalchemy import select

from niroo_api.jobs._run import main as run_job
from niroo_api.models import Business, ProjectUsage
from niroo_api.services.context import Ctx
from niroo_common.platform import PlatformError, PlatformUnavailable

METERS = {"sms": "sms", "asr_seconds": "asr_minutes"}


async def usage(ctx: Ctx) -> dict[str, int]:
    reported = 0
    if not ctx.rt.settings.resana:
        return {"reported": reported}
    rows = (
        await ctx.session.execute(
            select(ProjectUsage, Business.resana_org_id)
            .join(Business, Business.id == ProjectUsage.tenant_id)
            .where(
                ProjectUsage.reported_at.is_(None),
                ProjectUsage.settled_at.is_not(None),
                ProjectUsage.report_quantity > 0,
            )
            .order_by(ProjectUsage.settled_at, ProjectUsage.id)
            .limit(100)
            .with_for_update(of=ProjectUsage, skip_locked=True)
        )
    ).all()
    for row, org in rows:
        try:
            await ctx.rt.platform.report_usage(
                tenant=org or row.tenant_id,
                meter=METERS[row.meter],
                quantity=row.report_quantity,
                key=f"niroo:{row.id}",
            )
            row.reported_at = ctx.now
            reported += 1
        except PlatformError, PlatformUnavailable:
            continue
    return {"reported": reported}


def main() -> None:
    run_job(usage, "usage")


if __name__ == "__main__":
    main()
