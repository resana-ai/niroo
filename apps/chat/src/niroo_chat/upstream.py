from typing import Any

from niroo_common.platform import PlatformError, ServiceClient


class Upstream:
    def __init__(self, client: ServiceClient) -> None:
        self.client = client

    @staticmethod
    def headers(business: str | None, acting_user: str | None) -> dict[str, str]:
        headers: dict[str, str] = {}
        if business:
            headers["X-Niroo-Business"] = business
        if acting_user:
            headers["X-Niroo-Acting-User"] = acting_user
        return headers

    async def get(
        self,
        path: str,
        *,
        business: str | None = None,
        acting_user: str | None = None,
        **params: Any,
    ) -> Any:
        return await self.client.call(
            "GET",
            f"/internal/v1{path}",
            params=params or None,
            headers=self.headers(business, acting_user),
        )

    async def post(
        self,
        path: str,
        *,
        business: str | None = None,
        acting_user: str | None = None,
        json: Any = None,
        params: dict[str, Any] | None = None,
        files: Any = None,
        timeout: float = 15.0,
        idempotency_key: str | None = None,
    ) -> Any:
        headers = self.headers(business, acting_user)
        if idempotency_key is not None:
            headers["Idempotency-Key"] = idempotency_key
        return await self.client.call(
            "POST",
            f"/internal/v1{path}",
            json=json,
            params=params,
            files=files,
            headers=headers,
            timeout=timeout,
        )


def problem_code(exc: PlatformError) -> str:
    body = exc.body if isinstance(exc.body, dict) else {}
    return str(body.get("code", ""))


def problem_detail(exc: PlatformError) -> str:
    body = exc.body if isinstance(exc.body, dict) else {}
    return str(body.get("detail") or body.get("title") or "")
