from fastapi import APIRouter

from niroo_api.api.v1 import (
    ai,
    approvals,
    business,
    candidates,
    chat,
    decisions,
    hires,
    insights,
    ops,
    public,
    talent,
    webhooks,
    workforce,
)
from niroo_common.problems import PROBLEM_RESPONSES

router = APIRouter()
for module in (
    business,
    hires,
    candidates,
    decisions,
    approvals,
    chat,
    public,
    ops,
    webhooks,
    talent,
    insights,
    workforce,
    ai,
):
    router.include_router(module.router, responses=PROBLEM_RESPONSES)
