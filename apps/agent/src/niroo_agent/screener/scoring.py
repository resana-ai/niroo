from typing import Any

from niroo_agent.runtime import Runtime
from niroo_common.platform import PlatformError, PlatformUnavailable, seg
from niroo_common.telemetry import get_logger
from niroo_domain import assessment
from niroo_domain.screening import QuestionSpec

log = get_logger("niroo.agent.screener")


async def score(rt: Runtime, business_id: str, candidate_id: str) -> str | None:
    allowed = await rt.api.get(
        f"/candidates/{seg(candidate_id)}/assessment-allowed", business=business_id
    )
    if not allowed.get("allowed"):
        log.info("screener.assessment_waiting_for_credit", candidate_id=candidate_id)
        return None
    context = await rt.api.get(f"/candidates/{seg(candidate_id)}/context", business=business_id)
    specs = [QuestionSpec.from_dict(q) for q in context.get("questions") or []]
    answers = [
        assessment.Answer(
            str(a["question_id"]),
            str(a.get("text", "")),
            a.get("structured"),
            bool(a.get("from_voice", False)),
        )
        for a in context["session"].get("answers") or []
    ]
    core = await core_score(rt, business_id, specs, answers)
    result = assessment.assess(
        specs, answers, role_title=str(context["hire"]["role_title"]), core_score=core
    )
    saved: dict[str, Any] = await rt.api.post(
        f"/candidates/{seg(candidate_id)}/assessment", business=business_id, json=result.to_dict()
    )
    log.info(
        "screener.assessed",
        candidate_id=candidate_id,
        band=result.band.value,
        prompt_version=result.prompt_version,
    )
    return str(saved["assessment_id"])


async def core_score(
    rt: Runtime, business_id: str, specs: list[QuestionSpec], answers: list[assessment.Answer]
) -> float | None:
    if not rt.settings.resana:
        return None
    by_key = {a.question_key: a for a in answers}
    criteria = [
        {
            "criterion": spec.criterion,
            "weight": spec.weight,
            "evidence": by_key[spec.key].text if spec.key in by_key else "",
        }
        for spec in specs
    ]
    try:
        result = await rt.platform.match_score(criteria=criteria, tenant=business_id)
    except (PlatformError, PlatformUnavailable) as exc:
        log.warning("screener.match_unavailable", error=type(exc).__name__)
        return None
    value = result.get("score")
    return float(value) if isinstance(value, int | float) else None
