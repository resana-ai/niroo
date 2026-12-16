import fnmatch
import hashlib
import json
import os
import re
import time
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from functools import cache
from importlib import resources
from typing import Any, Literal, Protocol

import anthropic
import httpx
import jsonschema

from niroo_common.telemetry import business_counter, get_logger

log = get_logger("niroo.llm")
CALLS = business_counter("niroo_llm_calls_total", "Language model calls by prompt and outcome")
Effort = Literal["low", "medium", "high", "xhigh", "max"]
FALLBACK_BETA = "server-side-fallback-2026-07-01"
OPENROUTER_URL = "https://openrouter.ai/api/v1"
FREE_ROUTER = "openrouter/free"
DIGIT = "[0-9\u06f0-\u06f9\u0660-\u0669]"
PHONE = re.compile(
    rf"(?<!{DIGIT})(?:(?:\+|00)?[9\u06f9\u0669][8\u06f8\u0668]|[0\u06f0\u0660])?[9\u06f9\u0669]{DIGIT}{{9}}(?!{DIGIT})"
)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


@dataclass(frozen=True, slots=True)
class Prompt:
    id: str
    system: str
    schema: dict[str, Any]

    @property
    def version(self) -> str:
        digest = hashlib.sha256((self.system + json.dumps(self.schema, sort_keys=True)).encode())
        return f"{self.id}@{digest.hexdigest()[:10]}"


@cache
def prompt(prompt_id: str) -> Prompt:
    root = resources.files("niroo_common.prompts")
    system = root.joinpath(f"{prompt_id}.md").read_text(encoding="utf-8").strip()
    schema = json.loads(root.joinpath(f"{prompt_id}.schema.json").read_text(encoding="utf-8"))
    return Prompt(prompt_id, system, schema)


class LanguageModel(Protocol):
    @property
    def available(self) -> bool: ...

    async def json(self, prompt: Prompt, content: str) -> dict[str, Any] | None: ...


class NoModel:
    @property
    def available(self) -> bool:
        return False

    async def json(self, prompt: Prompt, content: str) -> dict[str, Any] | None:
        del prompt, content
        return None


class Claude:
    def __init__(
        self,
        *,
        model: str,
        effort: Effort = "low",
        api_key: str | None = None,
        timeout: float = 45.0,
        max_tokens: int = 8000,
        http: anthropic.DefaultAsyncHttpxClient | None = None,
    ) -> None:
        self.model = model
        self.effort: Effort = effort
        self.max_tokens = max_tokens
        options: dict[str, Any] = {"timeout": timeout, "max_retries": 2, "http_client": http}
        if api_key:
            options["api_key"] = api_key
        self.client = anthropic.AsyncAnthropic(**options)

    @property
    def available(self) -> bool:
        return True

    async def json(self, prompt: Prompt, content: str) -> dict[str, Any] | None:
        try:
            response = await self.client.beta.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                betas=[FALLBACK_BETA],
                fallbacks="default",
                system=[
                    {"type": "text", "text": prompt.system, "cache_control": {"type": "ephemeral"}}
                ],
                messages=[{"role": "user", "content": content}],
                output_config={
                    "effort": self.effort,
                    "format": {"type": "json_schema", "schema": prompt.schema},
                },
            )
        except anthropic.RateLimitError:
            CALLS.inc()
            log.warning("llm.rate_limited", prompt=prompt.id)
            return None
        except anthropic.APIStatusError as exc:
            CALLS.inc()
            log.warning("llm.api_error", prompt=prompt.id, status=exc.status_code)
            return None
        except anthropic.APIConnectionError:
            CALLS.inc()
            log.warning("llm.unreachable", prompt=prompt.id)
            return None
        CALLS.inc()
        if response.stop_reason in {"refusal", "max_tokens"}:
            log.warning("llm.no_answer", prompt=prompt.id, stop_reason=response.stop_reason)
            return None
        text = next((block.text for block in response.content if block.type == "text"), "")
        try:
            data = json.loads(text)
        except ValueError:
            log.warning("llm.bad_json", prompt=prompt.id)
            return None
        return data if isinstance(data, dict) else None


def redact(text: str) -> str:
    return EMAIL.sub("[email]", PHONE.sub("[phone]", text))


def parse_json(text: str) -> dict[str, Any] | None:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1].rsplit("```", 1)[0]
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(cleaned[start : end + 1])
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def conforms(data: dict[str, Any], schema: dict[str, Any]) -> bool:
    try:
        jsonschema.validate(data, schema)
    except jsonschema.ValidationError:
        return False
    return True


JsonMode = Literal["schema", "object", "prompt"]
JSON_MODE_ORDER: dict[str, int] = {"schema": 0, "object": 1, "prompt": 2}
DEFAULT_PREFERENCE = (
    "particle-ai/particle-1:free",
    "nvidia/nemotron-3.5-super*:free",
    "google/gemma-4-31b*:free",
    "google/gemma-4-26b*:free",
    "recursive/flint-v*:free",
    "nvidia/nemotron-3-ultra*:free",
)
SMALL_MODEL_BILLIONS = 8.0
SIZE = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)b(?![a-z])")
DAILY_QUOTA = re.compile(r"per[- ]day|daily", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class FreeModel:
    id: str
    context: int
    structured: bool
    json_mode: JsonMode = "schema"
    billions: float | None = None

    @property
    def small(self) -> bool:
        return self.billions is not None and self.billions < SMALL_MODEL_BILLIONS


def _zero(value: object) -> bool:
    try:
        return float(str(value)) == 0
    except ValueError:
        return False


def _billions(model_id: str) -> float | None:
    sizes = [float(m) for m in SIZE.findall(model_id.lower().split("/")[-1])]
    return max(sizes) if sizes else None


def free_models(catalog: Sequence[dict[str, Any]]) -> list[FreeModel]:
    found = []
    for entry in catalog:
        model_id = str(entry.get("id", ""))
        pricing = entry.get("pricing") or {}
        outputs = (entry.get("architecture") or {}).get("output_modalities") or ["text"]
        params = entry.get("supported_parameters") or []
        if not (model_id.endswith(":free") or model_id == FREE_ROUTER):
            continue
        if not pricing or not all(_zero(v) for v in pricing.values()):
            continue
        if "text" not in outputs:
            continue
        mode: JsonMode = (
            "schema"
            if "structured_outputs" in params
            else "object"
            if "response_format" in params
            else "prompt"
        )
        found.append(
            FreeModel(
                model_id,
                int(entry.get("context_length") or 0),
                mode == "schema",
                mode,
                _billions(model_id),
            )
        )
    return found


def _matches(model_id: str, pattern: str) -> bool:
    return model_id == pattern or fnmatch.fnmatchcase(model_id, pattern)


def rank(models: Sequence[FreeModel], preference: Sequence[str] = ()) -> list[str]:
    ordered: list[str] = []
    for pattern in preference:
        ordered.extend(
            m.id
            for m in models
            if m.id != FREE_ROUTER and m.id not in ordered and _matches(m.id, pattern)
        )
    rest = sorted(
        (m for m in models if m.id != FREE_ROUTER and m.id not in ordered),
        key=lambda m: (m.small, JSON_MODE_ORDER[m.json_mode], -m.context),
    )
    ordered.extend(m.id for m in rest)
    if any(m.id == FREE_ROUTER for m in models):
        ordered.append(FREE_ROUTER)
    return ordered


class _Outcome(Enum):
    NEXT = "next"
    STOP = "stop"


def _message_text(message: dict[str, Any]) -> str:
    content = message.get("content")
    if isinstance(content, list):
        return "".join(
            str(part.get("text", "")) for part in content if isinstance(part, dict)
        ).strip()
    return str(content or "")


def _error_text(payload: Any) -> str:
    if not isinstance(payload, dict):
        return ""
    error = payload.get("error") or {}
    if not isinstance(error, dict):
        return str(error)
    raw = (
        (error.get("metadata") or {}).get("raw") if isinstance(error.get("metadata"), dict) else ""
    )
    return f"{error.get('message', '')} {raw or ''}".strip()


class OpenRouter:
    def __init__(
        self,
        *,
        api_key: str,
        models: Sequence[str] = (),
        base_url: str = OPENROUTER_URL,
        timeout: float = 45.0,
        deadline: float = 90.0,
        attempts: int = 3,
        max_tokens: int = 8000,
        http: httpx.AsyncClient | None = None,
        referer: str = "https://niroo.resana.ai",
    ) -> None:
        self.api_key = api_key
        self.preferred = list(models)
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.deadline = deadline
        self.attempts = max(1, attempts)
        self.max_tokens = max_tokens
        self.referer = referer
        self._http = http
        self._chosen: tuple[float, list[str]] | None = None
        self._modes: dict[str, JsonMode] = {}
        self._cooldown: dict[str, float] = {}
        self._failures: dict[str, int] = {}
        self.paused_until = 0.0
        self.disabled: str | None = None

    @property
    def available(self) -> bool:
        return self.disabled is None and time.time() >= self.paused_until

    @property
    def http(self) -> httpx.AsyncClient:
        if self._http is None:
            self._http = httpx.AsyncClient(timeout=self.timeout)
        return self._http

    @property
    def headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "HTTP-Referer": self.referer,
            "X-Title": "Niroo",
        }

    def cooling(self, model_id: str) -> bool:
        return self._cooldown.get(model_id, 0.0) > time.monotonic()

    def cool(self, model_id: str, seconds: float, reason: str) -> None:
        self._cooldown[model_id] = time.monotonic() + max(seconds, 0.0)
        log.warning("llm.model_cooling", model=model_id, seconds=round(seconds), reason=reason)

    def pause(self, until: float, reason: str) -> None:
        self.paused_until = max(self.paused_until, until)
        log.error("llm.paused", until=round(self.paused_until), reason=reason)

    async def models(self) -> list[str]:
        if self._chosen is not None and time.monotonic() - self._chosen[0] < 3600:
            return self._chosen[1]
        response = await self.http.get(f"{self.base_url}/models", timeout=20)
        response.raise_for_status()
        free = free_models(response.json().get("data") or [])
        self._modes = {m.id: m.json_mode for m in free}
        if self.preferred:
            chosen = [
                m for m in rank(free, self.preferred) if any(_matches(m, p) for p in self.preferred)
            ]
            missing = [p for p in self.preferred if not any(_matches(m.id, p) for m in free)]
            if missing:
                log.warning("llm.models_unavailable", models=missing)
            if not chosen:
                log.error("llm.allow_list_retired", models=self.preferred)
                chosen = rank(free, DEFAULT_PREFERENCE)
        else:
            chosen = rank(free, DEFAULT_PREFERENCE)
        self._chosen = (time.monotonic(), chosen)
        log.info("llm.free_models", models=chosen[:4])
        return chosen

    async def json(self, prompt: Prompt, content: str) -> dict[str, Any] | None:
        if not self.available:
            return None
        try:
            models = await self.models()
        except httpx.HTTPError, ValueError:
            log.warning("llm.catalog_unreachable", prompt=prompt.id)
            return None
        ready = [m for m in models if not self.cooling(m)][: self.attempts]
        if not ready:
            log.warning("llm.no_free_models", prompt=prompt.id)
            return None
        ends = time.monotonic() + self.deadline
        for model_id in ready:
            remaining = ends - time.monotonic()
            if remaining <= 1:
                log.warning("llm.deadline", prompt=prompt.id)
                break
            outcome = await self._attempt(prompt, content, model_id, min(self.timeout, remaining))
            if isinstance(outcome, dict):
                return outcome
            if outcome is _Outcome.STOP:
                break
        return None

    def body(self, prompt: Prompt, content: str, model_id: str) -> dict[str, Any]:
        mode = self._modes.get(model_id, "schema")
        instructions = f"{prompt.system}\n\nReply with one JSON object only, valid against this JSON Schema:\n{json.dumps(prompt.schema, ensure_ascii=False)}"
        body: dict[str, Any] = {
            "model": model_id,
            "messages": [
                {"role": "system", "content": instructions},
                {"role": "user", "content": redact(content)},
            ],
            "provider": {
                "data_collection": "deny",
                "max_price": {"prompt": 0, "completion": 0, "request": 0},
            },
            "usage": {"include": True},
            "temperature": 0,
            "max_tokens": self.max_tokens,
        }
        if mode == "schema":
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": prompt.id, "strict": True, "schema": prompt.schema},
            }
        elif mode == "object":
            body["response_format"] = {"type": "json_object"}
        if mode != "prompt":
            body["provider"]["require_parameters"] = True
        return body

    async def _attempt(
        self, prompt: Prompt, content: str, model_id: str, timeout: float
    ) -> dict[str, Any] | _Outcome:
        try:
            response = await self.http.post(
                f"{self.base_url}/chat/completions",
                json=self.body(prompt, content, model_id),
                headers=self.headers,
                timeout=timeout,
            )
        except httpx.HTTPError as exc:
            CALLS.inc()
            log.warning("llm.unreachable", prompt=prompt.id, error=type(exc).__name__)
            self.cool(model_id, 60, "unreachable")
            return _Outcome.NEXT
        CALLS.inc()
        try:
            payload: Any = response.json()
        except ValueError:
            payload = None
        status = response.status_code
        if status == 200 and isinstance(payload, dict) and payload.get("error"):
            error = payload["error"]
            status = int(error.get("code") or 502) if isinstance(error, dict) else 502
        if status != 200 or not isinstance(payload, dict):
            return self._failed(prompt, model_id, status, response.headers, payload)
        cost = (payload.get("usage") or {}).get("cost") or 0
        if not _zero(cost):
            self.disabled = f"billed {cost} on {payload.get('model')}"
            log.error("llm.paid_call_blocked", model=payload.get("model"), cost=cost)
            return _Outcome.STOP
        choice = (payload.get("choices") or [{}])[0]
        if choice.get("finish_reason") not in {"stop", "end_turn", None}:
            log.warning("llm.no_answer", prompt=prompt.id, finish=choice.get("finish_reason"))
            self._miss(model_id)
            return _Outcome.NEXT
        data = parse_json(_message_text(choice.get("message") or {}))
        if data is None or not conforms(data, prompt.schema):
            log.warning("llm.schema_mismatch", prompt=prompt.id, model=payload.get("model"))
            self._miss(model_id)
            return _Outcome.NEXT
        self._failures.pop(model_id, None)
        log.info("llm.answer", prompt=prompt.version, model=payload.get("model"))
        return data

    def _miss(self, model_id: str) -> None:
        self._failures[model_id] = self._failures.get(model_id, 0) + 1
        if self._failures[model_id] >= 2:
            self._failures.pop(model_id)
            self.cool(model_id, 600, "repeated unusable answers")

    def _failed(
        self,
        prompt: Prompt,
        model_id: str,
        status: int,
        headers: httpx.Headers,
        payload: Any,
    ) -> _Outcome:
        message = _error_text(payload)
        log.warning("llm.api_error", prompt=prompt.id, model=model_id, status=status)
        if status in {401, 403}:
            self.disabled = f"OpenRouter refused the key ({status})"
            log.error("llm.key_refused", status=status)
            return _Outcome.STOP
        if status == 402 or (status == 429 and self._quota_gone(headers, message)):
            self.pause(_reset_at(headers), "free-model quota used up")
            return _Outcome.STOP
        if status == 429:
            self.cool(model_id, _retry_after(headers, 60), "rate limited")
        elif status == 404:
            self.cool(model_id, 3600, "no endpoint for the request")
        elif status in {408, 500, 502, 503, 504, 524, 529}:
            self.cool(model_id, 120, f"upstream {status}")
        else:
            self.cool(model_id, 600, f"refused {status}")
        return _Outcome.NEXT

    @staticmethod
    def _quota_gone(headers: httpx.Headers, message: str) -> bool:
        if DAILY_QUOTA.search(message):
            return True
        return headers.get("x-ratelimit-remaining") == "0" and "x-ratelimit-reset" in headers


def _retry_after(headers: httpx.Headers, default: float) -> float:
    try:
        return float(headers.get("retry-after") or default)
    except ValueError:
        return default


def _reset_at(headers: httpx.Headers) -> float:
    raw = headers.get("x-ratelimit-reset")
    try:
        value = float(raw) if raw else 0.0
    except ValueError:
        value = 0.0
    if value > 1e11:
        value /= 1000
    return value if value > time.time() else time.time() + 3600


CREDENTIAL_VARIABLES = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE")
Mode = Literal["auto", "rules", "claude", "openrouter"]


def build(
    mode: Mode,
    *,
    model: str,
    effort: Effort,
    api_key: str | None,
    openrouter_key: str | None = None,
    openrouter_models: Sequence[str] = (),
    openrouter_url: str = OPENROUTER_URL,
    deadline: float = 90.0,
) -> LanguageModel:
    openrouter_key = (openrouter_key or "").strip()
    if mode == "rules":
        return NoModel()
    if mode == "openrouter" or (mode == "auto" and openrouter_key):
        if not openrouter_key:
            log.warning("llm.disabled", reason="OPENROUTER_API_KEY is unset")
            return NoModel()
        return OpenRouter(
            api_key=openrouter_key,
            models=openrouter_models,
            base_url=openrouter_url,
            deadline=deadline,
            timeout=min(45.0, deadline),
        )
    claude = (
        bool(api_key)
        or mode == "claude"
        or any(os.environ.get(name) for name in CREDENTIAL_VARIABLES)
    )
    if claude and not model:
        log.error("llm.disabled", reason="NIROO ai_model is not set: name the Claude model to call")
        return NoModel()
    if api_key:
        return Claude(model=model, effort=effort, api_key=api_key)
    if claude:
        return Claude(model=model, effort=effort)
    log.info("llm.disabled", reason="no model credentials; deterministic rules only")
    return NoModel()
