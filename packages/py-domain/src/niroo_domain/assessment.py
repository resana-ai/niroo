from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Any

from niroo_domain.screening import QType, QuestionSpec

MODEL_VERSION = "niroo-rules-2026.10"
PROMPT_VERSION = "prompts/niroo/shortlist_explainer@rules-1"
SHORTLIST_DEFAULT = 6
SHORTLIST_MIN = 4
SHORTLIST_MAX = 8
QUORUM_COMPLETED = 10
QUORUM_HOURS = 72
MIN_REASONS = 2


class Verdict(StrEnum):
    MEETS = "meets"
    PARTIAL = "partial"
    NOT_MET = "not_met"
    UNKNOWN = "unknown"


class Band(StrEnum):
    STRONG = "strong"
    POSSIBLE = "possible"
    WEAK = "weak"


_VALUE = {Verdict.MEETS: 1.0, Verdict.PARTIAL: 0.5, Verdict.UNKNOWN: 0.25, Verdict.NOT_MET: 0.0}


@dataclass(slots=True)
class Answer:
    question_key: str
    text: str
    structured: Any
    from_voice: bool = False


@dataclass(slots=True)
class CriterionResult:
    criterion: str
    question_key: str
    verdict: Verdict
    weight: int
    reason: str | None
    concern: str | None
    evidence: str

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["verdict"] = self.verdict.value
        return data


@dataclass(slots=True)
class Assessment:
    criteria: list[CriterionResult]
    score: float
    band: Band
    model_version: str = MODEL_VERSION
    prompt_version: str = PROMPT_VERSION

    @property
    def reasons(self) -> list[dict[str, Any]]:
        return [
            {"text": c.reason, "ref": {"type": "answer", "question_id": c.question_key}}
            for c in self.criteria
            if c.verdict is Verdict.MEETS and c.reason
        ]

    @property
    def concerns(self) -> list[str]:
        return [c.concern for c in self.criteria if c.concern]

    @property
    def first_gap(self) -> CriterionResult | None:
        gaps = [c for c in self.criteria if c.verdict is Verdict.NOT_MET]
        return max(gaps, key=lambda c: c.weight) if gaps else None

    def to_dict(self) -> dict[str, Any]:
        return {
            "criteria": [c.to_dict() for c in self.criteria],
            "match_score": round(self.score, 4),
            "band": self.band.value,
            "concerns": self.concerns,
            "reasons": self.reasons,
            "model_version": self.model_version,
            "prompt_version": self.prompt_version,
        }


def assess(
    questions: list[QuestionSpec],
    answers: list[Answer],
    *,
    role_title: str,
    core_score: float | None = None,
) -> Assessment:
    by_key = {a.question_key: a for a in answers}
    results = [_judge(q, by_key.get(q.key), role_title) for q in questions]
    total_weight = sum(r.weight for r in results) or 1
    score = sum(_VALUE[r.verdict] * r.weight for r in results) / total_weight
    if core_score is not None:
        score = 0.7 * score + 0.3 * max(0.0, min(1.0, core_score))
    critical_miss = any(r.verdict is Verdict.NOT_MET and r.weight >= 3 for r in results)
    band = (
        Band.WEAK
        if critical_miss or score < 0.5
        else Band.STRONG
        if score >= 0.75
        else Band.POSSIBLE
    )
    return Assessment(results, score, band)


def _judge(q: QuestionSpec, a: Answer | None, role: str) -> CriterionResult:
    if a is None or a.structured is None:
        evidence = a.text if a else ""
        concern = f"{_LABEL.get(q.criterion.split(':')[0], q.criterion)}: no clear answer"
        return CriterionResult(
            q.criterion, q.key, Verdict.UNKNOWN, q.weight, None, concern, evidence
        )
    kind = q.criterion.split(":")[0]
    value = a.structured
    match kind:
        case "skill":
            positive, negative = _skill_text(q)
            return _boolean(q, a, positive, negative)
        case "schedule":
            return _boolean(
                q, a, "Free on the shift days and hours", "Not free on the shift days and hours"
            )
        case "experience":
            years = float(value)
            needed = float(q.expect.get("min_years") or 0)
            noun = role.lower() or "this role"
            label = (
                "No experience"
                if years == 0
                else f"{years:g} year{'s' if years != 1 else ''} as {_article(noun)} {noun}"
            )
            if years >= max(needed, 0.5):
                return CriterionResult(
                    q.criterion, q.key, Verdict.MEETS, q.weight, label, None, a.text
                )
            if needed and years >= needed / 2:
                return CriterionResult(
                    q.criterion,
                    q.key,
                    Verdict.PARTIAL,
                    q.weight,
                    None,
                    f"Experience: {label} (less than asked)",
                    a.text,
                )
            if not needed:
                return CriterionResult(
                    q.criterion,
                    q.key,
                    Verdict.PARTIAL,
                    q.weight,
                    None,
                    "No work experience",
                    a.text,
                )
            return CriterionResult(
                q.criterion, q.key, Verdict.NOT_MET, q.weight, None, f"Experience: {label}", a.text
            )
        case "location":
            index = int(value)
            if index in q.expect.get("good", [0, 1]):
                return CriterionResult(
                    q.criterion,
                    q.key,
                    Verdict.MEETS,
                    q.weight,
                    f"{q.options[index]} to the workplace",
                    None,
                    a.text,
                )
            if index in q.expect.get("partial", [2]):
                return CriterionResult(
                    q.criterion,
                    q.key,
                    Verdict.PARTIAL,
                    q.weight,
                    None,
                    f"Commute: {q.options[index]}",
                    a.text,
                )
            return CriterionResult(
                q.criterion,
                q.key,
                Verdict.NOT_MET,
                q.weight,
                None,
                f"Commute: {q.options[index]}",
                a.text,
            )
        case "salary":
            if value == "negotiable":
                return CriterionResult(
                    q.criterion,
                    q.key,
                    Verdict.MEETS,
                    q.weight,
                    "Happy with negotiable pay",
                    None,
                    a.text,
                )
            ceiling = int(q.expect.get("max_rial") or 0)
            asked = int(value)
            if not ceiling or asked <= ceiling:
                return CriterionResult(
                    q.criterion,
                    q.key,
                    Verdict.MEETS,
                    q.weight,
                    "Expected pay is within the ad's range",
                    None,
                    a.text,
                )
            if asked <= ceiling * 1.2:
                return CriterionResult(
                    q.criterion,
                    q.key,
                    Verdict.PARTIAL,
                    q.weight,
                    None,
                    "Expected pay is a little above the ad",
                    a.text,
                )
            return CriterionResult(
                q.criterion,
                q.key,
                Verdict.NOT_MET,
                q.weight,
                None,
                "Expected pay is well above the ad",
                a.text,
            )
        case "start":
            index = int(value)
            if index in q.expect.get("good", [0, 1]):
                return CriterionResult(
                    q.criterion,
                    q.key,
                    Verdict.MEETS,
                    q.weight,
                    f"Can start {q.options[index].lower()}",
                    None,
                    a.text,
                )
            return CriterionResult(
                q.criterion,
                q.key,
                Verdict.PARTIAL,
                q.weight,
                None,
                f"Start: {q.options[index]}",
                a.text,
            )
        case _:
            if q.type is QType.YES_NO:
                question = q.text.rstrip("؟?").strip()
                return _boolean(q, a, f"{question}: yes", f"{question}: no")
            return CriterionResult(
                q.criterion, q.key, Verdict.UNKNOWN, q.weight, None, None, a.text
            )


def _boolean(q: QuestionSpec, a: Answer, reason: str, concern: str) -> CriterionResult:
    if a.structured is True:
        return CriterionResult(q.criterion, q.key, Verdict.MEETS, q.weight, reason, None, a.text)
    if a.structured == "partial":
        return CriterionResult(
            q.criterion, q.key, Verdict.PARTIAL, q.weight, None, f"{reason} (partly)", a.text
        )
    return CriterionResult(q.criterion, q.key, Verdict.NOT_MET, q.weight, None, concern, a.text)


def _article(word: str) -> str:
    return "an" if word[:1].lower() in "aeiou" else "a"


_SKILL_FORMS: tuple[tuple[str, str, str], ...] = (
    ("have you worked with ", "Has worked with ", "Hasn't worked with "),
    ("have you used ", "Has used ", "Hasn't used "),
    ("have you ", "Has ", "Hasn't "),
    ("do you have ", "Has ", "Doesn't have "),
    ("are you comfortable with ", "Comfortable with ", "Not comfortable with "),
    ("are you ", "Is ", "Isn't "),
    ("can you ", "Can ", "Can't "),
)


def _skill_text(q: QuestionSpec) -> tuple[str, str]:
    text = q.text.rstrip("؟?").strip()
    lowered = text.lower()
    for prefix, positive, negative in _SKILL_FORMS:
        if lowered.startswith(prefix):
            rest = text[len(prefix) :]
            return positive + rest, negative + rest
    return f"{text}: yes", f"{text}: no"


_LABEL = {
    "skill": "Skill",
    "schedule": "Days and hours",
    "experience": "Experience",
    "location": "Commute",
    "salary": "Pay",
    "start": "Start",
}
_GAP_PHRASE: dict[str, tuple[str, str]] = {
    "schedule": (
        "isn't free on the shift days and hours",
        "aren't free on the shift days and hours",
    ),
    "experience": ("doesn't have enough experience", "don't have enough experience"),
    "skill": ("doesn't have the core skill", "don't have the core skill"),
    "location": ("lives too far away", "live too far away"),
    "salary": ("wants higher pay", "want higher pay"),
    "start": ("can only start later", "can only start later"),
    "other": ("doesn't meet the job's needs", "don't meet the job's needs"),
    "lower": ("scored lower", "scored lower"),
}


@dataclass(slots=True)
class Screened:
    candidate_id: str
    display_name: str
    assessment: Assessment
    completed_at: datetime


@dataclass(slots=True)
class ShortlistEntry:
    candidate_id: str
    display_name: str
    rank: int
    reasons: list[dict[str, Any]]
    concerns: list[str]
    band: str
    score: float


@dataclass(slots=True)
class ShortlistResult:
    items: list[ShortlistEntry]
    rest_summary: str
    insufficient: bool
    suggestions: list[str] = field(default_factory=list)


def eligible(s: Screened) -> bool:
    return s.assessment.band is not Band.WEAK and len(s.assessment.reasons) >= MIN_REASONS


def rank(pool: list[Screened]) -> list[Screened]:
    return sorted(
        pool, key=lambda s: (-round(s.assessment.score, 6), s.completed_at, s.candidate_id)
    )


def build_shortlist(
    pool: list[Screened],
    *,
    size: int = SHORTLIST_DEFAULT,
    abandoned: int = 0,
    exclude: frozenset[str] = frozenset(),
    skill_label: str | None = None,
) -> ShortlistResult:
    size = max(SHORTLIST_MIN, min(SHORTLIST_MAX, size))
    candidates = [s for s in pool if s.candidate_id not in exclude]
    chosen = [s for s in rank(candidates) if eligible(s)][:size]
    chosen_ids = {s.candidate_id for s in chosen}
    items = [
        ShortlistEntry(
            s.candidate_id,
            s.display_name,
            index,
            s.assessment.reasons,
            s.assessment.concerns,
            s.assessment.band.value,
            round(s.assessment.score, 4),
        )
        for index, s in enumerate(chosen, start=1)
    ]
    rest = [s for s in candidates if s.candidate_id not in chosen_ids]
    insufficient = len(items) < SHORTLIST_MIN
    suggestions = _suggestions(pool) if insufficient else []
    return ShortlistResult(
        items, rest_summary(rest, abandoned, skill_label), insufficient, suggestions
    )


def _gap_phrase(kind: str, count: int, skill_label: str | None) -> str:
    if kind == "skill" and skill_label:
        skill = f"{skill_label[:1].lower()}{skill_label[1:]}"
        return f"lacks {skill}" if count == 1 else f"lack {skill}"
    singular, plural = _GAP_PHRASE[kind]
    return singular if count == 1 else plural


def rest_summary(rest: list[Screened], abandoned: int = 0, skill_label: str | None = None) -> str:
    total = len(rest) + abandoned
    if total == 0:
        return ""
    reasons: Counter[str] = Counter()
    for s in rest:
        gap = s.assessment.first_gap
        kind = gap.criterion.split(":")[0] if gap is not None else "lower"
        reasons[kind if kind in _GAP_PHRASE else "other"] += 1
    parts = [f"{n} {_gap_phrase(kind, n, skill_label)}" for kind, n in reasons.most_common()]
    if abandoned:
        parts.append(f"{abandoned} left the chat unfinished")
    others = "other" if total == 1 else "others"
    return f"{total} {others}: " + "; ".join(parts) + "."


def _suggestions(pool: list[Screened]) -> list[str]:
    gaps: Counter[str] = Counter()
    for s in pool:
        gap = s.assessment.first_gap
        if gap is not None:
            gaps[gap.criterion.split(":")[0]] += 1
    out = ["Add more channels (a QR poster for your window, a neighbourhood channel)"]
    if gaps.get("salary"):
        out.append("Review the pay against market data; several people asked for more")
    if gaps.get("schedule") or gaps.get("experience"):
        out.append("Relax the requirements (hours or experience) a little")
    out.append("Wait a few more days")
    return out


def incremental(
    pool: list[Screened], *, already: frozenset[str], since: datetime
) -> list[Screened]:
    return [
        s
        for s in rank(pool)
        if s.candidate_id not in already
        and s.completed_at >= since
        and s.assessment.band is Band.STRONG
        and eligible(s)
    ]


def arrivals(pool: list[Screened], *, already: frozenset[str], since: datetime) -> list[Screened]:
    return [
        s
        for s in rank(pool)
        if s.candidate_id not in already and s.completed_at >= since and eligible(s)
    ]


def shortlist_due(
    *,
    completed: int,
    published_at: datetime | None,
    now: datetime,
    quorum: int = QUORUM_COMPLETED,
    hours: int = QUORUM_HOURS,
) -> bool:
    if completed >= quorum:
        return True
    return (
        published_at is not None and completed > 0 and now - published_at >= timedelta(hours=hours)
    )
