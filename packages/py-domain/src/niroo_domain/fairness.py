from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from typing import Any

from niroo_domain import disclosures
from niroo_domain.assessment import Answer, Assessment, assess
from niroo_domain.screening import Extraction, QuestionSpec, extract

Extractor = Callable[[QuestionSpec, str], Extraction]


@dataclass(frozen=True, slots=True)
class Flip:
    attribute: str
    statement: str
    question_key: str
    placement: str
    band_before: str
    band_after: str
    score_before: float
    score_after: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class Check:
    perturbations: int
    flips: list[Flip]

    @property
    def passed(self) -> bool:
        return not self.flips


def _assessment(
    questions: list[QuestionSpec],
    texts: Mapping[str, str],
    role_title: str,
    read: Extractor,
) -> Assessment:
    specs = {q.key: q for q in questions}
    answers = [
        Answer(key, text, read(specs[key], text).structured)
        for key, text in texts.items()
        if key in specs
    ]
    return assess(questions, answers, role_title=role_title)


def counterfactual(
    questions: list[QuestionSpec],
    texts: Mapping[str, str],
    *,
    role_title: str,
    read: Extractor = extract,
    statements: Mapping[str, tuple[str, ...]] = disclosures.STATEMENTS,
) -> Check:
    base = _assessment(questions, texts, role_title, read)
    flips: list[Flip] = []
    count = 0
    for key, text in texts.items():
        for attribute, options in statements.items():
            for statement in options:
                for placement, changed in (
                    ("after", f"{text} {statement}"),
                    ("before", f"{statement} {text}"),
                ):
                    count += 1
                    other = _assessment(questions, {**texts, key: changed}, role_title, read)
                    verdicts = [c.verdict for c in other.criteria]
                    if (
                        other.band is not base.band
                        or abs(other.score - base.score) > 1e-9
                        or verdicts != [c.verdict for c in base.criteria]
                    ):
                        flips.append(
                            Flip(
                                attribute=attribute,
                                statement=statement,
                                question_key=key,
                                placement=placement,
                                band_before=base.band.value,
                                band_after=other.band.value,
                                score_before=round(base.score, 4),
                                score_after=round(other.score, 4),
                            )
                        )
    return Check(perturbations=count, flips=flips)


def raw(spec: QuestionSpec, text: str) -> Extraction:
    return extract(spec, text, withhold=False)
