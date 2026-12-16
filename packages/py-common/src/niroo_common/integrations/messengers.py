from dataclasses import dataclass
from typing import Any, Literal

import httpx

Platform = Literal["telegram", "bale"]
Buttons = list[list[dict[str, str]]]
BASE_URLS: dict[str, str] = {"telegram": "https://api.telegram.org", "bale": "https://tapi.bale.ai"}
TEXT_LIMIT = 4000
CALLBACK_LIMIT = 64


class BotApiError(Exception):
    def __init__(self, status: int, description: str) -> None:
        super().__init__(f"bot api {status}: {description}")
        self.status = status
        self.description = description


class BotUnavailable(Exception):
    pass


def keyboard(buttons: Buttons | None) -> dict[str, Any] | None:
    if not buttons:
        return None
    rows: list[list[dict[str, Any]]] = []
    for row in buttons:
        line = []
        for button in row:
            if button.get("web_app"):
                line.append({"text": button["text"], "web_app": {"url": button["web_app"]}})
            elif button.get("url"):
                line.append({"text": button["text"], "url": button["url"]})
            elif button.get("data"):
                data = button["data"]
                if len(data.encode()) > CALLBACK_LIMIT:
                    raise ValueError(f"callback data longer than {CALLBACK_LIMIT} bytes: {data}")
                line.append({"text": button["text"], "callback_data": data})
        if line:
            rows.append(line)
    return {"inline_keyboard": rows} if rows else None


def chunks(text: str, limit: int = TEXT_LIMIT) -> list[str]:
    if len(text) <= limit:
        return [text]
    parts: list[str] = []
    current = ""
    for line in text.split("\n"):
        while len(line) > limit:
            parts.append(line[:limit])
            line = line[limit:]
        candidate = f"{current}\n{line}" if current else line
        if len(candidate) > limit:
            parts.append(current)
            current = line
        else:
            current = candidate
    if current:
        parts.append(current)
    return parts


@dataclass
class MessengerBot:
    platform: Platform
    token: str
    http: httpx.AsyncClient
    base_url: str | None = None

    @property
    def root(self) -> str:
        return (self.base_url or BASE_URLS[self.platform]).rstrip("/")

    async def call(
        self, method: str, payload: dict[str, Any] | None = None, timeout: float = 20
    ) -> Any:
        try:
            response = await self.http.post(
                f"{self.root}/bot{self.token}/{method}", json=payload or {}, timeout=timeout
            )
        except httpx.HTTPError as exc:
            raise BotUnavailable(f"{self.platform} unreachable: {type(exc).__name__}") from exc
        try:
            body = response.json()
        except ValueError as exc:
            raise BotApiError(response.status_code, response.text[:200]) from exc
        if not body.get("ok"):
            raise BotApiError(
                int(body.get("error_code", response.status_code)), str(body.get("description", ""))
            )
        return body.get("result")

    async def me(self) -> dict[str, Any]:
        result: dict[str, Any] = await self.call("getMe")
        return result

    async def send(
        self, chat_id: str | int, text: str, buttons: Buttons | None = None
    ) -> list[int]:
        markup = keyboard(buttons)
        parts = chunks(text or " ")
        sent: list[int] = []
        for index, part in enumerate(parts):
            payload: dict[str, Any] = {
                "chat_id": chat_id,
                "text": part,
                "disable_web_page_preview": True,
            }
            if markup and index == len(parts) - 1:
                payload["reply_markup"] = markup
            message = await self.call("sendMessage", payload)
            sent.append(int(message["message_id"]))
        return sent

    async def ask_contact(self, chat_id: str | int, text: str, label: str) -> None:
        await self.call(
            "sendMessage",
            {
                "chat_id": chat_id,
                "text": text,
                "reply_markup": {
                    "keyboard": [[{"text": label, "request_contact": True}]],
                    "one_time_keyboard": True,
                    "resize_keyboard": True,
                },
            },
        )

    async def clear_keyboard(self, chat_id: str | int, text: str) -> None:
        await self.call(
            "sendMessage",
            {"chat_id": chat_id, "text": text, "reply_markup": {"remove_keyboard": True}},
        )

    async def answer_callback(self, callback_id: str, text: str | None = None) -> None:
        payload: dict[str, Any] = {"callback_query_id": callback_id}
        if text:
            payload["text"] = text[:190]
        await self.call("answerCallbackQuery", payload)

    async def download(self, file_id: str, max_bytes: int) -> bytes:
        info = await self.call("getFile", {"file_id": file_id})
        size = int(info.get("file_size") or 0)
        if size and size > max_bytes:
            raise BotApiError(413, "file too large")
        try:
            response = await self.http.get(
                f"{self.root}/file/bot{self.token}/{info['file_path']}", timeout=60
            )
        except httpx.HTTPError as exc:
            raise BotUnavailable(str(exc)) from exc
        if response.status_code >= 400:
            raise BotApiError(response.status_code, "file download failed")
        if len(response.content) > max_bytes:
            raise BotApiError(413, "file too large")
        return response.content

    async def chat(self, chat: str | int) -> dict[str, Any]:
        result: dict[str, Any] = await self.call("getChat", {"chat_id": chat})
        return result

    async def member(self, chat: str | int, user_id: int) -> dict[str, Any]:
        result: dict[str, Any] = await self.call(
            "getChatMember", {"chat_id": chat, "user_id": user_id}
        )
        return result

    async def delete(self, chat: str | int, message_id: int) -> None:
        await self.call("deleteMessage", {"chat_id": chat, "message_id": message_id})

    async def set_webhook(self, url: str, secret: str) -> None:
        await self.call(
            "setWebhook",
            {"url": url, "secret_token": secret, "allowed_updates": ["message", "callback_query"]},
        )

    async def delete_webhook(self) -> None:
        await self.call("deleteWebhook", {"drop_pending_updates": False})

    async def updates(self, offset: int | None, timeout: int = 25) -> list[dict[str, Any]]:
        payload: dict[str, Any] = {
            "timeout": timeout,
            "allowed_updates": ["message", "callback_query"],
        }
        if offset is not None:
            payload["offset"] = offset
        result: list[dict[str, Any]] = await self.call("getUpdates", payload, timeout=timeout + 10)
        return result
