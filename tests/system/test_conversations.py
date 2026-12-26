import re
import secrets
from dataclasses import dataclass
from typing import Any

import pytest

from .conftest import Session, Stack, button, buttons, texts

pytestmark = pytest.mark.system

PERSIAN = re.compile(r"[\u0600-\u06ff]")
STORY_VOICE = "I need an experienced barista for the evening shift in Shiraz, Zand Street"


@dataclass(frozen=True)
class Owner:
    biz: str
    who: Session
    chat: str


def phone() -> str:
    return f"+98912{secrets.randbelow(10_000_000):07d}"


async def create_business(stack: Stack, who: Session, name: str = "Narenj Cafe") -> str:
    created = await stack.web(
        "POST",
        "/v1/business",
        who=who,
        json={"name": name, "city": "Shiraz", "industry": "cafe_restaurant", "area": "Zand Street"},
    )
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


async def owner_on_bale(stack: Stack) -> Owner:
    chat = f"bale-{secrets.token_hex(4)}"
    who = await stack.login_by_messenger("bale", chat, phone(), "Mr Rezaei")
    assert "You're signed in" in stack.sent_to(chat)[-1]["text"]
    biz = await create_business(stack, who)
    hello = await stack.bot("bale", chat, text="/help")
    assert "/new" in texts(hello)
    return Owner(biz, who, chat)


async def owner_linked_from_web(stack: Stack) -> Owner:
    who = await stack.login_by_phone(phone(), "Mr Rezaei")
    biz = await create_business(stack, who)
    link = await stack.web("POST", "/v1/me/link-tokens", who=who, biz=biz)
    assert link.status_code == 201, link.text
    token = link.json()["bale_url"].split("start=link_")[1]
    chat = f"bale-{secrets.token_hex(4)}"
    welcome = await stack.bot("bale", chat, text=f"/start link_{token}")
    assert "is connected" in texts(welcome)
    return Owner(biz, who, chat)


async def publish_by_voice(stack: Stack, owner: Owner) -> tuple[str, str]:
    owner_chat = owner.chat
    audio = b"OggS" + secrets.token_bytes(64)
    file_id = f"voice-{secrets.token_hex(3)}"
    stack.bots.files[file_id] = audio
    stack.speech.voices[audio] = STORY_VOICE
    readback = await stack.bot("bale", owner_chat, voice=(file_id, 9))
    assert STORY_VOICE in texts(readback)
    asked = await stack.bot("bale", owner_chat, callback=button(readback, "voice:ok"))
    result = await approve_barista_ad(stack, owner, asked)
    assert not PERSIAN.search(texts(stack.sent_to(owner_chat)))
    return result


async def approve_barista_ad(
    stack: Stack, owner: Owner, asked: list[dict[str, Any]]
) -> tuple[str, str]:
    owner_chat = owner.chat
    assert "Which days" in texts(asked)
    salary = await stack.bot("bale", owner_chat, text="Saturday to Wednesday, 4 to 10 pm")
    assert "pay" in texts(salary) or "ads" in texts(salary)
    if "don't have enough data" in texts(salary):
        experience = await stack.bot(
            "bale", owner_chat, text="15 to 18 million toman, with insurance"
        )
    else:
        experience = await stack.bot("bale", owner_chat, callback=button(salary, "say:"))
    done = await stack.bot("bale", owner_chat, text="at least 2 years")
    everything = experience + done
    approve = button(everything, "apr:")
    assert approve.endswith(":approve")
    published = await stack.bot("bale", owner_chat, callback=approve)
    assert "Approved" in texts(published)
    assert "/j/" in texts(published)
    hires = (await stack.web("GET", "/v1/hires", who=owner.who, biz=owner.biz)).json()["items"]
    hire_id = str(hires[0]["id"])
    code = next(
        line.split("/j/")[1].strip() for line in texts(published).splitlines() if "/j/" in line
    )
    return hire_id, code


async def screen_on_telegram(
    stack: Stack, code: str, chat: str, name: str, *, strong: bool
) -> list[dict[str, Any]]:
    greeting = await stack.bot("telegram", chat, text=f"/start j_{code}")
    assert "AI assistant" in texts(greeting)
    asked_name = await stack.bot("telegram", chat, callback=button(greeting, "consent:yes"))
    assert "full name" in texts(asked_name)
    current = await stack.bot("telegram", chat, text=name)
    for _ in range(8):
        last = current[-1] if current else {"text": ""}
        if "Your answers have reached" in texts(current) or not last.get("text"):
            break
        options = [b for b in buttons(last) if b.get("data", "").startswith("ans:")]
        if options:
            choice = options[0] if strong else options[-1]
            current = await stack.bot("telegram", chat, callback=choice["data"])
            continue
        text = last["text"]
        if "years" in text:
            answer = "3 years" if strong else "none"
        elif "pay" in text or "toman" in text:
            answer = "16 million toman" if strong else "40 million toman"
        else:
            answer = "Yes" if strong else "No"
        current = await stack.bot("telegram", chat, text=answer)
    return current


async def test_owner_hires_a_barista_entirely_in_bots(stack: Stack) -> None:
    owner = await owner_on_bale(stack)
    hire_id, code = await publish_by_voice(stack, owner)
    await complete_hire(stack, owner, hire_id, code)


async def complete_hire(
    stack: Stack, owner: Owner, hire_id: str, code: str, *, public_address: str = ""
) -> None:
    biz, owner_chat = owner.biz, owner.chat

    hire = (await stack.web("GET", f"/v1/hires/{hire_id}", who=owner.who, biz=biz)).json()
    assert hire["state"] == "collecting"
    assert hire["channel_origin"] == "bale"

    tg = secrets.token_hex(3)
    people = [
        (f"tg1-{tg}", "Sara Karimi", True),
        (f"tg2-{tg}", "Ali Mohammadi", True),
        (f"tg3-{tg}", "Mina Radan", True),
        (f"tg4-{tg}", "Reza Ahmadi", False),
    ]
    for chat, name, strong in people:
        await screen_on_telegram(stack, code, chat, name, strong=strong)
        acks = [m for m in stack.sent_to(chat) if "Your answers have reached" in m["text"]]
        assert acks, texts(stack.sent_to(chat))

    listing = (
        await stack.web("GET", f"/v1/hires/{hire_id}/candidates", who=owner.who, biz=biz)
    ).json()
    assert {c["status"] for c in listing["items"]} == {"screened"}
    assert all(c["band"] for c in listing["items"])

    card = await stack.bot("bale", owner_chat, text="Show me the shortlist")
    assert "Sara K." in texts(card)
    assert "Reza A." not in texts(card)
    choice = button(card, "sl:")
    chosen = await stack.bot("bale", owner_chat, callback=choice.rsplit(":", 1)[0] + ":interview")
    assert "Saved:" in texts(chosen)

    readback = await stack.bot(
        "bale", owner_chat, text="I'm free for interviews Saturday and Sunday 4 to 7 pm"
    )
    assert "Saturday 16:00–19:00" in texts(readback)
    saved = await stack.bot("bale", owner_chat, callback=button(readback, "hours:ok"))
    proposed = await stack.bot("bale", owner_chat, callback=button(saved, "propose:"))
    invite_card = button(proposed, "apr:")
    sent = await stack.bot("bale", owner_chat, callback=invite_card)
    assert "Approved" in texts(sent)

    top_chat = next(
        chat
        for chat, _, _ in people
        if any(button_or_none(m, "pick:") for m in stack.sent_to(chat))
    )
    pick = next(
        button_or_none(m, "pick:") for m in stack.sent_to(top_chat) if button_or_none(m, "pick:")
    )
    assert pick is not None
    booked = await stack.bot("telegram", top_chat, callback=pick)
    assert "booked" in texts(booked)
    owner_heard = [m for m in stack.sent_to(owner_chat) if "interview" in m["text"].lower()]
    assert owner_heard

    interview_id = pick.split(":")[1]
    attended = await stack.bot("bale", owner_chat, callback=f"attended:{interview_id}")
    assert "Saved" in texts(attended)

    top_name = next(name for chat, name, _ in people if chat == top_chat)
    hire_prompt = await stack.bot("bale", owner_chat, text=f"I hired {top_name.split()[0]}")
    decision = button(hire_prompt, "dec:")
    hired = await stack.bot("bale", owner_chat, callback=decision)
    assert "Saved" in texts(hired)
    preview = (
        await stack.web("GET", f"/v1/hires/{hire_id}/rejections/preview", who=owner.who, biz=biz)
    ).json()
    assert preview["count"] == 3
    confirmed = await stack.web(
        "POST",
        f"/v1/hires/{hire_id}/rejections/confirm",
        who=owner.who,
        biz=biz,
        json={"candidate_ids": [i["candidate_id"] for i in preview["items"]]},
    )
    assert confirmed.status_code == 200, confirmed.text
    final = (await stack.web("GET", f"/v1/hires/{hire_id}", who=owner.who, biz=biz)).json()
    assert final["state"] == "completed"
    rejected_chat = next(chat for chat, _, strong in people if not strong)
    assert any("“review”" in m["text"] for m in stack.sent_to(rejected_chat))
    for chat, _, _ in people:
        # Preserve the employer's actual street name verbatim on an invitation.
        copy = texts(stack.sent_to(chat))
        if public_address and chat == top_chat:
            assert public_address in copy
        assert not PERSIAN.search(copy.replace(public_address, "")), chat
    assert any(e.type == "niroo.hire.completed" for e in stack.dispatched)


def button_or_none(message: dict[str, Any], prefix: str) -> str | None:
    for b in buttons(message):
        if b.get("data", "").startswith(prefix):
            return b["data"]
    return None
