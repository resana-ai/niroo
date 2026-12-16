from dataclasses import dataclass
from typing import Any

import httpx


class PaymentError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class PaymentRequest:
    authority: str
    url: str


@dataclass(frozen=True, slots=True)
class PaymentVerification:
    paid: bool
    ref_id: str | None
    already: bool


@dataclass
class Zarinpal:
    merchant_id: str
    http: httpx.AsyncClient
    sandbox: bool = False

    @property
    def host(self) -> str:
        return "https://sandbox.zarinpal.com" if self.sandbox else "https://payment.zarinpal.com"

    async def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        try:
            response = await self.http.post(
                f"{self.host}/pg/v4/payment/{path}.json",
                json=body,
                headers={"Accept": "application/json"},
                timeout=20,
            )
        except httpx.HTTPError as exc:
            raise PaymentError(f"zarinpal unreachable: {type(exc).__name__}") from exc
        try:
            payload: dict[str, Any] = response.json()
        except ValueError as exc:
            raise PaymentError(f"zarinpal {response.status_code}") from exc
        return payload

    async def request(
        self, *, amount_rial: int, callback_url: str, description: str, mobile: str | None = None
    ) -> PaymentRequest:
        body: dict[str, Any] = {
            "merchant_id": self.merchant_id,
            "amount": amount_rial,
            "currency": "IRR",
            "callback_url": callback_url,
            "description": description,
        }
        if mobile:
            body["metadata"] = {"mobile": mobile}
        payload = await self._post("request", body)
        data = payload.get("data") or {}
        if int(data.get("code", 0)) != 100 or not data.get("authority"):
            raise PaymentError(f"zarinpal request rejected: {payload.get('errors')}")
        authority = str(data["authority"])
        return PaymentRequest(authority, f"{self.host}/pg/StartPay/{authority}")

    async def verify(self, *, amount_rial: int, authority: str) -> PaymentVerification:
        payload = await self._post(
            "verify",
            {"merchant_id": self.merchant_id, "amount": amount_rial, "authority": authority},
        )
        data = payload.get("data") or {}
        code = int(data.get("code", 0)) if data else 0
        if code in {100, 101}:
            return PaymentVerification(True, str(data.get("ref_id")), code == 101)
        return PaymentVerification(False, None, False)
