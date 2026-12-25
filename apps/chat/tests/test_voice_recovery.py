"""Voice processing must not turn an outage or an overlapping turn into a hire."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest

from niroo_chat import inbound
from niroo_common.integrations.speech import SPEECH_TIMEOUT
from niroo_testkit import bot_update

from .conftest import AGENT, SPEECH, World, send


async def test_chat_reports_unusable_speech_and_never_starts_a_turn(
    client: httpx.AsyncClient, world: World
) -> None:
    world.owner()
    world.bots.files["voice-test"] = b"OggS" + bytes(400)
    world.router.post(f"{SPEECH}/v1/audio/transcriptions").mock(
        return_value=httpx.Response(200, json={"text": None})
    )
    agent = world.router.post(f"{AGENT}/turns").mock(return_value=httpx.Response(500))
    await send(client, "telegram", bot_update(735, 26, voice=("voice-test", 8)))
    assert not agent.called
    assert "type instead" in world.bots.sent_to(26)[-1]["text"]


async def test_when_a_prior_turn_is_still_active_only_ask_to_resend(
    client: httpx.AsyncClient, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    @asynccontextmanager
    async def occupied(*args: Any, ttl: int, **kwargs: Any) -> AsyncIterator[bool]:
        assert ttl > SPEECH_TIMEOUT
        yield False

    monkeypatch.setattr(inbound, "lock", occupied)
    agent = world.router.post(f"{AGENT}/turns").mock(return_value=httpx.Response(500))
    await send(client, "bale", bot_update(721, 25, voice=("voice-test", 6)))
    assert not agent.called
    assert not world.heard
    assert "again after my reply" in world.bots.sent_to(25)[-1]["text"]
