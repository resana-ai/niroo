import io
import secrets

import pytest
from pypdf import PdfReader

from niroo_api.services import captcha
from niroo_common import tickets
from niroo_sourcing import documents

from .conftest import HOOK, Stack, button, texts
from .test_conversations import (
    create_business,
    owner_linked_from_web,
    owner_on_bale,
    phone,
    publish_by_voice,
    screen_on_telegram,
)

pytestmark = pytest.mark.system

RESUME = """<html lang="en"><body>
<h1>Nima Kazemi</h1><p>Barista at Golestan Cafe, 4 years of experience</p><p>Languages: English</p>
</body></html>"""


async def solve(stack: Stack) -> dict[str, str]:
    challenge = (await stack.http.get("http://api.test/v1/public/captcha")).json()["challenge"]
    return {"challenge": challenge, "nonce": captcha.solve(challenge)}


async def test_candidate_web_chat_with_live_poll(stack: Stack) -> None:
    owner = await owner_on_bale(stack)
    _, code = await publish_by_voice(stack, owner)
    applied = await stack.http.post(
        f"http://api.test/v1/public/apply/{code}",
        json={"name": "Parisa Noori", "phone": "09121112233", "captcha": await solve(stack)},
    )
    assert applied.status_code == 201, applied.text
    token = applied.json()["candidate_token"]
    ticket = (
        await stack.http.post(f"http://api.test/v1/public/candidates/{token}/chat-ticket")
    ).json()
    assert ticket["ws_url"].startswith("ws://niroo.test/chat")
    poll = {"Authorization": f"Ticket {ticket['ticket']}"}
    first = (await stack.http.get("http://chat.test/v1/chat/poll", headers=poll)).json()
    cursor = first["cursor"]
    started = await stack.http.post(
        f"http://api.test/v1/public/candidates/{token}/messages", json={"action": "start"}
    )
    assert started.status_code == 202, started.text
    greeting = started.json()["messages"]
    assert "AI assistant" in texts(greeting)
    asked = (
        await stack.http.post(
            f"http://api.test/v1/public/candidates/{token}/messages",
            json={"action": button(greeting, "consent:yes")},
        )
    ).json()["messages"]
    assert "(1 of" in texts(asked)
    faq = (
        await stack.http.post(
            f"http://api.test/v1/public/candidates/{token}/messages",
            json={"text": "What are the working hours?"},
        )
    ).json()["messages"]
    assert "16:00–22:00" in texts(faq)
    live = (
        await stack.http.get(
            "http://chat.test/v1/chat/poll", headers=poll, params={"after": cursor}
        )
    ).json()
    authors = [item["from"] for item in live["items"]]
    assert "user" in authors
    assert "niroo" in authors
    forged = tickets.issue(
        "wrong-secret", conversation="cand:x", party="candidate", business_id=owner.biz, subject="x"
    )
    denied = await stack.http.get(
        "http://chat.test/v1/chat/poll", headers={"Authorization": f"Ticket {forged}"}
    )
    assert denied.status_code == 401


async def test_handoff_and_candidate_question_reach_the_owner_bot(stack: Stack) -> None:
    owner = await owner_on_bale(stack)
    owner_chat = owner.chat
    _, code = await publish_by_voice(stack, owner)
    tg = f"tg-h-{secrets.token_hex(3)}"
    greeting = await stack.bot("telegram", tg, text=f"/start j_{code}")
    await stack.bot("telegram", tg, callback=button(greeting, "consent:yes"))
    await stack.bot("telegram", tg, text="Kaveh Rahimi")
    asked = await stack.bot("telegram", tg, text="Is there parking?")
    assert "ask the employer" in texts(asked)
    prompt = await stack.bot("bale", owner_chat, callback=button(stack.sent_to(owner_chat), "cq:"))
    assert "Write your answer" in texts(prompt)
    await stack.bot("bale", owner_chat, text="Yes, there's parking behind the cafe")
    assert [m for m in stack.sent_to(tg) if "behind the cafe" in m["text"]]
    handed = await stack.bot("telegram", tg, text="human")
    assert "straight to the employer" in texts(handed)
    await stack.bot("bale", owner_chat, callback=button(stack.sent_to(owner_chat), "ho:"))
    await stack.bot("bale", owner_chat, text="Hi Kaveh, I'll call you tomorrow")
    relayed = [m for m in stack.sent_to(tg) if "call you tomorrow" in m["text"]]
    assert relayed
    assert "Mr Rezaei" in relayed[-1]["text"]
    persian = await stack.bot("telegram", tg, text="انسان")
    assert "straight to the employer" in texts(persian)


async def test_stale_approval_card_has_no_second_effect(stack: Stack) -> None:
    owner = await owner_linked_from_web(stack)
    await publish_by_voice(stack, owner)
    approve = button(stack.sent_to(owner.chat), "apr:")
    again = await stack.bot("bale", owner.chat, callback=approve)
    assert "Approved" in texts(again)
    rejected = await stack.bot("bale", owner.chat, callback=approve.replace(":approve", ":reject"))
    assert "out of date" in texts(rejected)


async def test_own_channel_publishing_poster_and_closing(stack: Stack) -> None:
    who = await stack.login_by_phone(phone(), "Ms Sadri")
    biz = await create_business(stack, who, "Sangak Bakery")
    stack.bots.channel("sangak_shiraz", -1_005_001)
    stack.bots.channel("no_rights", -1_005_002, admin=False)
    bots = await stack.web("GET", "/v1/channels/bots", who=who, biz=biz)
    assert bots.status_code == 200
    assert set(bots.json()) == {"bale", "telegram"}
    refused = await stack.web(
        "POST", "/v1/channels", who=who, biz=biz, json={"platform": "bale", "handle": "@no_rights"}
    )
    assert refused.status_code == 422
    assert refused.json()["code"] == "NIROO_CHANNEL_BOT_NOT_ADMIN"
    connected = await stack.web(
        "POST",
        "/v1/channels",
        who=who,
        biz=biz,
        json={"platform": "bale", "handle": "@sangak_shiraz"},
    )
    assert connected.status_code == 201, connected.text
    assert connected.json()["title"] == "sangak_shiraz channel"
    intake = await stack.web(
        "POST",
        "/v1/hires",
        who=who,
        biz=biz,
        json={"text": "I need a sales associate for mornings"},
    )
    hire_id = intake.json()["hire_id"]
    body = intake.json()
    answers = {
        "hours": "Saturday to Thursday, 7 am to 1 pm",
        "salary": "12 to 14 million toman with insurance",
        "experience": "No experience needed",
        "area": "Eram Street",
        "start": "From next week",
    }
    for _ in range(6):
        if body.get("next_question") is None:
            break
        body = (
            await stack.web(
                "POST",
                f"/v1/hires/{hire_id}/intake",
                who=who,
                biz=biz,
                json={"answer": answers.get(body["next_question"]["id"], "Yes")},
            )
        ).json()
    card = (await stack.web("GET", "/v1/approvals", who=who, biz=biz)).json()[0]
    assert "own_bale" in card["payload"]["channels"]
    decided = await stack.web(
        "POST",
        f"/v1/approvals/{card['id']}/decision",
        who=who,
        biz=biz,
        json={"decision": "approve"},
    )
    assert decided.status_code == 200, decided.text
    posts = stack.bots.sent_to("-1005001")
    assert len(posts) == 1
    assert "/j/" in posts[0]["reply_markup"]["inline_keyboard"][0][0]["url"]
    pubs = (await stack.web("GET", f"/v1/hires/{hire_id}/publications", who=who, biz=biz)).json()
    own = next(p for p in pubs if p["channel"] == "own_bale")
    assert own["status"] == "published"
    assert own["url"] == "https://ble.ir/sangak_shiraz/1"
    poster = await stack.web("GET", f"/v1/hires/{hire_id}/poster", who=who, biz=biz)
    assert poster.status_code == 200, poster.text
    text = " ".join(PdfReader(io.BytesIO(poster.content)).pages[0].extract_text().split())
    assert "Sales associate" in text
    assert "Sangak Bakery" in text
    assert "12–14M toman" in text
    cancelled = await stack.web("POST", f"/v1/hires/{hire_id}/cancel", who=who, biz=biz)
    assert cancelled.status_code == 200, cancelled.text
    assert stack.bots.methods("deleteMessage") == [{"chat_id": "-1005001", "message_id": 1}]
    pubs = (await stack.web("GET", f"/v1/hires/{hire_id}/publications", who=who, biz=biz)).json()
    assert next(p for p in pubs if p["channel"] == "own_bale")["status"] == "removed"


async def test_cv_upload_is_read_stored_per_tenant_and_linked(stack: Stack) -> None:
    owner = await owner_on_bale(stack)
    biz = owner.biz
    _, code = await publish_by_voice(stack, owner)
    applied = await stack.http.post(
        f"http://api.test/v1/public/apply/{code}",
        json={"name": "Nima Kazemi", "captcha": await solve(stack)},
    )
    token = applied.json()["candidate_token"]
    candidate_id = applied.json()["conversation"].split(":", 1)[1]
    resume = await documents.render_pdf(RESUME)
    uploaded = await stack.http.post(
        f"http://api.test/v1/public/candidates/{token}/uploads",
        files={"file": ("cv.pdf", resume, "application/pdf")},
    )
    assert uploaded.status_code == 201, uploaded.text
    detail = (
        await stack.web("GET", f"/v1/candidates/{candidate_id}", who=owner.who, biz=biz)
    ).json()
    key = detail["cv"]["file_id"]
    assert key.startswith(f"{biz}--{candidate_id}--")
    assert detail["cv"]["parsed"]["last_role"] == "Barista"
    assert detail["cv"]["parsed"]["years_experience"] == 4
    link = await stack.web(
        "GET", f"/v1/candidates/{candidate_id}/files/{key}", who=owner.who, biz=biz
    )
    assert link.status_code == 200, link.text
    assert link.json()["url"].startswith("memory://")
    fake = await stack.http.post(
        f"http://api.test/v1/public/candidates/{token}/uploads",
        files={"file": ("cv.pdf", b"MZ not a pdf", "application/pdf")},
    )
    assert fake.status_code in {422, 503}


async def test_candidate_sends_a_cv_on_telegram(stack: Stack) -> None:
    owner = await owner_on_bale(stack)
    _, code = await publish_by_voice(stack, owner)
    tg = f"tg-cv-{secrets.token_hex(3)}"
    greeting = await stack.bot("telegram", tg, text=f"/start j_{code}")
    await stack.bot("telegram", tg, callback=button(greeting, "consent:yes"))
    await stack.bot("telegram", tg, text="Nima Kazemi")
    stack.bots.files["cv-doc"] = await documents.render_pdf(RESUME)
    filed = await stack.bot("telegram", tg, document=("cv-doc", "nima.pdf", "application/pdf"))
    assert "Got your CV" in texts(filed)
    listing = (await stack.web("GET", "/v1/hires", who=owner.who, biz=owner.biz)).json()["items"][0]
    candidates = (
        await stack.web(
            "GET", f"/v1/hires/{listing['id']}/candidates", who=owner.who, biz=owner.biz
        )
    ).json()["items"]
    detail = (
        await stack.web(
            "GET", f"/v1/candidates/{candidates[0]['id']}", who=owner.who, biz=owner.biz
        )
    ).json()
    assert detail["cv"]["parsed"]["years_experience"] == 4


async def test_paying_for_plus_through_zarinpal(stack: Stack) -> None:
    who = await stack.login_by_phone(phone(), "Mr Karimi")
    biz = await create_business(stack, who, "Karimi Cafe")
    checkout = await stack.web(
        "POST", "/v1/billing/checkout", who=who, biz=biz, json={"product": "plus"}
    )
    assert checkout.status_code == 201, checkout.text
    authority = checkout.json()["checkout_url"].rsplit("/", 1)[1]
    back = await stack.http.get(
        "http://api.test/v1/public/payments/zarinpal",
        params={"payment": checkout.json()["session_id"], "Authority": authority, "Status": "OK"},
    )
    assert back.status_code == 303
    assert "paid=1" in back.headers["location"]
    plan = (await stack.web("GET", "/v1/billing/plan", who=who, biz=biz)).json()
    assert plan["plan"] == "plus"
    assert plan["concurrent_limit"] >= 3


async def test_bot_edge_cases(stack: Stack) -> None:
    stranger = await stack.bot("telegram", "tg-unknown", text="hello")
    assert "sign in on the web" in texts(stranger)
    wrong = await stack.http.post(
        "http://chat.test/webhooks/bale/not-the-secret", json={"update_id": 1}
    )
    assert wrong.status_code == 404
    assert (
        await stack.http.post(f"http://chat.test/webhooks/bale/{HOOK}", json={"update_id": 2})
    ).status_code == 200
    owner = await owner_on_bale(stack)
    long_voice = await stack.bot("bale", owner.chat, voice=("v-long", 400))
    assert "3 minutes" in texts(long_voice)
    stack.bots.files["v-down"] = b"OggS-unknown-audio"
    asr_down = await stack.bot("bale", owner.chat, voice=("v-down", 5))
    assert "please type" in texts(asr_down)
    status = await stack.bot("bale", owner.chat, text="/help")
    assert "/new" in texts(status)


async def test_candidate_finishes_screening_by_voice_and_text(stack: Stack) -> None:
    owner = await owner_on_bale(stack)
    _, code = await publish_by_voice(stack, owner)
    final = await screen_on_telegram(
        stack, code, f"tg-v-{secrets.token_hex(3)}", "Elham Saeedi", strong=True
    )
    assert final == [] or "Your answers have reached" in texts(final)
    listing = (await stack.web("GET", "/v1/hires", who=owner.who, biz=owner.biz)).json()
    assert listing["items"][0]["counts"]["completed"] == 1
