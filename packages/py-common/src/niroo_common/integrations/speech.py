from dataclasses import dataclass

import httpx


class SpeechUnavailable(Exception):
    pass


SPEECH_TIMEOUT = 120


def transcript(payload: object) -> str:
    """An invalid provider response must not turn into an applicant's words."""
    value = payload.get("text") if isinstance(payload, dict) else None
    if not isinstance(value, str) or "\x00" in value or not any(c.isalnum() for c in value):
        raise SpeechUnavailable("unusable transcript")
    return value.strip()


@dataclass
class Transcriber:
    base_url: str
    http: httpx.AsyncClient
    model: str = "Systran/faster-whisper-small"
    api_key: str | None = None
    language: str | None = None

    async def transcribe(
        self, audio: bytes, *, filename: str, content_type: str, hint: str | None = None
    ) -> str:
        data = {"model": self.model, "response_format": "json"}
        if self.language:
            data["language"] = self.language
        if hint:
            data["prompt"] = hint
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        try:
            response = await self.http.post(
                f"{self.base_url.rstrip('/')}/v1/audio/transcriptions",
                data=data,
                files={"file": (filename, audio, content_type)},
                headers=headers,
                timeout=SPEECH_TIMEOUT,
            )
        except httpx.HTTPError as exc:
            raise SpeechUnavailable(f"speech service unreachable: {type(exc).__name__}") from exc
        if response.status_code >= 400:
            raise SpeechUnavailable(f"speech service returned {response.status_code}")
        try:
            return transcript(response.json())
        except ValueError as exc:
            raise SpeechUnavailable("malformed transcription response") from exc
