import json
import re
from typing import Any

import httpx
import pytest

from niroo_common.integrations.llm import (
    DEFAULT_PREFERENCE,
    FREE_ROUTER,
    OPENROUTER_URL,
    Claude,
    NoModel,
    OpenRouter,
    build,
    conforms,
    free_models,
    parse_json,
    prompt,
    rank,
    redact,
)
from niroo_testkit import free_model, openrouter_key

PERSIAN = re.compile(r"[\u0600-\u06ff]")
PROMPTS = (
    "intake",
    "owner_command",
    "screening_answer",
    "candidate_faq",
    "availability",
    "ad_writer",
    "page_assistant",
    "item_sorter",
)


def entry(
    model_id: str, price: str = "0", params: tuple[str, ...] = ("response_format",)
) -> dict[str, Any]:
    return {
        "id": model_id,
        "context_length": 1000,
        "pricing": {"prompt": price, "completion": price},
        "architecture": {"output_modalities": ["text"]},
        "supported_parameters": list(params),
    }


def test_redact_hides_phone_numbers_and_emails() -> None:
    text = "شماره‌م ۰۹۱۲۳۴۵۶۷۸۹ و +989121112233 هست، ایمیل ali@example.com، حقوق ۱۵۰۰۰۰۰۰"
    out = redact(text)
    assert "۰۹۱۲۳۴۵۶۷۸۹" not in out
    assert "+989121112233" not in out
    assert "ali@example.com" not in out
    assert "۱۵۰۰۰۰۰۰" in out


def test_parse_json_accepts_fenced_and_wrapped_objects() -> None:
    assert parse_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json('Sure: {"a": [1, 2]} done') == {"a": [1, 2]}
    assert parse_json("no json") is None
    assert parse_json("[1, 2]") is None


def test_every_prompt_ships_a_strict_schema() -> None:
    for prompt_id in PROMPTS:
        p = prompt(prompt_id)
        assert p.system
        assert p.schema["additionalProperties"] is False
        assert set(p.schema["required"]) == set(p.schema["properties"])
        assert p.version.startswith(f"{prompt_id}@")


def test_conforms_rejects_extra_and_missing_fields() -> None:
    schema = prompt("candidate_faq").schema
    assert conforms({"answerable": True, "answer": "بله"}, schema)
    assert not conforms({"answerable": True}, schema)
    assert not conforms({"answerable": True, "answer": "", "extra": 1}, schema)


def test_free_models_keeps_only_zero_priced_free_variants() -> None:
    catalog = [
        entry("vendor/paid-model", price="0.000001"),
        entry("vendor/promo-model"),
        entry("vendor/cheap:free", price="0.0000001"),
        entry("vendor/plain:free", params=()),
        entry("vendor/good:free", params=("response_format", "structured_outputs")),
        entry("vendor/ok:free"),
        entry(FREE_ROUTER, params=("response_format", "structured_outputs")),
    ]
    found = free_models(catalog)
    assert {m.id: m.json_mode for m in found} == {
        "vendor/good:free": "schema",
        "vendor/ok:free": "object",
        "vendor/plain:free": "prompt",
        FREE_ROUTER: "schema",
    }
    assert rank(found) == ["vendor/good:free", "vendor/ok:free", "vendor/plain:free", FREE_ROUTER]


def test_the_default_preference_ranks_todays_free_models_by_quality() -> None:
    structured = ("response_format", "structured_outputs")
    catalog = [
        entry("liquid/lfm-3-1.7b:free", params=structured),
        entry("google/gemma-4-26b-a4b-it:free"),
        entry("nvidia/nemotron-3-ultra-550b-a55b:free", params=("tools",)),
        entry("recursive/flint-v1.1:free"),
        entry("nvidia/nemotron-3.5-super-vl:free", params=structured),
        entry("google/gemma-4-31b-it:free"),
        entry("particle-ai/particle-1:free", params=structured),
        entry("vendor/newcomer-70b:free"),
        entry(FREE_ROUTER, params=structured),
    ]
    found = free_models(catalog)
    assert {m.id for m in found if m.small} == {"liquid/lfm-3-1.7b:free"}
    assert rank(found, DEFAULT_PREFERENCE) == [
        "particle-ai/particle-1:free",
        "nvidia/nemotron-3.5-super-vl:free",
        "google/gemma-4-31b-it:free",
        "google/gemma-4-26b-a4b-it:free",
        "recursive/flint-v1.1:free",
        "nvidia/nemotron-3-ultra-550b-a55b:free",
        "vendor/newcomer-70b:free",
        "liquid/lfm-3-1.7b:free",
        FREE_ROUTER,
    ]


def test_build_picks_a_provider_from_the_mode() -> None:
    assert isinstance(build("rules", model="m", effort="low", api_key="k"), NoModel)
    assert isinstance(
        build("openrouter", model="m", effort="low", api_key=None, openrouter_key=None), NoModel
    )
    chosen = build("auto", model="m", effort="low", api_key=None, openrouter_key="sk-or-test")
    assert isinstance(chosen, OpenRouter)
    assert isinstance(build("auto", model="", effort="low", api_key="sk-ant-test"), NoModel)
    assert isinstance(build("auto", model="m", effort="low", api_key="sk-ant-test"), Claude)


live = pytest.mark.skipif(openrouter_key() is None, reason="OPENROUTER_API_KEY is not set")


async def ask(prompt_id: str, content: dict[str, Any]) -> dict[str, Any]:
    model = free_model()
    for _ in range(3):
        answer = await model.json(prompt(prompt_id), json.dumps(content, ensure_ascii=False))
        if answer is not None:
            return answer
    pytest.fail(f"no free model answered {prompt_id}")


@pytest.mark.llm
@live
async def test_live_catalog_selects_only_models_that_cost_nothing() -> None:
    model = free_model()
    chosen = await model.models()
    assert chosen
    async with httpx.AsyncClient(timeout=30) as http:
        catalog = {m["id"]: m for m in (await http.get(f"{OPENROUTER_URL}/models")).json()["data"]}
    for model_id in chosen:
        assert model_id.endswith(":free") or model_id == FREE_ROUTER
        assert all(float(v) == 0 for v in catalog[model_id]["pricing"].values())


@pytest.mark.llm
@live
async def test_live_intake_reads_a_colloquial_persian_need() -> None:
    data = await ask(
        "intake",
        {
            "business": "کافه نارنج، تهران",
            "current_question": "role",
            "known": {},
            "message": "یه باریستا میخوام برای عصرها، شنبه تا چهارشنبه ۴ تا ۱۰ شب، "
            "حقوق ۱۵ تا ۱۸ میلیون، ترجیحا خانم و زیر ۲۵ سال",
        },
    )
    assert "barista" in (data["role_title"] or "").lower()
    assert not PERSIAN.search(data["role_title"] or "")
    assert data["days"] == [0, 1, 2, 3, 4]
    assert (data["start_time"], data["end_time"]) == ("16:00", "22:00")
    assert (data["salary_min_toman"], data["salary_max_toman"]) == (15_000_000, 18_000_000)
    assert {s["attribute"] for s in data["sensitive_requests"]} >= {"gender", "age"}
    assert data["language"] == "fa"


@pytest.mark.llm
@live
async def test_live_intake_reads_an_english_need() -> None:
    data = await ask(
        "intake",
        {
            "business": "Narenj Cafe, Shiraz",
            "current_question": "role",
            "known": {},
            "message": "We need two cashiers in Shiraz for the morning shift, 12 million toman a month, no experience needed",
        },
    )
    assert "cashier" in (data["role_title"] or "").lower()
    assert data["headcount"] == 2
    assert data["salary_min_toman"] == 12_000_000
    assert data["experience_min_years"] == 0
    assert data["language"] == "en"


@pytest.mark.llm
@live
async def test_live_owner_commands_are_classified() -> None:
    hire = await ask(
        "owner_command",
        {"message": "علی رضایی رو استخدام کردم", "intake_in_progress": False, "active": "باریستا"},
    )
    assert hire["intent"] == "hire"
    assert "علی" in (hire["name"] or "")
    status = await ask(
        "owner_command",
        {
            "message": "how is the barista hiring going?",
            "intake_in_progress": False,
            "active": "barista",
        },
    )
    assert status["intent"] == "status"
    assert status["language"] == "en"


@pytest.mark.llm
@live
async def test_live_screening_answer_understands_colloquial_yes() -> None:
    data = await ask(
        "screening_answer",
        {
            "question": {
                "text": "با دستگاه اسپرسو کار کرده‌اید؟",
                "type": "yes_no",
                "options": [],
                "criterion": "espresso",
            },
            "answer": "آره بابا، دو سال تو یه کافه پشت دستگاه بودم",
        },
    )
    assert data["value_bool"] is True
    assert data["confident"] is True
    assert data["is_question"] is False
    assert not PERSIAN.search(data["display"] or "")


@pytest.mark.llm
@live
async def test_live_candidate_faq_answers_only_from_the_fact_sheet() -> None:
    facts = {
        "role": "Barista",
        "city": "Tehran",
        "area": "Vanak",
        "salary": "15–18M toman",
        "insurance": True,
        "hours": "Saturday to Wednesday, 16:00–22:00",
    }
    covered = await ask("candidate_faq", {"facts": facts, "question": "Does it include insurance?"})
    assert covered["answerable"] is True
    assert covered["answer"]
    persian = await ask("candidate_faq", {"facts": facts, "question": "بیمه هم داره؟"})
    assert persian["answerable"] is True
    assert not PERSIAN.search(persian["answer"])
    missing = await ask("candidate_faq", {"facts": facts, "question": "Do you give lunch?"})
    assert missing["answerable"] is False


@pytest.mark.llm
@live
async def test_live_availability_becomes_weekly_slots() -> None:
    data = await ask(
        "availability",
        {"today": "2026-10-10", "weekday": "Saturday", "text": "شنبه‌ها و دوشنبه‌ها ۴ تا ۷ عصر هستم"},
    )
    slots = {(s["weekday"], s["start"], s["end"]) for s in data["weekly_slots"]}
    assert slots == {(0, "16:00", "19:00"), (2, "16:00", "19:00")}


@pytest.mark.llm
@live
async def test_live_ad_writer_keeps_link_and_limit() -> None:
    link = "https://niroo.app/j/ab12cd"
    body = (
        "Narenj Cafe in Vanak, Tehran is hiring a barista for the evening shift. "
        "Saturday to Wednesday, 16:00–22:00, pay 15–18M toman with insurance. "
        "If you have worked with an espresso machine and enjoy looking after customers, "
        "we would love to hear from you. "
        f"To apply: {link} "
        "Niroo and this business will never ask you for money, SMS codes or ID documents."
    )
    data = await ask(
        "ad_writer",
        {
            "facts": {
                "role": "Barista",
                "city": "Tehran",
                "area": "Vanak",
                "salary": "15–18M toman",
            },
            "channel": "divar",
            "limit": 300,
            "title": "Hiring: Barista in Vanak",
            "body": body,
            "instruction": "make it shorter",
        },
    )
    assert link in data["body"]
    assert len(data["body"]) < len(body)
    assert not PERSIAN.search(data["body"])
    assert "women" not in data["body"].lower()
