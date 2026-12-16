import asyncio
import json
import os
import secrets
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

import httpx
import respx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from niroo_common.integrations.llm import OpenRouter
from niroo_common.testing import KeyRing

IDENTITY = "http://identity.test"
ZARINPAL = "https://sandbox.zarinpal.com"
CORE_HOST = "http://core.test"
CORE = f"{CORE_HOST}/platform/v1"
KEYS = KeyRing()
SERVICE_SCOPES = "niroo.internal"


def openrouter_key() -> str | None:
    if value := os.environ.get("OPENROUTER_API_KEY"):
        return value
    for parent in Path(__file__).resolve().parents:
        env = parent / ".env"
        if env.is_file():
            for line in env.read_text().splitlines():
                name, _, value = line.partition("=")
                if name.strip() == "OPENROUTER_API_KEY" and value.strip():
                    return value.strip().strip("\"'")
    return None


Ask = Callable[[str, dict[str, Any]], Awaitable[dict[str, Any] | None]]


def ratio(hits: int, total: int) -> float:
    return hits / total if total else 1.0


def free_model() -> OpenRouter:
    key = openrouter_key()
    if not key:
        raise RuntimeError("OPENROUTER_API_KEY is not set")
    return OpenRouter(api_key=key, timeout=120)


def service_token(client_id: str, audience: str = "niroo-internal") -> str:
    actor = "agent" if client_id == "niroo-agent" else "service"
    return KEYS.token(
        client_id, audience=audience, actor=actor, scope=SERVICE_SCOPES, azp=client_id
    )


def owner_headers(sub: str = "usr_owner", biz: str | None = None, **claims: Any) -> dict[str, str]:
    headers = {"Authorization": f"Bearer {KEYS.user(sub, **claims)}"}
    if biz:
        headers["X-Resana-Org"] = biz
    return headers


def agent_headers(sub: str, biz: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {KEYS.user(sub, **{'resana:actor': 'agent'})}",
        "X-Resana-Org": biz,
    }


def service_headers(
    client_id: str, biz: str | None = None, acting_user: str | None = None
) -> dict[str, str]:
    headers = {"Authorization": f"Bearer {service_token(client_id)}"}
    if biz:
        headers["X-Niroo-Business"] = biz
    if acting_user:
        headers["X-Niroo-Acting-User"] = acting_user
    return headers


@dataclass
class Outside:
    payments: dict[str, dict[str, Any]] = field(default_factory=dict)
    sms: list[dict[str, Any]] = field(default_factory=list)

    def install(self, router: respx.Router, *, identity: bool = True) -> None:
        if identity:
            router.post(f"{IDENTITY}/oauth/token").mock(side_effect=self._token)
        router.post(f"{ZARINPAL}/pg/v4/payment/request.json").mock(side_effect=self._pay)
        router.post(f"{ZARINPAL}/pg/v4/payment/verify.json").mock(side_effect=self._verify)
        router.post(
            url__regex=r"https://api\.kavenegar\.com/v1/[^/]+/(sms/send|verify/lookup)\.json"
        ).mock(side_effect=self._sms)

    def _token(self, request: httpx.Request) -> httpx.Response:
        form = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
        client_id = form.get("client_id", "")
        if form.get("grant_type") != "client_credentials" or not client_id.startswith("niroo-"):
            return httpx.Response(401, json={"error": "invalid_client"})
        return httpx.Response(
            200,
            json={
                "access_token": service_token(client_id, form.get("audience") or "niroo-internal"),
                "token_type": "Bearer",
                "expires_in": 600,
            },
        )

    def _pay(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        if not body.get("merchant_id") or int(body.get("amount", 0)) < 10_000:
            return httpx.Response(
                200, json={"data": [], "errors": {"code": -9, "message": "invalid"}}
            )
        authority = "A" + secrets.token_hex(17)[:35]
        self.payments[authority] = {"amount": int(body["amount"]), "verified": False, **body}
        return httpx.Response(
            200,
            json={
                "data": {"code": 100, "message": "Success", "authority": authority},
                "errors": [],
            },
        )

    def _verify(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        payment = self.payments.get(str(body.get("authority")))
        if payment is None or payment["amount"] != int(body.get("amount", 0)):
            return httpx.Response(
                200, json={"data": [], "errors": {"code": -51, "message": "failed"}}
            )
        code = 101 if payment["verified"] else 100
        payment["verified"] = True
        return httpx.Response(
            200,
            json={
                "data": {"code": code, "ref_id": 20_160_814, "card_pan": "502229******5995"},
                "errors": [],
            },
        )

    def _sms(self, request: httpx.Request) -> httpx.Response:
        form = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
        self.sms.append({"path": request.url.path, **form})
        return httpx.Response(
            200,
            json={
                "return": {"status": 200, "message": "تایید شد"},
                "entries": [{"messageid": len(self.sms)}],
            },
        )


TELEGRAM = "https://api.telegram.org"
BALE = "https://tapi.bale.ai"
BOT_TOKENS = {"telegram": "111:telegram-test", "bale": "222:bale-test"}
BOT_BASES = {"telegram": TELEGRAM, "bale": BALE}


@dataclass
class BotApi:
    username: str = "niroo_test_bot"
    sent: list[dict[str, Any]] = field(default_factory=list)
    calls: list[tuple[str, str, dict[str, Any]]] = field(default_factory=list)
    files: dict[str, bytes] = field(default_factory=dict)
    chats: dict[str, dict[str, Any]] = field(default_factory=dict)
    admins: set[str] = field(default_factory=set)
    blocked: set[str] = field(default_factory=set)
    queued: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    counter: int = 0

    def install(self, router: respx.Router) -> None:
        for platform, token in BOT_TOKENS.items():
            base = BOT_BASES[platform]
            router.post(url__regex=rf"{base}/bot{token}/(?P<method>\w+)$").mock(
                side_effect=self._handler(platform)
            )
            router.get(url__regex=rf"{base}/file/bot{token}/(?P<path>.+)$").mock(
                side_effect=self._file
            )

    def sent_to(self, chat_id: str | int) -> list[dict[str, Any]]:
        return [m for m in self.sent if str(m["chat_id"]) == str(chat_id)]

    def methods(self, name: str) -> list[dict[str, Any]]:
        return [payload for _, method, payload in self.calls if method == name]

    def channel(self, handle: str, chat_id: int, *, admin: bool = True) -> None:
        info = {"id": chat_id, "type": "channel", "title": f"{handle} channel", "username": handle}
        self.chats[f"@{handle}"] = info
        self.chats[str(chat_id)] = info
        if admin:
            self.admins.add(str(chat_id))

    def _ok(self, result: Any) -> httpx.Response:
        return httpx.Response(200, json={"ok": True, "result": result})

    def _error(self, code: int, description: str) -> httpx.Response:
        return httpx.Response(
            code, json={"ok": False, "error_code": code, "description": description}
        )

    def _handler(self, platform: str) -> Any:
        def handle(request: httpx.Request, method: str) -> httpx.Response:
            payload: dict[str, Any] = json.loads(request.content or b"{}")
            self.calls.append((platform, method, payload))
            match method:
                case "getMe":
                    return self._ok({"id": 999, "is_bot": True, "username": self.username})
                case "sendMessage":
                    chat = str(payload["chat_id"])
                    if chat in self.blocked:
                        return self._error(403, "Forbidden: bot was blocked by the user")
                    self.counter += 1
                    self.sent.append({"platform": platform, **payload})
                    return self._ok(
                        {"message_id": self.counter, "chat": {"id": payload["chat_id"]}}
                    )
                case "getFile":
                    file_id = str(payload["file_id"])
                    if file_id not in self.files:
                        return self._error(400, "Bad Request: invalid file_id")
                    return self._ok(
                        {
                            "file_id": file_id,
                            "file_size": len(self.files[file_id]),
                            "file_path": f"documents/{file_id}",
                        }
                    )
                case "getChat":
                    info = self.chats.get(str(payload["chat_id"]))
                    return (
                        self._ok(info) if info else self._error(400, "Bad Request: chat not found")
                    )
                case "getChatMember":
                    admin = str(payload["chat_id"]) in self.admins
                    return self._ok(
                        {"status": "administrator" if admin else "left", "can_post_messages": admin}
                    )
                case "getUpdates":
                    pending = self.queued.get(platform, [])
                    offset = int(payload.get("offset") or 0)
                    return self._ok([u for u in pending if int(u["update_id"]) >= offset])
                case "deleteMessage" | "answerCallbackQuery" | "setWebhook" | "deleteWebhook":
                    return self._ok(True)
                case _:
                    return self._error(404, f"Not Found: method {method}")

        return handle

    def _file(self, request: httpx.Request, path: str) -> httpx.Response:
        file_id = path.rsplit("/", 1)[-1]
        if file_id not in self.files:
            return httpx.Response(404)
        return httpx.Response(200, content=self.files[file_id])


def bot_update(
    update_id: int,
    chat_id: int | str,
    *,
    text: str | None = None,
    callback: str | None = None,
    voice: tuple[str, int] | None = None,
    document: tuple[str, str, str] | None = None,
    contact: tuple[str, int | str] | None = None,
    name: str = "Maryam",
    language: str = "en",
) -> dict[str, Any]:
    sender = {"id": chat_id, "is_bot": False, "first_name": name, "language_code": language}
    chat = {"id": chat_id, "type": "private", "first_name": name}
    if callback is not None:
        return {
            "update_id": update_id,
            "callback_query": {
                "id": f"cb{update_id}",
                "from": sender,
                "message": {"message_id": 1, "chat": chat, "date": 0},
                "data": callback,
            },
        }
    message: dict[str, Any] = {"message_id": update_id, "from": sender, "chat": chat, "date": 0}
    if text is not None:
        message["text"] = text
    if voice is not None:
        message["voice"] = {"file_id": voice[0], "duration": voice[1], "mime_type": "audio/ogg"}
    if document is not None:
        message["document"] = {
            "file_id": document[0],
            "file_name": document[1],
            "mime_type": document[2],
            "file_size": 1000,
        }
    if contact is not None:
        message["contact"] = {"phone_number": contact[0], "user_id": contact[1], "first_name": name}
    return {"update_id": update_id, "message": message}


@dataclass
class CoreMock:
    salary_ads: int = 23
    approvals: dict[str, dict[str, Any]] = field(default_factory=dict)
    messages: list[dict[str, Any]] = field(default_factory=list)
    renders: list[dict[str, Any]] = field(default_factory=list)
    connector_calls: list[dict[str, Any]] = field(default_factory=list)
    transcripts: dict[str, str] = field(default_factory=dict)
    files: dict[str, bytes] = field(default_factory=dict)
    match_scores: list[dict[str, Any]] = field(default_factory=list)
    fail_messages_to: set[str] = field(default_factory=set)
    pressed: list[str] = field(default_factory=list)
    chat_files: dict[str, bytes] = field(default_factory=dict)
    too_early: int = 0

    def install(self, router: respx.MockRouter) -> None:
        router.post(f"{CORE_HOST}/oauth/token").mock(side_effect=self._token)
        router.post(f"{CORE}/approvals").mock(side_effect=self._approval)
        router.post(url__regex=rf"{CORE}/approvals/.+/decision").mock(
            return_value=httpx.Response(200, json={"status": "decided"})
        )
        router.get(f"{CORE}/search/jobs").mock(side_effect=self._salary)
        router.post(f"{CORE}/grants").mock(return_value=httpx.Response(201, json={"id": "grt_1"}))
        router.post(f"{CORE}/otp").mock(return_value=httpx.Response(201, json={"id": "otp_1"}))
        router.post(url__regex=rf"{CORE}/otp/.+/verify").mock(side_effect=self._otp)
        router.put(f"{CORE}/agents/memory").mock(
            return_value=httpx.Response(200, json={"id": "mem_1"})
        )
        router.get(f"{CORE}/agents/memory").mock(
            return_value=httpx.Response(
                200,
                json={"items": [{"id": "mem_1", "key": "interview_hours", "value": "Saturday"}]},
            )
        )
        router.delete(url__regex=rf"{CORE}/agents/memory/.+").mock(return_value=httpx.Response(204))
        router.post(f"{CORE}/checkout-sessions").mock(
            return_value=httpx.Response(201, json={"id": "cs_1", "url": "http://pay.test/cs_1"})
        )
        # The actual HTTP client encodes colons inside one path segment.
        bot = rf"{CORE}/connectors/bot(?::|%3A)niroo(?::|%3A)\w+"
        router.post(url__regex=rf"{bot}/replies").mock(side_effect=self._reply)
        router.post(url__regex=rf"{bot}/callback-answers").mock(side_effect=self._press)
        router.post(url__regex=rf"{bot}/files").mock(side_effect=self._chat_file)
        router.post(url__regex=rf"{CORE}/connectors/.+/verify_admin").mock(
            return_value=httpx.Response(
                200, json={"bot_is_admin": True, "title": "Cafe channel", "connection_id": "con_1"}
            )
        )
        router.post(url__regex=rf"{CORE}/connectors/.+/.+").mock(side_effect=self._connector)
        router.post(f"{CORE}/documents/render").mock(side_effect=self._render)
        router.post(f"{CORE}/documents/parse").mock(
            return_value=httpx.Response(
                200, json={"fields": {"skills": {"value": ["Espresso"], "confidence": 0.9}}}
            )
        )
        router.post(url__regex=rf"{CORE}/dsr/.+/result").mock(return_value=httpx.Response(204))
        router.post(f"{CORE}/messages").mock(side_effect=self._message)
        router.post(f"{CORE}/ai/audio/transcriptions").mock(side_effect=self._transcribe)
        router.get(url__regex=rf"{CORE}/files/[^/]+/content").mock(side_effect=self._file)
        router.post(f"{CORE}/files").mock(side_effect=self._upload)
        router.delete(url__regex=rf"{CORE}/files/[^/]+$").mock(return_value=httpx.Response(204))
        router.post(f"{CORE}/match/score").mock(side_effect=self._match)
        router.post(f"{CORE}/usage").mock(return_value=httpx.Response(202, json={"ok": True}))
        router.get(f"{CORE}/reference/holidays").mock(
            return_value=httpx.Response(200, json={"dates": []})
        )

    def _token(self, request: httpx.Request) -> httpx.Response:
        form = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
        client_id = form.get("client_id", "niroo")
        audience = form.get("audience", "resana-platform")
        return httpx.Response(
            200,
            json={"access_token": service_token(client_id, audience), "expires_in": 600},
        )

    def _approval(self, request: httpx.Request) -> httpx.Response:
        approval_id = f"apr_{secrets.token_hex(8)}"
        self.approvals[approval_id] = json.loads(request.content)
        return httpx.Response(201, json={"id": approval_id})

    def _salary(self, request: httpx.Request) -> httpx.Response:
        city = request.url.params.get("city", "Shiraz")
        items = [
            {
                "city": city,
                "province": "Fars",
                "salary_min": 140_000_000 + i * 2_000_000,
                "salary_max": 170_000_000 + i * 2_000_000,
                "posted_at": "2026-09-20",
            }
            for i in range(self.salary_ads)
        ]
        return httpx.Response(200, json={"items": items})

    def _otp(self, request: httpx.Request) -> httpx.Response:
        if b"123456" in request.content:
            return httpx.Response(200, json={"step_up_token": "su"})
        return httpx.Response(422, json={"code": "otp_invalid"})

    def _message(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        if body["to"] in self.fail_messages_to:
            return httpx.Response(502, json={"code": "channel_unreachable"})
        body["idempotency_key"] = request.headers.get("Idempotency-Key")
        self.messages.append(body)
        return httpx.Response(202, json={"id": f"msg_{len(self.messages)}", "status": "queued"})

    def _early(self, code: str) -> httpx.Response | None:
        if not self.too_early:
            return None
        self.too_early -= 1
        return httpx.Response(404, json={"type": f"https://core.test/problems/{code}"})

    def _reply(self, request: httpx.Request) -> httpx.Response:
        if early := self._early("update_not_found"):
            return early
        body = json.loads(request.content)
        if str(body["chat_id"]) in self.fail_messages_to:
            return httpx.Response(403, json={"type": "https://core.test/problems/blocked"})
        self.messages.append(
            {
                "to": str(body["chat_id"]),
                "channel": request.url.path.split("/")[-2].rsplit(":", 1)[-1],
                "text": body["text"],
                "buttons": body.get("buttons") or [],
                "idempotency_key": request.headers.get("Idempotency-Key"),
            }
        )
        return httpx.Response(202, json={"message_id": f"msg_{len(self.messages)}"})

    def _press(self, request: httpx.Request) -> httpx.Response:
        if early := self._early("callback_not_found"):
            return early
        self.pressed.append(json.loads(request.content)["callback_query_id"])
        return httpx.Response(200, json={"ok": True})

    def _chat_file(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        content = self.chat_files.get(body["file_id"])
        if content is None or not body.get("org_id"):
            return httpx.Response(404 if body.get("org_id") else 422, json={"type": "not_found"})
        file_id = f"file_{secrets.token_hex(6)}"
        self.files[file_id] = content
        return httpx.Response(201, json={"file_id": file_id, "status": "unscanned"})

    def _connector(self, request: httpx.Request) -> httpx.Response:
        self.connector_calls.append(
            {"path": request.url.path, "body": json.loads(request.content or b"{}")}
        )
        return httpx.Response(
            200,
            json={"external_id": f"post_{len(self.connector_calls)}", "url": "https://ble.ir/c/1"},
        )

    def _render(self, request: httpx.Request) -> httpx.Response:
        self.renders.append(json.loads(request.content))
        return httpx.Response(
            200, content=b"%PDF-1.7 niroo", headers={"content-type": "application/pdf"}
        )

    def _transcribe(self, request: httpx.Request) -> httpx.Response:
        for marker, transcript in self.transcripts.items():
            if marker.encode() in request.content:
                return httpx.Response(200, json={"text": transcript, "language": "en"})
        return httpx.Response(503, json={"code": "asr_unavailable"})

    def _file(self, request: httpx.Request) -> httpx.Response:
        file_id = request.url.path.split("/")[-2]
        content = self.files.get(file_id)
        if content is None:
            return httpx.Response(404, json={"code": "not_found"})
        return httpx.Response(
            200, content=content, headers={"content-type": "application/octet-stream"}
        )

    def _upload(self, request: httpx.Request) -> httpx.Response:
        file_id = f"file_{secrets.token_hex(6)}"
        self.files[file_id] = request.content
        return httpx.Response(201, json={"id": file_id, "status": "clean"})

    def _match(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        self.match_scores.append(body)
        evidence = [c for c in body.get("criteria", []) if c.get("evidence")]
        return httpx.Response(200, json={"score": min(1.0, 0.2 + 0.15 * len(evidence))})

    def sent_to(self, to: str) -> list[dict[str, Any]]:
        return [m for m in self.messages if m["to"] == to]


async def run_admin(url: str, *statements: str) -> None:
    engine = create_async_engine(url, isolation_level="AUTOCOMMIT")
    async with engine.connect() as conn:
        for statement in statements:
            await conn.execute(text(statement))
    await engine.dispose()


def create_app_role(admin_url: str, role: str = "niroo", password: str = "niroo") -> None:
    """Make the role the services use. A server that already runs may still have it."""
    create = f"CREATE ROLE {role} LOGIN PASSWORD '{password}' NOSUPERUSER"
    asyncio.run(
        run_admin(
            admin_url,
            f"DO $$ BEGIN {create}; EXCEPTION WHEN duplicate_object THEN NULL; END $$",
        )
    )


def drop_database(admin_url: str, dbname: str) -> None:
    asyncio.run(run_admin(admin_url, f"DROP DATABASE IF EXISTS {dbname} WITH (FORCE)"))


def create_database(admin_url: str, dbname: str, *, schema: str, owner: str = "niroo") -> str:
    base = admin_url.rsplit("/", 1)[0]
    if not admin_url.endswith(f"/{dbname}"):
        asyncio.run(run_admin(admin_url, f"CREATE DATABASE {dbname}"))
    target = f"{base}/{dbname}"
    asyncio.run(
        run_admin(
            target,
            f"GRANT CREATE ON DATABASE {dbname} TO {owner}",
            f"CREATE SCHEMA {schema} AUTHORIZATION {owner}",
        )
    )
    user, _, rest = target.partition("@")
    scheme = user.split("//")[0]
    return f"{scheme}//{owner}:{owner}@{rest}"
