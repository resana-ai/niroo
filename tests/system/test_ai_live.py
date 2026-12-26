import re
import secrets

import pytest

from niroo_testkit import free_model, openrouter_key

from .conftest import Stack, button, texts
from .test_conversations import owner_on_bale, publish_by_voice

pytestmark = [
    pytest.mark.system,
    pytest.mark.llm,
    pytest.mark.skipif(openrouter_key() is None, reason="OPENROUTER_API_KEY is not set"),
]


async def test_free_models_understand_owners_and_candidates_in_the_bots(stack: Stack) -> None:
    owner = await owner_on_bale(stack)
    _, code = await publish_by_voice(stack, owner)
    model = free_model()
    stack.agent.ai = model
    stack.api.ai = model

    status = await stack.bot(
        "bale", owner.chat, text="Hey, how is our barista hiring going so far?"
    )
    assert "Barista" in texts(status)
    assert "didn't quite get that" not in texts(status)

    pause = await stack.bot("bale", owner.chat, text="let's put this project on hold for a bit")
    assert "Pause this hire?" in texts(pause)
    assert button(pause, "say:")

    tg = f"tg-ai-{secrets.token_hex(3)}"
    greeting = await stack.bot("telegram", tg, text=f"/start j_{code}")
    await stack.bot("telegram", tg, callback=button(greeting, "consent:yes"))
    first = await stack.bot("telegram", tg, text="Sahar Yazdani")
    assert "(1 of" in texts(first)

    answered = await stack.bot(
        "telegram", tg, text="دو سالی میشه که تو یه کافی‌شاپ پشت دستگاه قهوه وایمیستم"
    )
    assert "(2 of" in texts(answered)

    asked = await stack.bot(
        "telegram", tg, text="Sorry, which part of Shiraz is the workplace in exactly?"
    )
    reply = texts(asked)
    assert "Zand" in reply or "ask the employer" in reply
    assert not re.search(r"[\u0600-\u06ff]", reply)
