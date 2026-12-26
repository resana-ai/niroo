"""Optional CPU speech system check. Use only synthetic Ogg Opus in a disposable environment."""

import os
import secrets

import anyio
import pytest

from niroo_common.integrations.speech import Transcriber

from .conftest import Stack, button, texts
from .test_conversations import approve_barista_ad, complete_hire, owner_on_bale

pytestmark = [
    pytest.mark.system,
    pytest.mark.skipif(
        not os.environ.get("NIROO_TEST_PERSIAN_OGG"),
        reason="isolated Persian speech fixture required",
    ),
]


async def test_cpu_voice_correction_and_hire(stack: Stack) -> None:
    owner = await owner_on_bale(stack)
    audio = await anyio.Path(os.environ["NIROO_TEST_PERSIAN_OGG"]).read_bytes()
    assert audio.startswith(b"OggS")
    assert b"OpusHead" in audio[:100]
    file_id = f"speech-{secrets.token_hex(4)}"
    stack.bots.files[file_id] = audio
    stack.chat.speech = Transcriber(
        "http://127.0.0.1:27384", stack.http, model="whisper-small", language="fa"
    )
    heard = await stack.bot("bale", owner.chat, voice=(file_id, 8))
    assert stack.speech.heard == 0
    assert "شیراز" in texts(heard)
    assert "برای" in texts(heard)
    assert button(heard, "voice:ok")
    stale = button(heard, "voice:fix")
    before = await stack.web("GET", "/v1/hires", who=owner.who, biz=owner.biz)
    assert before.json()["items"] == []
    correction = await stack.bot("bale", owner.chat, callback=stale)
    assert "again" in texts(correction)
    corrected = await stack.bot(
        "bale", owner.chat, text="یه باریستای باتجربه برای شیفت عصر می‌خوام، شیراز، خیابان زند"
    )
    hire_id, code = await approve_barista_ad(stack, owner, corrected)
    await complete_hire(stack, owner, hire_id, code, public_address="خیابان زند")
