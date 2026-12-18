"""The page assistant and the item sorter behind the AI parts of Niroo's web app.

Rules first, a model second: the request is checked and limited here, the model is asked through
the same client as every other prompt, and whatever it returns is checked by `niroo_domain.assist`
before a person sees it. Production requires a checked model answer. Other environments can
return an explicitly labelled rules result. Only model answers are cached.
"""

import hashlib
import json
from datetime import UTC, datetime
from typing import Any

import structlog

from niroo_api import schemas
from niroo_api.services.context import Ctx
from niroo_common.integrations.llm import prompt
from niroo_common.kv import hit_rate_limit
from niroo_common.problems import Problem
from niroo_domain import assist as rules

log = structlog.get_logger(__name__)

RATE_PER_MINUTE = 60
CACHE_SECONDS = 900
LANGUAGES = {"en": "English", "fa": "Persian"}


def _fingerprint(kind: str, body: dict[str, Any]) -> str:
    canonical = json.dumps(
        {key: value for key, value in body.items() if key != "refresh"},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(f"{kind}|{canonical}".encode()).hexdigest()


def _unavailable(ctx: Ctx) -> None:
    if ctx.rt.settings.env == "production":
        raise Problem(503, "ai-unavailable")


async def _limit(ctx: Ctx, kind: str) -> None:
    # A disabled provider must not serve an old result from before the key was removed.
    if not ctx.rt.ai.available:
        _unavailable(ctx)
    limited, _, reset = await hit_rate_limit(
        ctx.rt.kv, f"ai-{kind}:{ctx.actor.id}", RATE_PER_MINUTE
    )
    if limited:
        raise Problem(429, "rate-limited", retry_after=reset)


def _unique(values: list[str], what: str) -> None:
    if len(set(values)) != len(values):
        raise Problem(422, "validation-error", f"every {what} is given once")


async def _cached(ctx: Ctx, key: str, refresh: bool) -> dict[str, Any] | None:
    if refresh:
        return None
    hit = await ctx.rt.kv.get(key)
    if isinstance(hit, bytes | str):
        try:
            hit = json.loads(hit)
        except ValueError:
            return None
    return hit if isinstance(hit, dict) else None


async def answer(ctx: Ctx, body: schemas.AssistIn) -> schemas.AssistOut:
    labels = [label.value for label in body.labels or []]
    _unique(labels, "label value")
    if rules.context_bytes(body.context) > rules.CONTEXT_BYTES:
        raise Problem(
            413,
            "payload-too-large",
            f"context is larger than {rules.CONTEXT_BYTES} bytes; send what the page shows",
        )
    if body.task == "classify" and not labels:
        raise Problem(422, "validation-error", "labels are required when task is classify")
    await _limit(ctx, "assist")
    request = body.model_dump()
    key = f"ai:assist:{ctx.tenant}:{ctx.actor.id}:{_fingerprint('assist', request)}"
    hit = await _cached(ctx, key, body.refresh)
    if hit is not None:
        return schemas.AssistOut.model_validate({**hit, "cached": True})

    reason = "off"
    checked: dict[str, Any] | None = None
    if ctx.rt.ai.available:
        raw = await ctx.rt.ai.json(
            prompt("page_assistant"),
            json.dumps(
                {
                    "task": body.task,
                    "language": LANGUAGES[body.locale],
                    "title": body.title,
                    "instruction": body.instruction,
                    "labels": [label.model_dump() for label in body.labels or []],
                    "context": body.context,
                },
                ensure_ascii=False,
                default=str,
            ),
        )
        reason = "unavailable"
        if raw is not None:
            checked = rules.checked(
                raw,
                task=body.task,
                labels=labels,
                allowed=rules.allowed_numbers(
                    body.context,
                    body.title,
                    body.instruction,
                    [label.model_dump() for label in body.labels or []],
                ),
            )
            reason = "invalid"
    source = "model" if checked is not None else "rules"
    if checked is None:
        _unavailable(ctx)
        log.info(
            "ai_assist_fallback", kind="assist", surface=body.surface, task=body.task, reason=reason
        )
        checked = rules.plain(title=body.title, surface=body.surface, context=body.context)
    out = {
        "task": body.task,
        **checked,
        "source": source,
        "model": "openrouter-free" if source == "model" else None,
        "generated_at": datetime.now(UTC).isoformat(),
    }
    if source == "model":
        await ctx.rt.kv.set(key, json.dumps(out, ensure_ascii=False), ex=CACHE_SECONDS)
    return schemas.AssistOut.model_validate({**out, "cached": False})


async def sort(ctx: Ctx, body: schemas.SortIn) -> schemas.SortOut:
    labels = [label.value for label in body.labels]
    ids = [item.id for item in body.items]
    _unique(labels, "label value")
    _unique(ids, "item id")
    await _limit(ctx, "classify")
    request = body.model_dump()
    key = f"ai:classify:{ctx.tenant}:{ctx.actor.id}:{_fingerprint('classify', request)}"
    hit = await _cached(ctx, key, body.refresh)
    if hit is not None:
        return schemas.SortOut.model_validate({**hit, "cached": True})

    rows: list[dict[str, Any]] | None = None
    if ctx.rt.ai.available:
        raw = await ctx.rt.ai.json(
            prompt("item_sorter"),
            json.dumps(
                {
                    "language": LANGUAGES[body.locale],
                    "instruction": body.instruction,
                    "labels": [label.model_dump() for label in body.labels],
                    "items": [
                        {"n": number, "text": item.text}
                        for number, item in enumerate(body.items, start=1)
                    ],
                },
                ensure_ascii=False,
            ),
        )
        if raw is not None:
            rows = rules.sorted_items(raw, ids=ids, labels=labels)
    source = "model" if rows is not None else "rules"
    if rows is None:
        _unavailable(ctx)
        log.info("ai_assist_fallback", kind="classify", surface=body.surface, reason="unavailable")
        rows = rules.unsorted(ids)
    out = {
        "items": rows,
        "source": source,
        "model": "openrouter-free" if source == "model" else None,
    }
    if source == "model":
        await ctx.rt.kv.set(key, json.dumps(out, ensure_ascii=False), ex=CACHE_SECONDS)
    return schemas.SortOut.model_validate({**out, "cached": False})
