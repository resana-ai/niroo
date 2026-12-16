import asyncio
import time
import uuid
from typing import Any

import httpx

from niroo_common.integrations.speech import SPEECH_TIMEOUT
from niroo_common.paths import segment
from niroo_common.settings import ServiceSettings


class PlatformError(Exception):
    def __init__(self, status: int, body: Any) -> None:
        super().__init__(f"platform error {status}")
        self.status = status
        self.body = body


class PlatformUnavailable(Exception):
    pass


def seg(value: object) -> str:
    """One identifier inside an address; anything else is answered like an unknown one."""
    found = segment(value)
    if found is None:
        raise PlatformError(404, "not an identifier")
    return found


class TokenProvider:
    def __init__(
        self, *, token_url: str, client_id: str, client_secret: str, http: httpx.AsyncClient
    ) -> None:
        self.token_url = token_url
        self.client_id = client_id
        self.client_secret = client_secret
        self.http = http
        self._cache: dict[str, tuple[str, float]] = {}
        self._lock = asyncio.Lock()

    async def token(self, audience: str, scope: str = "") -> str:
        key = f"{audience}|{scope}"
        cached = self._cache.get(key)
        if cached and cached[1] - 30 > time.time():
            return cached[0]
        async with self._lock:
            cached = self._cache.get(key)
            if cached and cached[1] - 30 > time.time():
                return cached[0]
            try:
                response = await self.http.post(
                    self.token_url,
                    data={
                        "grant_type": "client_credentials",
                        "client_id": self.client_id,
                        "client_secret": self.client_secret,
                        "audience": audience,
                        "scope": scope,
                    },
                )
            except httpx.HTTPError as exc:
                raise PlatformUnavailable(str(exc)) from exc
            if response.status_code >= 400:  # our own sign-in: says nothing about the call
                raise PlatformUnavailable(f"the token endpoint answered {response.status_code}")
            body = response.json()
            token = str(body["access_token"])
            self._cache[key] = (token, time.time() + float(body.get("expires_in", 300)))
            return token


class ServiceClient:
    def __init__(
        self,
        *,
        base_url: str,
        tokens: TokenProvider,
        audience: str,
        http: httpx.AsyncClient,
        retries: int = 2,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.tokens = tokens
        self.audience = audience
        self.http = http
        self.retries = retries

    async def request(
        self,
        method: str,
        path: str,
        *,
        json: Any = None,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        files: Any = None,
        data: Any = None,
        bearer: str | None = None,
        timeout: float = 10.0,
    ) -> httpx.Response:
        token = bearer or await self.tokens.token(self.audience)
        merged = {"Authorization": f"Bearer {token}", **(headers or {})}
        idempotent = method in {"GET", "PUT", "DELETE"} or "Idempotency-Key" in merged
        attempts = self.retries + 1 if idempotent else 1
        last: Exception | None = None
        for attempt in range(attempts):
            try:
                response = await self.http.request(
                    method,
                    f"{self.base_url}{path}",
                    json=json,
                    params=params,
                    headers=merged,
                    files=files,
                    data=data,
                    timeout=timeout,
                )
            except httpx.HTTPError as exc:
                last = exc
                await asyncio.sleep(0.2 * (attempt + 1))
                continue
            if response.status_code in {502, 503, 504} and attempt + 1 < attempts:
                await asyncio.sleep(0.2 * (attempt + 1))
                continue
            return response
        raise PlatformUnavailable(str(last) if last else "upstream unavailable")

    async def call(self, method: str, path: str, **kwargs: Any) -> Any:
        response = await self.request(method, path, **kwargs)
        if response.status_code >= 400:
            try:
                body: Any = response.json()
            except ValueError:
                body = response.text
            raise PlatformError(response.status_code, body)
        if response.status_code == 204 or not response.content:
            return None
        if response.headers.get("content-type", "").startswith(
            "application/json"
        ) or response.headers.get("content-type", "").startswith("application/problem+json"):
            return response.json()
        return response.content


class PlatformClient(ServiceClient):
    async def ai_chat(
        self,
        *,
        prompt_id: str,
        messages: list[dict[str, str]],
        response_format: dict[str, Any] | None = None,
        locale: str = "fa",
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "prompt_id": prompt_id,
            "messages": messages,
            "locale": locale,
            "timeout_seconds": 18,
        }
        if response_format is not None:
            body["response_format"] = response_format
        result: dict[str, Any] = await self.call(
            "POST", "/ai/chat/completions", json=body, timeout=20
        )
        return result

    async def transcribe(
        self,
        *,
        audio: bytes,
        filename: str,
        content_type: str,
        language: str = "fa",
        hint: str | None = None,
    ) -> dict[str, Any]:
        data = {"language": language}
        if hint:
            data["prompt"] = hint
        result: dict[str, Any] = await self.call(
            "POST",
            "/ai/audio/transcriptions",
            files={"file": (filename, audio, content_type)},
            data=data,
            timeout=SPEECH_TIMEOUT,
        )
        return result

    async def send_message(
        self,
        *,
        channel: str,
        to: str,
        text: str,
        buttons: list[list[dict[str, str]]] | None = None,
        priority: str = "normal",
        key: str,
    ) -> dict[str, Any]:
        body = {
            "channel": channel,
            "to": to,
            "text": text,
            "buttons": buttons or [],
            "priority": priority,
            "product": "niroo",
        }
        result: dict[str, Any] = await self.call(
            "POST", "/messages", json=body, headers={"Idempotency-Key": key}
        )
        return result

    async def create_approval(
        self,
        *,
        subject: str,
        action: str,
        action_class: str,
        summary: str,
        payload: dict[str, Any],
        tenant: str,
        key: str,
    ) -> dict[str, Any]:
        body = {
            "agent": "niroo",
            "subject": subject,
            "action": action,
            "class": action_class,
            "summary": summary,
            "payload": payload,
            "tenant": tenant,
        }
        result: dict[str, Any] = await self.call(
            "POST", "/approvals", json=body, headers={"Idempotency-Key": key}
        )
        return result

    async def decide_approval(
        self,
        approval_id: str,
        *,
        decision: str,
        decided_by: str,
        payload: dict[str, Any] | None,
        user_token: str | None,
    ) -> dict[str, Any]:
        body = {"decision": decision, "decided_by": decided_by, "payload": payload}
        result: dict[str, Any] = await self.call(
            "POST",
            f"/approvals/{seg(approval_id)}/decision",
            json=body,
            bearer=user_token,
            headers={"Idempotency-Key": f"{approval_id}:{decision}"},
        )
        return result

    async def start_run(self, *, subject: str, tenant: str, key: str) -> dict[str, Any]:
        result: dict[str, Any] = await self.call(
            "POST",
            "/agents/runs",
            json={"agent": "niroo", "subject": subject, "tenant": tenant},
            headers={"Idempotency-Key": key},
        )
        return result

    async def memory(self, tenant: str) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = (
            await self.call("GET", "/agents/memory", params={"agent": "niroo", "tenant": tenant})
        )["items"]
        return result

    async def put_memory(self, *, tenant: str, key: str, value: str) -> dict[str, Any]:
        result: dict[str, Any] = await self.call(
            "PUT",
            "/agents/memory",
            json={"agent": "niroo", "tenant": tenant, "key": key, "value": value},
        )
        return result

    async def delete_memory(self, item_id: str) -> None:
        await self.call("DELETE", f"/agents/memory/{seg(item_id)}")

    async def match_score(self, *, criteria: list[dict[str, Any]], tenant: str) -> dict[str, Any]:
        result: dict[str, Any] = await self.call(
            "POST", "/match/score", json={"criteria": criteria, "tenant": tenant}
        )
        return result

    async def salary_stats(
        self, *, role: str, city: str, province: str | None, window_days: int
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {
            "q": role,
            "city": city,
            "window_days": window_days,
            "fields": "salary",
            "per_page": 50,
        }
        if province:
            params["province"] = province
        result: list[dict[str, Any]] = []
        for page in range(1, 11):
            response = await self.call("GET", "/search/jobs", params={**params, "page": page})
            items = response["items"]
            result.extend(items)
            if not items or len(result) >= response.get("total", len(result)):
                break
        return result

    async def render(self, *, template: str, html: str, file_name: str) -> bytes:
        result: bytes = await self.call(
            "POST",
            "/documents/render",
            json={"template": template, "html": html, "format": "pdf", "file_name": file_name},
            headers={"Idempotency-Key": uuid.uuid4().hex},
            timeout=30,
        )
        return result

    async def parse_document(self, *, file_id: str) -> dict[str, Any]:
        result: dict[str, Any] = await self.call(
            "POST",
            "/documents/parse",
            json={"file_id": file_id, "retain": False, "kind": "cv"},
            timeout=30,
        )
        return result

    async def upload_file(
        self, *, content: bytes, name: str, content_type: str, tenant: str
    ) -> dict[str, Any]:
        result: dict[str, Any] = await self.call(
            "POST",
            "/files",
            files={"file": (name, content, content_type)},
            data={"tenant": tenant, "product": "niroo"},
            timeout=30,
        )
        return result

    async def file_url(self, file_id: str, *, ttl_seconds: int = 300) -> str:
        result: dict[str, Any] = await self.call(
            "GET", f"/files/{seg(file_id)}/url", params={"ttl": ttl_seconds}
        )
        return str(result["url"])

    async def file_content(self, file_id: str) -> bytes:
        result: bytes = await self.call("GET", f"/files/{seg(file_id)}/content", timeout=30)
        return result

    async def delete_file(self, file_id: str) -> None:
        await self.call("DELETE", f"/files/{seg(file_id)}")

    async def create_checkout(
        self, *, product: str, amount_rial: int, tenant: str, return_url: str, key: str
    ) -> dict[str, Any]:
        body = {
            "product": "niroo",
            "item": product,
            "amount": {"amount": amount_rial, "currency": "IRR"},
            "tenant": tenant,
            "return_url": return_url,
        }
        result: dict[str, Any] = await self.call(
            "POST", "/checkout-sessions", json=body, headers={"Idempotency-Key": key}
        )
        return result

    async def entitlements(self, tenant: str) -> dict[str, Any]:
        result: dict[str, Any] = await self.call(
            "GET", "/entitlements", params={"product": "niroo", "tenant": tenant}
        )
        return result

    async def report_usage(self, *, tenant: str, meter: str, quantity: float, key: str) -> None:
        await self.call(
            "POST",
            "/usage",
            json={"product": "niroo", "tenant": tenant, "meter": meter, "quantity": quantity},
            headers={"Idempotency-Key": key},
        )

    async def send_otp(self, *, phone: str, purpose: str) -> dict[str, Any]:
        result: dict[str, Any] = await self.call(
            "POST", "/otp", json={"destination": phone, "channel": "sms", "purpose": purpose}
        )
        return result

    async def verify_otp(self, otp_id: str, code: str) -> dict[str, Any]:
        result: dict[str, Any] = await self.call(
            "POST", f"/otp/{seg(otp_id)}/verify", json={"code": code}
        )
        return result

    async def grant(
        self,
        *,
        candidate_id: str,
        phone: str,
        purpose: str,
        tenant: str,
        kind: str = "candidate",
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """A candidate has no Resana account, so Core needs the phone they gave as the contact."""
        result: dict[str, Any] = await self.call(
            "POST",
            "/grants",
            json={
                "subject": f"{kind}:niroo:{candidate_id}",
                "contact": phone,
                "purpose": purpose,
                "audience": tenant,
                "product": "niroo",
            },
            headers={"Idempotency-Key": idempotency_key or uuid.uuid4().hex},
        )
        return result

    async def put_hire(self, ref_id: str, record: dict[str, Any], *, org: str) -> None:
        await self.call("PUT", f"/hires/{seg(ref_id)}", json=record, headers={"X-Resana-Org": org})

    async def dsr_result(self, dsr_id: str, *, result: dict[str, Any]) -> None:
        await self.call("POST", f"/dsr/{seg(dsr_id)}/result", json=result)

    async def connector(
        self,
        provider: str,
        action: str,
        payload: dict[str, Any],
        *,
        org: str,
        key: str | None = None,
    ) -> dict[str, Any]:
        """One action of Core's older channel connector, for a channel the business connected
        before the integrations hub."""
        headers = {"X-Resana-Org": org}
        if key:
            headers["Idempotency-Key"] = key
        result: dict[str, Any] = await self.call(
            "POST", f"/connectors/{seg(provider)}/{seg(action)}", json=payload, headers=headers
        )
        return result

    async def integration_call(
        self,
        *,
        org: str,
        provider: str,
        action: str,
        arguments: dict[str, Any],
        key: str | None = None,
    ) -> dict[str, Any] | None:
        """One action of a service the business connected in Core's integrations hub (its
        Telegram or Bale bot). ``None`` when it is not connected there."""
        headers = {"X-Resana-Org": org}
        if key:
            headers["Idempotency-Key"] = key
        response = await self.request(
            "POST",
            f"/integrations/providers/{seg(provider)}/actions/{seg(action)}",
            json={"arguments": arguments},
            headers=headers,
        )
        if response.status_code in {404, 409}:
            return None
        if response.status_code >= 400:
            try:
                body: Any = response.json()
            except ValueError:
                body = response.text
            raise PlatformError(response.status_code, body)
        result: dict[str, Any] = dict(response.json().get("result") or {})
        return result

    async def companion_task(self, org: str, task: dict[str, Any]) -> dict[str, Any]:
        """Queue work for the browser the business paired in Core (post, read applicants or
        close a board ad). The task's idempotency key makes a retry queue it once."""
        headers = {"X-Resana-Org": org}
        if task.get("idempotency_key"):
            headers["Idempotency-Key"] = str(task["idempotency_key"])
        result: dict[str, Any] = await self.call(
            "POST", "/companion/tasks", json=task, headers=headers
        )
        return result

    async def companion_get(self, org: str, task_id: str) -> dict[str, Any] | None:
        """One task with its payload and result; ``None`` when Core does not know it."""
        response = await self.request(
            "GET", f"/companion/tasks/{seg(task_id)}", headers={"X-Resana-Org": org}
        )
        if response.status_code == 404:
            return None
        if response.status_code >= 400:
            raise PlatformError(response.status_code, response.text)
        return dict(response.json())

    async def companion_tasks(
        self, org: str, *, ref: str | None = None, open_only: bool = False
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"open_only": str(open_only).lower()}
        if ref:
            params["ref"] = ref
        body = await self.call(
            "GET", "/companion/tasks", params=params, headers={"X-Resana-Org": org}
        )
        return list((body or {}).get("items", []))

    async def companion_cancel(self, org: str, task_id: str) -> None:
        await self.call(
            "POST",
            f"/companion/tasks/{seg(task_id)}/cancel",
            headers={"X-Resana-Org": org, "Idempotency-Key": f"cancel:{task_id}"},
        )

    async def file_bytes(self, file_id: str) -> bytes:
        """A file kept in Core (for example a résumé the paired browser uploaded)."""
        url = await self.file_url(file_id, ttl_seconds=120)
        try:
            response = await self.http.get(url, timeout=30)
        except httpx.HTTPError as exc:
            raise PlatformUnavailable(str(exc)) from exc
        if response.status_code >= 400:
            raise PlatformError(response.status_code, response.text[:200])
        return response.content

    async def companion_status(self, org: str) -> dict[str, Any] | None:
        """Browsers paired with the business and their open work; ``None`` when Core can't say."""
        try:
            body = await self.call("GET", "/companion/status", headers={"X-Resana-Org": org})
        except PlatformError, PlatformUnavailable:
            return None
        return dict(body or {})

    async def hub_providers(self, org: str) -> set[str]:
        """The services the business has connected and working in Core's integrations hub."""
        body = await self.call("GET", "/integrations/connections", headers={"X-Resana-Org": org})
        return {
            str(item.get("provider"))
            for item in (body or {}).get("items", [])
            if item.get("status") == "active" and not item.get("legacy")
        }

    async def holidays(self, year: int) -> list[str]:
        result: list[str] = (
            await self.call("GET", "/reference/holidays", params={"year": year, "region": "IR"})
        )["dates"]
        return result


def build_clients(
    settings: ServiceSettings, http: httpx.AsyncClient
) -> tuple[TokenProvider, PlatformClient]:
    tokens = TokenProvider(
        token_url=settings.oauth_endpoint,
        client_id=settings.client_id,
        client_secret=settings.client_secret.get_secret_value(),
        http=http,
    )
    core = tokens
    if settings.platform_token_url:
        core = TokenProvider(
            token_url=settings.platform_token_url,
            client_id=settings.platform_client_id or settings.client_id,
            client_secret=(
                settings.platform_client_secret or settings.client_secret
            ).get_secret_value(),
            http=http,
        )
    platform = PlatformClient(
        base_url=settings.platform_api_url, tokens=core, audience="resana-platform", http=http
    )
    return tokens, platform


def internal_client(
    settings: ServiceSettings, tokens: TokenProvider, http: httpx.AsyncClient, base_url: str
) -> ServiceClient:
    return ServiceClient(
        base_url=base_url, tokens=tokens, audience=settings.internal_audience, http=http
    )
