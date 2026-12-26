import json
import time
from collections.abc import Callable
from typing import Any

import anthropic
import httpx
import httpx2
import pytest

from niroo_common.integrations.llm import FREE_ROUTER, Claude, OpenRouter, prompt

pytestmark = pytest.mark.anyio
AVAILABILITY = prompt("availability")
SLOTS = {"weekly_slots": [{"weekday": 0, "start": "16:00", "end": "19:00"}], "exceptions": []}
CATALOG = {
    "data": [
        {
            "id": "small:free",
            "context_length": 8000,
            "pricing": {"prompt": "0", "completion": "0"},
            "supported_parameters": ["response_format"],
        },
        {
            "id": "large:free",
            "context_length": 128000,
            "pricing": {"prompt": "0", "completion": "0"},
            "supported_parameters": ["response_format", "structured_outputs"],
        },
        {
            "id": FREE_ROUTER,
            "context_length": 200000,
            "pricing": {"prompt": "0", "completion": "0"},
            "supported_parameters": ["response_format"],
        },
        {
            "id": "plain:free",
            "context_length": 4000,
            "pricing": {"prompt": "0", "completion": "0"},
            "supported_parameters": ["tools"],
        },
        {
            "id": "paid/model",
            "context_length": 200000,
            "pricing": {"prompt": "0.000001", "completion": "0.000002"},
            "supported_parameters": ["response_format", "structured_outputs"],
        },
    ]
}


def completion(content: object, *, cost: object = 0, finish: str = "stop") -> dict[str, Any]:
    text = content if isinstance(content, str) else json.dumps(content)
    return {
        "model": "large:free",
        "choices": [{"finish_reason": finish, "message": {"content": text}}],
        "usage": {"cost": cost},
    }


class Router:
    def __init__(self, *replies: httpx.Response | Callable[[], httpx.Response]) -> None:
        self.replies = list(replies)
        self.bodies: list[dict[str, Any]] = []
        self.catalog_calls = 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            self.catalog_calls += 1
            return httpx.Response(200, json=CATALOG)
        self.bodies.append(json.loads(request.content))
        assert request.headers["authorization"] == "Bearer sk-test"
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        return reply() if callable(reply) else reply


def client(router: Router, models: tuple[str, ...] = ()) -> OpenRouter:
    http = httpx.AsyncClient(transport=httpx.MockTransport(router))
    return OpenRouter(api_key="sk-test", models=models, http=http, base_url="https://or.test/v1")


async def test_a_valid_answer_is_returned_and_the_input_is_redacted() -> None:
    router = Router(httpx.Response(200, json=completion(SLOTS)))
    model = client(router)
    answer = await model.json(AVAILABILITY, "Saturdays 4 to 7, call 09121234567 or a@b.ir")
    assert answer == SLOTS
    body = router.bodies[0]
    assert body["model"] == "large:free"
    assert "models" not in body
    assert body["temperature"] == 0
    assert body["response_format"]["json_schema"]["strict"] is True
    assert body["provider"] == {
        "require_parameters": True,
        "data_collection": "deny",
        "max_price": {"prompt": 0, "completion": 0, "request": 0},
    }
    user = body["messages"][1]["content"]
    assert "09121234567" not in user
    assert "a@b.ir" not in user


async def test_the_catalog_is_fetched_once_per_hour() -> None:
    router = Router(
        httpx.Response(200, json=completion(SLOTS)), httpx.Response(200, json=completion(SLOTS))
    )
    model = client(router)
    await model.json(AVAILABILITY, "a")
    await model.json(AVAILABILITY, "b")
    assert router.catalog_calls == 1


async def test_preferred_models_must_be_free() -> None:
    router = Router(httpx.Response(200, json=completion(SLOTS)))
    model = client(router, models=("paid/model", "small:free"))
    assert await model.models() == ["small:free"]


async def test_a_retired_allow_list_falls_back_to_the_free_catalog() -> None:
    router = Router(httpx.Response(200, json=completion(SLOTS)))
    model = client(router, models=("paid/model", "vendor/retired:free"))
    assert await model.models() == ["large:free", "small:free", "plain:free", FREE_ROUTER]
    assert await model.json(AVAILABILITY, "a") == SLOTS
    assert router.bodies[0]["model"] == "large:free"


async def test_allow_lists_take_glob_patterns_in_order() -> None:
    router = Router(httpx.Response(200, json=completion(SLOTS)))
    model = client(router, models=("small*", "*:free"))
    assert await model.models() == ["small:free", "large:free", "plain:free"]


async def test_no_free_models_means_no_call() -> None:
    def only_paid(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [CATALOG["data"][-1]]})
        raise AssertionError("a paid model must never be called")

    http = httpx.AsyncClient(transport=httpx.MockTransport(only_paid))
    model = OpenRouter(api_key="sk-test", http=http, base_url="https://or.test/v1")
    assert await model.json(AVAILABILITY, "a") is None


async def test_each_model_gets_the_json_mode_it_supports() -> None:
    router = Router(
        httpx.Response(404, json={"error": {"code": 404, "message": "No endpoints found"}}),
        httpx.Response(503, json={"error": {"code": 503, "message": "overloaded"}}),
        httpx.Response(200, json=completion(SLOTS)),
    )
    model = client(router, models=("large:free", "small:free", "plain:free"))
    assert await model.json(AVAILABILITY, "a") == SLOTS
    schema, json_object, plain = router.bodies
    assert schema["response_format"]["type"] == "json_schema"
    assert json_object["response_format"] == {"type": "json_object"}
    assert json_object["provider"] == schema["provider"]
    assert json_object["provider"]["require_parameters"] is True
    assert "response_format" not in plain
    assert plain["provider"] == {
        "data_collection": "deny",
        "max_price": {"prompt": 0, "completion": 0, "request": 0},
    }
    assert "JSON Schema" in plain["messages"][0]["content"]
    assert model.cooling("large:free")
    assert model.cooling("small:free")
    assert not model.cooling("plain:free")


async def test_a_billed_answer_disables_the_client() -> None:
    router = Router(httpx.Response(200, json=completion(SLOTS, cost="0.0004")))
    model = client(router)
    assert await model.json(AVAILABILITY, "a") is None
    assert model.available is False
    assert model.disabled is not None
    assert "0.0004" in model.disabled
    assert await model.json(AVAILABILITY, "b") is None
    assert len(router.bodies) == 1


async def test_a_rate_limited_model_cools_down_and_the_next_one_answers() -> None:
    router = Router(
        httpx.Response(
            429,
            headers={"retry-after": "30"},
            json={"error": {"code": 429, "message": "temporarily rate-limited upstream"}},
        ),
        httpx.Response(200, json=completion(SLOTS)),
    )
    model = client(router)
    assert await model.json(AVAILABILITY, "a") == SLOTS
    assert [b["model"] for b in router.bodies] == ["large:free", "small:free"]
    assert model.available is True
    assert await model.json(AVAILABILITY, "b") == SLOTS
    assert router.bodies[-1]["model"] == "small:free"


async def test_every_model_overloaded_gives_up_and_waits_for_them_to_cool_down() -> None:
    router = Router(httpx.Response(503, json={"error": {"code": 503, "message": "overloaded"}}))
    model = client(router)
    assert await model.json(AVAILABILITY, "a") is None
    assert [b["model"] for b in router.bodies] == ["large:free", "small:free", "plain:free"]
    assert await model.json(AVAILABILITY, "b") is None
    assert router.bodies[-1]["model"] == FREE_ROUTER
    assert await model.json(AVAILABILITY, "c") is None
    assert len(router.bodies) == 4


async def test_a_used_up_daily_quota_pauses_every_model_until_the_reset() -> None:
    reset_ms = str(int((time.time() + 7200) * 1000))
    router = Router(
        httpx.Response(
            429,
            headers={"x-ratelimit-remaining": "0", "x-ratelimit-reset": reset_ms},
            json={"error": {"code": 429, "message": "Rate limit exceeded: free-models-per-day"}},
        )
    )
    model = client(router)
    assert await model.json(AVAILABILITY, "a") is None
    assert model.available is False
    assert model.paused_until == pytest.approx(int(reset_ms) / 1000, abs=1)
    assert await model.json(AVAILABILITY, "b") is None
    assert len(router.bodies) == 1
    model.paused_until = time.time() - 1
    assert model.available is True


async def test_a_refused_key_switches_the_client_off() -> None:
    router = Router(httpx.Response(401, json={"error": {"code": 401, "message": "No auth"}}))
    model = client(router)
    assert await model.json(AVAILABILITY, "a") is None
    assert model.available is False
    assert len(router.bodies) == 1


async def test_a_model_that_keeps_answering_badly_is_set_aside() -> None:
    router = Router(httpx.Response(200, json=completion({"weekly_slots": "always"})))
    model = client(router, models=("large:free",))
    assert await model.json(AVAILABILITY, "a") is None
    assert not model.cooling("large:free")
    assert await model.json(AVAILABILITY, "b") is None
    assert model.cooling("large:free")
    assert await model.json(AVAILABILITY, "c") is None
    assert len(router.bodies) == 2


async def test_answers_split_into_parts_are_joined() -> None:
    payload = completion(SLOTS)
    text = json.dumps(SLOTS)
    payload["choices"][0]["message"]["content"] = [
        {"type": "text", "text": text[:10]},
        {"type": "text", "text": text[10:]},
    ]
    assert await client(Router(httpx.Response(200, json=payload))).json(AVAILABILITY, "a") == SLOTS


@pytest.mark.parametrize(
    ("status", "body"),
    [
        (400, {"error": {"message": "bad request"}}),
        (200, "<html>"),
        (200, {"error": {"code": 502, "message": "upstream"}}),
        (200, completion(SLOTS, finish="length")),
        (200, completion("I cannot help with that")),
        (200, completion({"weekly_slots": "always"})),
    ],
)
async def test_unusable_answers_fall_back_to_the_rules(status: int, body: object) -> None:
    reply = (
        httpx.Response(status, content=body.encode())
        if isinstance(body, str)
        else httpx.Response(status, json=body)
    )
    assert await client(Router(reply)).json(AVAILABILITY, "a") is None


async def test_fenced_json_is_accepted() -> None:
    fenced = "```json\n" + json.dumps(SLOTS) + "\n```"
    router = Router(httpx.Response(200, json=completion(fenced)))
    assert await client(router).json(AVAILABILITY, "a") == SLOTS


async def test_network_errors_fall_back_to_the_rules() -> None:
    def broken(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    http = httpx.AsyncClient(transport=httpx.MockTransport(broken))
    model = OpenRouter(api_key="sk-test", http=http, base_url="https://or.test/v1")
    assert await model.json(AVAILABILITY, "a") is None


def test_the_default_client_is_created_lazily() -> None:
    model = OpenRouter(api_key="sk-test")
    assert isinstance(model.http, httpx.AsyncClient)
    assert model.headers["X-Title"] == "Niroo"


def anthropic_reply(text: str, stop: str = "end_turn") -> httpx2.Response:
    return httpx2.Response(
        200,
        json={
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": "claude-test",
            "content": [{"type": "text", "text": text}],
            "stop_reason": stop,
            "stop_sequence": None,
            "usage": {"input_tokens": 1, "output_tokens": 1},
        },
    )


def claude(handler: Callable[[httpx2.Request], httpx2.Response]) -> Claude:
    http = anthropic.DefaultAsyncHttpxClient(transport=httpx2.MockTransport(handler))
    model = Claude(model="claude-test", api_key="sk-ant-test", http=http)
    model.client = model.client.with_options(max_retries=0)
    return model


@pytest.mark.parametrize(
    ("status", "text", "stop", "expected"),
    [
        (200, json.dumps(SLOTS), "end_turn", SLOTS),
        (200, "not json", "end_turn", None),
        (200, "[1, 2]", "end_turn", None),
        (200, json.dumps(SLOTS), "refusal", None),
        (429, "rate_limit_error", "", None),
        (400, "invalid_request_error", "", None),
    ],
)
async def test_claude_answers_or_falls_back(
    status: int, text: str, stop: str, expected: dict[str, Any] | None
) -> None:
    sent: list[dict[str, Any]] = []

    def handle(request: httpx2.Request) -> httpx2.Response:
        sent.append(json.loads(request.content))
        if status == 200:
            return anthropic_reply(text, stop)
        return httpx2.Response(
            status, json={"type": "error", "error": {"type": text, "message": "x"}}
        )

    model = claude(handle)
    assert model.available is True
    assert await model.json(AVAILABILITY, "Saturdays 4 to 7") == expected
    assert sent[0]["output_config"]["format"]["schema"] == AVAILABILITY.schema
    assert sent[0]["system"][0]["cache_control"] == {"type": "ephemeral"}


async def test_claude_unreachable_falls_back() -> None:
    def broken(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("down", request=request)

    assert await claude(broken).json(AVAILABILITY, "a") is None
