import asyncio
import json
from typing import Any

import pytest

from niroo_api.runtime import Runtime
from niroo_api.services import assist, hires
from niroo_common.integrations.llm import Prompt

from ..conftest import Flow

pytestmark = pytest.mark.integration


class Scripted:
    def __init__(self, *answers: dict[str, Any] | None, on: bool = True) -> None:
        self.answers = list(answers)
        self.on = on
        self.calls: list[tuple[str, dict[str, Any]]] = []

    @property
    def available(self) -> bool:
        return self.on

    async def json(self, prompt: Prompt, content: str) -> dict[str, Any] | None:
        self.calls.append((prompt.id, json.loads(content)))
        return self.answers.pop(0) if self.answers else None


PAGE = {
    "surface": "insights",
    "task": "explain",
    "title": "Insights",
    "context": {"applied": 24, "screened": 12, "hired": 1},
}
GOOD = {
    "headline": "Half of the 24 applicants were screened",
    "points": [{"text": "Risk: 12 people still wait for a first read", "tone": "risk"}],
    "label": None,
    "actions": [{"label": "Screen the rest", "prompt": "Screen the 12 people who wait"}],
    "draft": None,
}


async def test_a_page_gets_a_checked_answer_and_the_same_question_is_not_asked_twice(
    flow: Flow, runtime: Runtime
) -> None:
    _, headers = await flow.business("usr_assist")
    runtime.ai = model = Scripted(GOOD)
    first = await flow.http.post("/v1/ai/assist", json=PAGE, headers=headers)
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["source"] == "model"
    assert body["cached"] is False
    assert body["headline"] == "Half of the 24 applicants were screened"
    assert body["points"] == [{"text": "12 people still wait for a first read", "tone": "risk"}]
    assert body["actions"] == [
        {"label": "Screen the rest", "prompt": "Screen the 12 people who wait"}
    ]
    assert body["label"] is None
    assert body["draft"] is None
    assert model.calls[0][0] == "page_assistant"
    assert model.calls[0][1]["language"] == "English"
    assert model.calls[0][1]["context"] == PAGE["context"]

    again = await flow.http.post("/v1/ai/assist", json={**PAGE, "product": "kadr"}, headers=headers)
    assert again.status_code == 200
    assert again.json()["cached"] is False
    same = await flow.http.post("/v1/ai/assist", json=PAGE, headers=headers)
    assert same.json()["cached"] is True
    assert same.json()["headline"] == body["headline"]
    assert len(model.calls) == 2

    _, other = await flow.business("usr_assist_other")
    elsewhere = await flow.http.post("/v1/ai/assist", json=PAGE, headers=other)
    assert elsewhere.json()["source"] == "rules"
    assert len(model.calls) == 3


async def test_an_invented_number_gives_the_plain_answer_and_is_never_cached(
    flow: Flow, runtime: Runtime
) -> None:
    _, headers = await flow.business("usr_assist_numbers")
    runtime.ai = model = Scripted({**GOOD, "headline": "40 people applied"}, GOOD)
    first = await flow.http.post("/v1/ai/assist", json=PAGE, headers=headers)
    assert first.status_code == 200, first.text
    assert first.json()["source"] == "rules"
    assert first.json()["model"] is None
    assert first.json()["headline"] == "Insights"
    assert {"text": "Applied: 24", "tone": "neutral"} in first.json()["points"]
    second = await flow.http.post("/v1/ai/assist", json=PAGE, headers=headers)
    assert second.json()["source"] == "model"
    assert len(model.calls) == 2


async def test_without_a_model_the_page_still_gets_an_answer(flow: Flow, runtime: Runtime) -> None:
    _, headers = await flow.business("usr_assist_off")
    runtime.ai = model = Scripted(on=False)
    answer = await flow.http.post("/v1/ai/assist", json=PAGE, headers=headers)
    assert answer.status_code == 200, answer.text
    assert answer.json()["source"] == "rules"
    assert model.calls == []


async def test_classify_needs_labels_and_keeps_only_a_given_one(
    flow: Flow, runtime: Runtime
) -> None:
    _, headers = await flow.business("usr_assist_labels")
    runtime.ai = Scripted(
        {**GOOD, "label": {"value": "made_up", "confidence": 0.9, "rationale": "because"}},
        {**GOOD, "label": {"value": "behind", "confidence": 0.7, "rationale": "12 people wait"}},
    )
    missing = await flow.http.post(
        "/v1/ai/assist", json={**PAGE, "task": "classify"}, headers=headers
    )
    assert missing.status_code == 422, missing.text
    labels = [
        {"value": "on_track", "description": "Keeping up"},
        {"value": "behind", "description": "Falling behind"},
    ]
    twice = await flow.http.post(
        "/v1/ai/assist",
        json={**PAGE, "task": "classify", "labels": [labels[0], labels[0]]},
        headers=headers,
    )
    assert twice.status_code == 422
    unknown = await flow.http.post(
        "/v1/ai/assist", json={**PAGE, "task": "classify", "labels": labels}, headers=headers
    )
    assert unknown.json()["label"] is None
    known = await flow.http.post(
        "/v1/ai/assist",
        json={**PAGE, "task": "classify", "labels": labels, "refresh": True},
        headers=headers,
    )
    assert known.json()["label"] == {
        "value": "behind",
        "confidence": 0.7,
        "rationale": "12 people wait",
    }


async def test_a_page_that_sends_too_much_is_refused(flow: Flow, runtime: Runtime) -> None:
    _, headers = await flow.business("usr_assist_big")
    runtime.ai = model = Scripted(GOOD)
    big = await flow.http.post(
        "/v1/ai/assist", json={**PAGE, "context": {"page_text": "x" * 17_000}}, headers=headers
    )
    assert big.status_code == 413, big.text
    bad = await flow.http.post(
        "/v1/ai/assist", json={**PAGE, "surface": "Not A Surface"}, headers=headers
    )
    assert bad.status_code == 422
    assert model.calls == []


async def test_a_list_is_sorted_with_one_call_and_every_item_comes_back_once(
    flow: Flow, runtime: Runtime
) -> None:
    _, headers = await flow.business("usr_assist_sort")
    runtime.ai = model = Scripted(
        {
            "items": [
                {"n": 2, "label": "question", "confidence": 0.8, "rationale": "Asks about pay"},
                {"n": 1, "label": "nonsense", "confidence": 0.9, "rationale": "x"},
            ]
        }
    )
    body = {
        "surface": "candidate_messages",
        "labels": [
            {"value": "question", "description": "Asks something"},
            {"value": "other", "description": "Else"},
        ],
        "items": [
            {"id": "m1", "text": "See you on Saturday"},
            {"id": "m2", "text": "Is the pay weekly?"},
            {"id": "m3", "text": "Thanks"},
        ],
    }
    out = await flow.http.post("/v1/ai/classify", json=body, headers=headers)
    assert out.status_code == 200, out.text
    assert out.json()["source"] == "model"
    assert out.json()["items"] == [
        {"id": "m1", "label": None, "confidence": 0.0, "rationale": ""},
        {"id": "m2", "label": "question", "confidence": 0.8, "rationale": "Asks about pay"},
        {"id": "m3", "label": None, "confidence": 0.0, "rationale": ""},
    ]
    assert [item["n"] for item in model.calls[0][1]["items"]] == [1, 2, 3]
    assert (await flow.http.post("/v1/ai/classify", json=body, headers=headers)).json()[
        "cached"
    ] is True
    assert len(model.calls) == 1
    repeated = {**body, "items": [body["items"][0], body["items"][0]]}
    assert (
        await flow.http.post("/v1/ai/classify", json=repeated, headers=headers)
    ).status_code == 422
    down = await flow.http.post("/v1/ai/classify", json={**body, "refresh": True}, headers=headers)
    assert down.json()["source"] == "rules"
    assert [item["label"] for item in down.json()["items"]] == [None, None, None]


async def test_the_assistant_is_rate_limited_per_person(
    flow: Flow, runtime: Runtime, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, headers = await flow.business("usr_assist_rate")
    runtime.ai = Scripted(on=False)
    monkeypatch.setattr(assist, "RATE_PER_MINUTE", 2)
    codes = [
        (await flow.http.post("/v1/ai/assist", json=PAGE, headers=headers)).status_code
        for _ in range(4)
    ]
    assert codes[:2] == [200, 200]
    assert 429 in codes[2:]
    refused = await flow.http.post("/v1/ai/assist", json=PAGE, headers=headers)
    if refused.status_code == 429:
        assert refused.headers["content-type"].startswith("application/problem+json")


async def test_the_assistant_needs_a_signed_in_member(flow: Flow) -> None:
    anonymous = await flow.http.post("/v1/ai/assist", json=PAGE)
    assert anonymous.status_code == 401


class Held(Scripted):
    """A model that says nothing until the test lets it."""

    def __init__(self, *answers: dict[str, Any] | None) -> None:
        super().__init__(*answers)
        self.asked = asyncio.Event()
        self.let = asyncio.Event()

    async def json(self, prompt: Prompt, content: str) -> dict[str, Any] | None:
        self.asked.set()
        await self.let.wait()
        return await super().json(prompt, content)


SAID = {"text": "I need a barista for the evening shift in Shiraz, 25 million toman a month"}


async def rows(flow: Flow, headers: dict[str, str]) -> list[dict[str, Any]]:
    listed = (await flow.http.get("/v1/hires", headers=headers)).json()
    return list(listed["items"])


async def test_a_new_project_is_saved_before_the_model_is_asked(
    flow: Flow, runtime: Runtime, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, headers = await flow.business("usr_silent_model")
    monkeypatch.setattr(hires, "INTAKE_WAIT", 1.5)
    runtime.ai = model = Held()
    making = asyncio.create_task(flow.http.post("/v1/hires", json=SAID, headers=headers))
    await asyncio.wait_for(model.asked.wait(), 5)
    [saved] = await rows(flow, headers)
    assert "barista" in saved["role_title"].lower(), "saved while the model is still silent"
    made = await making
    assert made.status_code == 201, made.text
    [kept] = await rows(flow, headers)
    assert kept["id"] == saved["id"] == made.json()["hire_id"], "exactly one project"
    lines = [line["text"] for line in made.json()["transcript"]]
    assert lines.count(SAID["text"]) == 1


async def test_what_the_owner_answers_while_the_model_reads_stays(
    flow: Flow, runtime: Runtime, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, headers = await flow.business("usr_slow_model")
    monkeypatch.setattr(hires, "INTAKE_WAIT", 10.0)
    runtime.ai = model = Held({"role_title": "Waiter"})
    making = asyncio.create_task(flow.http.post("/v1/hires", json=SAID, headers=headers))
    await asyncio.wait_for(model.asked.wait(), 5)
    [saved] = await rows(flow, headers)
    runtime.ai = Scripted(on=False)
    answered = await flow.http.post(
        f"/v1/hires/{saved['id']}/intake", json={"answer": "Two people"}, headers=headers
    )
    assert answered.status_code == 200, answered.text
    model.let.set()
    made = await making
    assert made.status_code == 201, made.text
    assert made.json()["transcript"] == answered.json()["transcript"]
    [kept] = await rows(flow, headers)
    assert "barista" in kept["role_title"].lower()
