import json
import re
from datetime import UTC, datetime
from typing import Any

from niroo_common.integrations.documents import extract_text
from niroo_common.integrations.llm import LanguageModel, prompt
from niroo_domain import bias
from niroo_domain.catalog import find_role
from niroo_domain.jalali import gregorian_to_jalali
from niroo_domain.text import to_ascii_digits

RANGE = re.compile(
    r"(?<!\d)(1[34]\d\d|19\d\d|20\d\d)\s*(?:تا|-|–|—|الی|to|until|till)\s*"
    r"(1[34]\d\d|19\d\d|20\d\d|کنون|اکنون|حال|الان|present|now|current|today|date)(?!\d)",
    re.IGNORECASE,
)
YEARS = re.compile(
    r"(\d{1,2})\s*(?:\+\s*)?(?:سال|years?'?|yrs?\.?)\s*"
    r"(?:سابقه|تجربه|کار|of (?:work )?experience|experience)",
    re.IGNORECASE,
)
LANGUAGES = {
    "انگلیسی": "English",
    "english": "English",
    "عربی": "Arabic",
    "arabic": "Arabic",
    "ترکی": "Turkish",
    "turkish": "Turkish",
    "آلمانی": "German",
    "german": "German",
}


def _clean(values: list[Any], limit: int) -> list[str]:
    kept: list[str] = []
    for value in values:
        text = str(value).strip()[:80]
        if text and not bias.check(text) and text not in kept:
            kept.append(text)
    return kept[:limit]


def current_years() -> tuple[int, int]:
    today = datetime.now(UTC).date()
    return today.year, gregorian_to_jalali(today).year


def jobs(text: str) -> list[tuple[int, int, str]]:
    gregorian, shamsi = current_years()
    found = []
    for line in to_ascii_digits(text).splitlines():
        for m in RANGE.finditer(line):
            start = int(m.group(1))
            shamsi_start = 1300 <= start < 1500
            end = int(m.group(2)) if m.group(2).isdigit() else shamsi if shamsi_start else gregorian
            if 0 <= end - start <= 45 and (1300 <= end < 1500) == shamsi_start:
                shift = 621 if shamsi_start else 0
                found.append((start + shift, end + shift, line))
    return found


def total_years(spans: list[tuple[int, int, str]]) -> int | None:
    if not spans:
        return None
    merged: list[list[int]] = []
    for start, end, _ in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return sum(end - start for start, end in merged)


def latest_role(spans: list[tuple[int, int, str]]) -> str | None:
    for _, _, line in sorted(spans, key=lambda s: (s[1], s[0]), reverse=True):
        match = find_role(line)
        if match:
            return match.title
    return None


def read_with_rules(text: str) -> dict[str, Any]:
    plain = to_ascii_digits(text)
    spans = jobs(text)
    stated = [int(m.group(1)) for m in YEARS.finditer(plain) if int(m.group(1)) <= 40]
    lowered = plain.lower()
    languages = sorted({name for word, name in LANGUAGES.items() if word in lowered})
    match = find_role(text)
    role = latest_role(spans) or (match.title if match else None)
    years = total_years(spans)
    return {
        "last_role": role,
        "years_experience": years if years is not None else (max(stated) if stated else None),
        "skills": [],
        "education": None,
        "languages": languages,
        "summary": f"{role} experience" if role else "",
        "source": "rules",
    }


def accept(data: dict[str, Any]) -> dict[str, Any]:
    years = data.get("years_experience")
    role = data.get("last_role")
    summary = str(data.get("summary") or "").strip()[:200]
    return {
        "last_role": str(role).strip()[:80] if role and not bias.check(str(role)) else None,
        "years_experience": float(years)
        if isinstance(years, int | float) and 0 <= years <= 50
        else None,
        "skills": _clean(list(data.get("skills") or []), 8),
        "education": str(data["education"]).strip()[:120] if data.get("education") else None,
        "languages": _clean(list(data.get("languages") or []), 5),
        "summary": "" if bias.check(summary) else summary,
        "source": "ai",
    }


async def read(ai: LanguageModel, content: bytes, content_type: str) -> dict[str, Any] | None:
    text = extract_text(content, content_type)
    if len(text) < 20:
        return None
    rules = read_with_rules(text)
    if not ai.available:
        return rules
    gregorian, shamsi = current_years()
    years = {"gregorian": gregorian, "shamsi": shamsi}
    data = await ai.json(
        prompt("cv_reader"),
        json.dumps({"current_year": years, "cv": text[:12_000]}, ensure_ascii=False),
    )
    if data is None:
        return rules
    found = accept(data)
    if rules["years_experience"] is not None:
        found["years_experience"] = rules["years_experience"]
    if rules["last_role"] and jobs(text):
        found["last_role"] = rules["last_role"]
    return found
