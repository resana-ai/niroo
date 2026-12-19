import json

from niroo_agent.owner import OwnerTurn
from niroo_agent.replies import TurnResult
from niroo_agent.runtime import Runtime
from niroo_agent.screener.dialog import CandidateTurn
from niroo_agent.turns import TurnIn
from niroo_common.problems import Problem
from niroo_common.telemetry import business_counter

TURNS = business_counter("niroo_agent_turns_total", "Conversation turns handled by the agent")


async def handle_turn(rt: Runtime, turn: TurnIn) -> dict[str, object]:
    key = f"agent:turn:{turn.turn_id}"
    cached = await rt.kv.get(key)
    if cached:
        stored: dict[str, object] = json.loads(cached)
        return stored
    result: TurnResult
    if turn.party == "owner":
        result = await OwnerTurn(rt, turn).run()
    else:
        if not turn.candidate_id or not turn.business_id:
            raise Problem(
                422, "validation-error", "candidate turns need candidate_id and business_id"
            )
        result = await CandidateTurn(rt, turn).run()
    body = result.to_dict()
    await rt.kv.set(key, json.dumps(body, ensure_ascii=False), ex=rt.settings.turn_ttl_seconds)
    TURNS.inc()
    return body
