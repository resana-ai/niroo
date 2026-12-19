"""The page assistant's rules: what a model may say about a page, and the plain answer without one.

A page sends what it already shows the owner. Whatever comes back is checked here: lengths, tones,
labels, and every number against the page. When there is no usable model answer, `plain` writes
one from the page's own fields, and the caller marks it as written by rules.
"""

import json
import re
from typing import Any

TASKS = ("summarize", "classify", "suggest", "explain", "draft")
TONES = ("neutral", "good", "warn", "risk")
CONTEXT_BYTES = 16_000
HEADLINE, POINT, RATIONALE, ACTION_LABEL, ACTION_PROMPT, DRAFT = 160, 240, 240, 60, 300, 4000
MAX_POINTS, MAX_ACTIONS = 5, 3

_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_NUMBER = re.compile(r"\d+(?:[.,٫٬]\d+)*")
_TONE_PREFIX = re.compile(r"^(?:good|warn(?:ing)?|risk|neutral)\s*[:–-]\s*", re.IGNORECASE)


def context_bytes(context: dict[str, Any]) -> int:
    return len(json.dumps(context, ensure_ascii=False, separators=(",", ":"), default=str).encode())


def _numbers(text: str) -> set[str]:
    found: set[str] = set()
    for match in _NUMBER.findall(text.translate(_DIGITS)):
        plain = re.sub(r"[,٬]", "", match).replace("٫", ".")
        found.add(plain)
        found.add(plain.split(".", 1)[0])
        found.update(part for part in re.split(r"[.,٫٬]", match) if part)
    return found


def _lengths(value: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(value, dict):
        for inner in value.values():
            found |= _lengths(inner)
    elif isinstance(value, list):
        found.add(str(len(value)))
        for inner in value:
            found |= _lengths(inner)
    elif isinstance(value, float) and 0 <= value <= 1:
        found.add(str(round(value * 100)))
    return found


def allowed_numbers(*parts: Any) -> set[str]:
    """Every number the page itself shows: in its text, as the length of a list, or as a percent."""
    allowed: set[str] = set()
    for part in parts:
        if part is None:
            continue
        text = part if isinstance(part, str) else json.dumps(part, ensure_ascii=False, default=str)
        allowed |= _numbers(text) | _lengths(part)
    return allowed


def supported(text: str, allowed: set[str]) -> bool:
    return all(number in allowed for number in _numbers(text) if number not in {"0", "1"})


def _text(value: Any, limit: int) -> str:
    return " ".join(str(value).split())[:limit] if isinstance(value, str) else ""


def checked(
    raw: dict[str, Any], *, task: str, labels: list[str], allowed: set[str]
) -> dict[str, Any] | None:
    """A model's answer cut to the contract, or None when it cannot be trusted."""
    headline = _text(raw.get("headline"), HEADLINE)
    draft = raw.get("draft") if task == "draft" and isinstance(raw.get("draft"), str) else None
    if draft is not None:
        draft = draft.strip()[:DRAFT] or None
    if not supported(headline, allowed) or (draft is not None and not supported(draft, allowed)):
        return None
    points = []
    for item in raw.get("points") or []:
        if not isinstance(item, dict):
            continue
        text = _TONE_PREFIX.sub("", _text(item.get("text"), POINT))
        if text and supported(text, allowed):
            tone = item.get("tone") if item.get("tone") in TONES else "neutral"
            points.append({"text": text, "tone": tone})
    label = None
    given = raw.get("label")
    if task == "classify" and isinstance(given, dict) and given.get("value") in labels:
        confidence = given.get("confidence")
        label = {
            "value": str(given["value"]),
            "confidence": min(1.0, max(0.0, float(confidence)))
            if isinstance(confidence, int | float)
            else 0.0,
            "rationale": _text(given.get("rationale"), RATIONALE),
        }
    actions = []
    for item in raw.get("actions") or []:
        if not isinstance(item, dict):
            continue
        name, ask = _text(item.get("label"), ACTION_LABEL), _text(item.get("prompt"), ACTION_PROMPT)
        if name and ask and supported(ask, allowed):
            actions.append({"label": name, "prompt": ask})
    if not headline and not points and label is None and draft is None:
        return None
    if task == "draft" and draft is None:
        return None
    return {
        "headline": headline,
        "points": points[:MAX_POINTS],
        "label": label,
        "actions": actions[:MAX_ACTIONS],
        "draft": draft,
    }


def plain(*, title: str | None, surface: str, context: dict[str, Any]) -> dict[str, Any]:
    """The answer without a model: the page's own short fields, as they are."""
    points = []
    for key, value in context.items():
        if isinstance(value, bool):
            shown = "yes" if value else "no"
        elif isinstance(value, int | float):
            shown = str(value)
        elif isinstance(value, str) and 0 < len(value) <= 80 and "\n" not in value:
            shown = value
        else:
            continue
        name = key.replace("_", " ").strip().capitalize()
        points.append({"text": f"{name}: {shown}"[:POINT], "tone": "neutral"})
        if len(points) == MAX_POINTS:
            break
    headline = (title or surface.replace("_", " ").replace(".", " ").capitalize())[:HEADLINE]
    return {"headline": headline, "points": points, "label": None, "actions": [], "draft": None}


def sorted_items(raw: dict[str, Any], *, ids: list[str], labels: list[str]) -> list[dict[str, Any]]:
    """One row per id, in order; a label the model did not give, or made up, is None."""
    by_number: dict[int, dict[str, Any]] = {}
    for item in raw.get("items") or []:
        if isinstance(item, dict) and isinstance(item.get("n"), int):
            by_number.setdefault(item["n"], item)
    rows = []
    for number, item_id in enumerate(ids, start=1):
        item = by_number.get(number, {})
        label = item.get("label") if item.get("label") in labels else None
        confidence = item.get("confidence")
        rows.append(
            {
                "id": item_id,
                "label": label,
                "confidence": min(1.0, max(0.0, float(confidence)))
                if label is not None and isinstance(confidence, int | float)
                else 0.0,
                "rationale": _text(item.get("rationale"), RATIONALE) if label is not None else "",
            }
        )
    return rows


def unsorted(ids: list[str]) -> list[dict[str, Any]]:
    return [{"id": item_id, "label": None, "confidence": 0.0, "rationale": ""} for item_id in ids]
