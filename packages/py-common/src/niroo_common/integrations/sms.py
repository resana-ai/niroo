from dataclasses import dataclass
from typing import Any

import httpx


class SmsError(Exception):
    pass


def local_number(e164: str) -> str:
    digits = e164.strip()
    if digits.startswith("+98"):
        return "0" + digits[3:]
    if digits.startswith("98") and len(digits) == 12:
        return "0" + digits[2:]
    return digits


@dataclass
class Kavenegar:
    api_key: str
    http: httpx.AsyncClient
    sender: str | None = None
    otp_template: str | None = None
    base_url: str = "https://api.kavenegar.com/v1"

    async def _call(self, method: str, params: dict[str, Any]) -> Any:
        try:
            response = await self.http.post(
                f"{self.base_url}/{self.api_key}/{method}.json", data=params, timeout=15
            )
        except httpx.HTTPError as exc:
            raise SmsError(f"kavenegar unreachable: {type(exc).__name__}") from exc
        try:
            body = response.json()
        except ValueError as exc:
            raise SmsError(f"kavenegar {response.status_code}") from exc
        status = int((body.get("return") or {}).get("status", response.status_code))
        if status != 200:
            raise SmsError(f"kavenegar {status}: {(body.get('return') or {}).get('message', '')}")
        return body.get("entries")

    async def send(self, to: str, text: str) -> None:
        params: dict[str, Any] = {"receptor": local_number(to), "message": text}
        if self.sender:
            params["sender"] = self.sender
        await self._call("sms/send", params)

    async def send_code(self, to: str, code: str, text: str) -> None:
        if self.otp_template:
            await self._call(
                "verify/lookup",
                {"receptor": local_number(to), "token": code, "template": self.otp_template},
            )
            return
        await self.send(to, text)
