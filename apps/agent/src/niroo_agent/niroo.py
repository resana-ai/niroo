from typing import Any

from niroo_common.platform import PlatformError, ServiceClient


class NirooApi:
    def __init__(self, client: ServiceClient) -> None:
        self.client = client

    @staticmethod
    def _headers(business: str | None) -> dict[str, str]:
        return {"X-Niroo-Business": business} if business else {}

    async def get(self, path: str, *, business: str | None = None, **params: Any) -> Any:
        return await self.client.call(
            "GET", f"/internal/v1{path}", params=params or None, headers=self._headers(business)
        )

    async def post(
        self,
        path: str,
        *,
        business: str | None = None,
        json: Any = None,
        params: dict[str, Any] | None = None,
        timeout: float = 30.0,
    ) -> Any:
        return await self.client.call(
            "POST",
            f"/internal/v1{path}",
            json=json,
            params=params,
            headers=self._headers(business),
            timeout=timeout,
        )

    async def patch(self, path: str, *, business: str | None = None, json: Any = None) -> Any:
        return await self.client.call(
            "PATCH", f"/internal/v1{path}", json=json, headers=self._headers(business)
        )

    async def put(self, path: str, *, business: str | None = None, json: Any = None) -> Any:
        return await self.client.call(
            "PUT", f"/internal/v1{path}", json=json, headers=self._headers(business), timeout=30.0
        )


def problem_code(exc: PlatformError) -> str:
    body = exc.body if isinstance(exc.body, dict) else {}
    return str(body.get("code", ""))


def problem_detail(exc: PlatformError) -> str:
    body = exc.body if isinstance(exc.body, dict) else {}
    return str(body.get("detail") or body.get("title") or "")
