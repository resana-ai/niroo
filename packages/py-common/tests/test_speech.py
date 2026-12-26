"""Validate voice input before a transcript reaches hiring workflows."""

import httpx
import pytest

from niroo_common.integrations.speech import (
    SPEECH_TIMEOUT,
    SpeechUnavailable,
    Transcriber,
    transcript,
)


@pytest.mark.parametrize(
    "data",
    [
        None,
        0,
        [],
        {},
        {"text": False},
        {"text": None},
        {"text": []},
        {"text": "  "},
        {"text": "… ؟"},
        {"text": "a\x00b"},
    ],
)
def test_unusable_speech_is_refused(data: object) -> None:
    with pytest.raises(SpeechUnavailable):
        transcript(data)


async def test_malformed_speech_response_is_recoverable() -> None:
    def reply(request: httpx.Request) -> httpx.Response:
        assert request.extensions["timeout"]["read"] == SPEECH_TIMEOUT
        return httpx.Response(200, content=b"not a transcript")

    async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as http:
        speech = Transcriber("http://speech.test", http)
        with pytest.raises(SpeechUnavailable):
            await speech.transcribe(b"voice", filename="note.ogg", content_type="audio/ogg")


def test_persian_transcripts_preserve_digits_and_words() -> None:
    assert transcript({"text": "  ۳ نفر برای شیراز  "}) == "۳ نفر برای شیراز"
