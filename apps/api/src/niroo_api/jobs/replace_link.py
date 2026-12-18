"""``python -m niroo_api.jobs.replace_link <candidate id>``: a candidate's page link leaked."""

import sys

from niroo_api.db import SYSTEM_TENANT, set_tenant
from niroo_api.jobs._run import main as run_job
from niroo_api.models import Business, Candidate
from niroo_api.services import candidates
from niroo_api.services.context import Ctx, get_or_404


async def replace(ctx: Ctx, candidate_id: str) -> dict[str, int]:
    await set_tenant(ctx.session, SYSTEM_TENANT)
    candidate = await get_or_404(ctx.session, Candidate, candidate_id, label="candidate")
    await set_tenant(ctx.session, candidate.tenant_id)
    ctx.business = await ctx.session.get(Business, candidate.tenant_id)
    return {"replaced": 1, "sent": int(await candidates.replace_link(ctx, candidate))}


def main() -> None:
    candidate_id = sys.argv[1]
    run_job(lambda ctx: replace(ctx, candidate_id), "replace_link")


if __name__ == "__main__":
    main()
