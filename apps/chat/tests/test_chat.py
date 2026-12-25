import asyncio
import json

import httpx
import respx
from asgi_lifespan import LifespanManager
from fastapi.testclient import TestClient

from niroo_chat import bots, channels
from niroo_chat.main import build_runtime, create_app
from niroo_chat.models import DeliveryIn
from niroo_chat.runtime import Runtime
from niroo_chat.store import Conversation
from niroo_chat.streams import MemoryStreams
from niroo_common import signing, tickets
from niroo_common.kv import MemoryKV, as_text
from niroo_testkit import IDENTITY, KEYS, CoreMock, bot_update, service_headers

from .conftest import AGENT, API, HOOK, SECRET, SPEECH, TICKETS, World, send, settings


async def test_memory_streams_fan_out_and_history() -> None:
    streams = MemoryStreams(maxlen=3)
    first = await streams.append("c", {"text": "1"})
    waiter = asyncio.create_task(streams.read("c", first, 2))
    await asyncio.sleep(0.01)
    await streams.append("c", {"text": "2"})
    got = await waiter
    assert [m["text"] for _, m in got] == ["2"]
    for n in range(3, 6):
        await streams.append("c", {"text": str(n)})
    assert [m["text"] for _, m in await streams.history("c", 10)] == ["3", "4", "5"]
    assert await streams.read("c", None, 0) == []


def test_bot_updates_become_conversation_updates() -> None:
    text = bots.to_update("telegram", bot_update(1, 42, text="hello", language="en"))
    assert text is not None
    assert (text.chat_ref, text.user_ref, text.text, text.language) == ("42", "42", "hello", "en")
    persian = bots.to_update("telegram", bot_update(8, 42, text="سلام", language="fa"))
    assert persian is not None
    assert (persian.text, persian.language) == ("سلام", "fa")
    pressed = bots.to_update("bale", bot_update(2, 42, callback="apr:pa_1:approve"))
    assert pressed is not None
    assert (pressed.callback, pressed.callback_id) == ("apr:pa_1:approve", "cb2")
    voice = bots.to_update("telegram", bot_update(3, 42, voice=("v1", 12)))
    assert voice is not None
    assert voice.voice is not None
    assert voice.voice.duration == 12
    cv = bots.to_update("telegram", bot_update(4, 42, document=("d1", "cv.pdf", "application/pdf")))
    assert cv is not None
    assert cv.document is not None
    assert cv.document.name == "cv.pdf"
    shared = bots.to_update("bale", bot_update(5, 42, contact=("989121234567", 42)))
    assert shared is not None
    assert shared.contact is not None
    assert shared.contact.user_ref == "42"
    group = bot_update(6, -100, text="hi")
    group["message"]["chat"]["type"] = "supergroup"
    assert bots.to_update("telegram", group) is None
    assert bots.to_update("telegram", {"update_id": 7, "channel_post": {}}) is None


async def test_webhook_needs_the_secret(client: httpx.AsyncClient, world: World) -> None:
    world.stranger()
    update = bot_update(1, 9, text="hi")
    assert (await client.post("/webhooks/telegram/wrong", json=update)).status_code == 404
    assert (await client.post(f"/webhooks/viber/{HOOK}", json=update)).status_code == 404
    forged = await client.post(
        f"/webhooks/telegram/{HOOK}",
        json=update,
        headers={"X-Telegram-Bot-Api-Secret-Token": "nope"},
    )
    assert forged.status_code == 401
    assert forged.headers["content-type"].startswith("application/problem+json")
    unsigned = await client.post(f"/webhooks/telegram/{HOOK}", json=update)
    assert unsigned.status_code == 401
    signed = await client.post(
        f"/webhooks/telegram/{HOOK}",
        json=bot_update(2, 9, text="hi"),
        headers={"X-Telegram-Bot-Api-Secret-Token": HOOK},
    )
    assert signed.status_code == 200


async def test_owner_text_goes_to_the_agent_once(client: httpx.AsyncClient, world: World) -> None:
    world.owner()
    agent = world.router.post(f"{AGENT}/turns").mock(
        return_value=httpx.Response(
            200,
            json={
                "messages": [{"text": "Hi!", "buttons": [[{"text": "Status", "data": "menu"}]]}],
                "context": {"hire_id": "h1"},
            },
        )
    )
    update = bot_update(101, 77, text="status")
    assert (await send(client, "bale", update)).status_code == 200
    assert (await send(client, "bale", update)).status_code == 200
    assert agent.call_count == 1
    turn = json.loads(agent.calls[0].request.content)
    assert turn["party"] == "owner"
    assert turn["business_id"] == "biz_1"
    assert turn["conversation"] == "own:biz_1:usr_1"
    sent = world.bots.sent_to(77)
    assert [m["text"] for m in sent] == ["Hi!"]
    assert sent[0]["reply_markup"] == {
        "inline_keyboard": [[{"text": "Status", "callback_data": "menu"}]]
    }
    await send(client, "bale", bot_update(102, 77, text="وضعیت"))
    persian = json.loads(agent.calls[1].request.content)
    assert persian["context"] == {"hire_id": "h1"}
    assert persian["text"] == "وضعیت"


async def test_rate_limit_drops_floods(client: httpx.AsyncClient, world: World) -> None:
    world.owner()
    agent = world.router.post(f"{AGENT}/turns").mock(
        return_value=httpx.Response(200, json={"messages": [], "context": {}})
    )
    for n in range(8):
        await send(client, "bale", bot_update(200 + n, 88, text="x"))
    assert agent.call_count == 5
    assert sum("wait a moment" in m["text"] for m in world.bots.sent_to(88)) == 1


async def test_owner_approval_button_carries_the_human_identity(
    client: httpx.AsyncClient, world: World
) -> None:
    world.owner()
    decision = world.router.post(f"{API}/approvals/pa_1/decision").mock(
        return_value=httpx.Response(
            200, json={"id": "pa_1", "status": "executed", "executed": True}
        )
    )
    await send(client, "bale", bot_update(301, 55, callback="apr:pa_1:approve"))
    request = decision.calls[0].request
    assert request.headers["X-Niroo-Acting-User"] == "usr_1"
    assert request.headers["X-Niroo-Business"] == "biz_1"
    assert world.bots.sent_to(55)[-1]["text"] == "✅ Approved and done."
    assert world.bots.methods("answerCallbackQuery") == [{"callback_query_id": "cb301"}]
    world.router.post(f"{API}/approvals/pa_2/decision").mock(
        return_value=httpx.Response(
            409,
            json={"code": "NIROO_INVALID_STATE_TRANSITION", "status": 409},
            headers={"content-type": "application/problem+json"},
        )
    )
    await send(client, "bale", bot_update(302, 55, callback="apr:pa_2:approve"))
    assert "out of date" in world.bots.sent_to(55)[-1]["text"]


async def test_shortlist_choices_and_slot_picks_are_confirmed(
    client: httpx.AsyncClient, runtime: Runtime, world: World
) -> None:
    world.owner()
    world.router.post(f"{API}/shortlist-items/item_1/choice").mock(
        return_value=httpx.Response(200, json={"id": "item_1", "choice": "interview"})
    )
    await send(client, "bale", bot_update(311, 81, callback="sl:item_1:interview"))
    chosen = world.bots.sent_to(81)[-1]["text"]
    assert chosen.startswith("Saved: invite to interview.")
    assert "free hours" in chosen
    await runtime.store.save(
        Conversation(
            conversation="cand:c8",
            party="candidate",
            channel="telegram",
            business_id="biz_1",
            chat_ref="82",
            candidate_id="c8",
        )
    )
    picked = world.router.post(f"{API}/interviews/iv_1/candidate/pick").mock(
        return_value=httpx.Response(200, json={"starts_at": "2026-10-18T12:30:00+00:00"})
    )
    await send(client, "telegram", bot_update(312, 82, callback="pick:iv_1:0"))
    assert picked.calls[0].request.url.params["slot"] == "0"
    booked = world.bots.sent_to(82)[-1]
    assert booked["text"] == (
        "Your interview is booked for Sunday, 18 October at 16:00. "
        "I'll remind you the day before and an hour before."
    )
    assert [b["text"] for b in booked["reply_markup"]["inline_keyboard"][0]] == [
        "I'll be there",
        "Reschedule",
    ]


async def test_candidates_answer_the_fairness_survey_anonymously(
    client: httpx.AsyncClient, runtime: Runtime, world: World
) -> None:
    await runtime.store.save(
        Conversation(
            conversation="cand:c9",
            party="candidate",
            channel="bale",
            business_id="biz_1",
            chat_ref="91",
            candidate_id="c9",
        )
    )
    recorded = world.router.post(f"{API}/candidates/c9/survey").mock(
        return_value=httpx.Response(201, json={"recorded": True})
    )
    await send(client, "bale", bot_update(313, 91, callback="fair:hire_1:4"))
    assert json.loads(recorded.calls[0].request.content) == {"score": 4}
    assert world.bots.sent_to(91)[-1]["text"].startswith("Thank you. Your answer is anonymous")


async def test_candidates_answer_the_talent_pool_offer(
    client: httpx.AsyncClient, runtime: Runtime, world: World
) -> None:
    await runtime.store.save(
        Conversation(
            conversation="cand:c10",
            party="candidate",
            channel="telegram",
            business_id="biz_1",
            chat_ref="92",
            candidate_id="c10",
        )
    )
    answered = world.router.post(f"{API}/candidates/c10/pool").mock(
        side_effect=[
            httpx.Response(
                200,
                json={
                    "member": True,
                    "business_name": "Café Naranj",
                    "expires_at": "2027-10-21T08:00:00+00:00",
                },
            ),
            httpx.Response(
                200, json={"member": False, "business_name": "Café Naranj", "expires_at": None}
            ),
        ]
    )
    await send(client, "telegram", bot_update(314, 92, callback="pool:yes"))
    assert json.loads(answered.calls[0].request.content) == {"join": True}
    assert world.bots.sent_to(92)[-1]["text"].startswith(
        "Done. Café Naranj may contact you about a future opening for up to 12 months."
    )
    await send(client, "telegram", bot_update(315, 92, callback="pool:no"))
    assert json.loads(answered.calls[1].request.content) == {"join": False}
    assert world.bots.sent_to(92)[-1]["text"] == "No problem. You won't hear about future openings."


async def test_a_hired_person_decides_whether_to_share_details(
    client: httpx.AsyncClient, runtime: Runtime, world: World
) -> None:
    await runtime.store.save(
        Conversation(
            conversation="cand:c11",
            party="candidate",
            channel="telegram",
            business_id="biz_1",
            chat_ref="93",
            candidate_id="c11",
        )
    )
    shared = world.router.post(f"{API}/candidates/c11/onboarding").mock(
        side_effect=[httpx.Response(200, json={"status": "shared"}), httpx.Response(503, json={})]
    )
    for seq, old in [(318, "onboard:yes:c10"), (319, "onboard:yes")]:
        await send(client, "telegram", bot_update(seq, 93, callback=old))
        assert not shared.called
        assert "out of date" in world.bots.sent_to(93)[-1]["text"]
    await send(client, "telegram", bot_update(320, 93, callback="onboard:no:c11"))
    assert not shared.called
    assert world.bots.sent_to(93)[-1]["text"] == "No problem. Nothing was shared."
    await send(client, "telegram", bot_update(321, 93, callback="onboard:yes:c11"))
    assert shared.call_count == 1
    assert world.bots.sent_to(93)[-1]["text"].startswith("Done.")


async def test_strangers_get_a_welcome(client: httpx.AsyncClient, world: World) -> None:
    world.stranger()
    await send(client, "telegram", bot_update(401, 11, text="hello"))
    welcome = world.bots.sent_to(11)[0]
    assert welcome["text"].startswith("Hi! I'm Niroo")
    assert welcome["reply_markup"]["inline_keyboard"][0][0]["text"] == "Business owner sign-in"
    assert welcome["reply_markup"]["inline_keyboard"][0][0]["url"] == "http://niroo.test/start"


async def test_voice_notes_are_transcribed_by_the_speech_service(
    client: httpx.AsyncClient, world: World
) -> None:
    world.owner()
    world.bots.files["voice-1"] = b"OggS" + b"\0" * 400
    agent = world.router.post(f"{AGENT}/turns").mock(
        return_value=httpx.Response(200, json={"messages": [{"text": "OK"}], "context": {}})
    )
    await send(client, "telegram", bot_update(501, 66, voice=("voice-1", 9)))
    turn = json.loads(agent.calls[0].request.content)
    assert turn["text"] == "I need a barista for the evenings"
    assert turn["from_voice"] is True
    assert world.heard == [{"size": world.heard[0]["size"], "language": False}]
    assert world.heard[0]["size"] > 404
    await send(client, "telegram", bot_update(502, 66, voice=("voice-2", 600)))
    assert "3 minutes" in world.bots.sent_to(66)[-1]["text"]


async def test_candidate_cv_is_downloaded_and_filed(
    client: httpx.AsyncClient, runtime: Runtime, world: World
) -> None:
    world.router.post(f"{API}/candidates/start").mock(
        return_value=httpx.Response(
            201,
            json={"conversation": "cand:c1", "candidate_id": "c1", "business_id": "biz_1"},
        )
    )
    world.router.post(f"{AGENT}/turns").mock(
        return_value=httpx.Response(200, json={"messages": [{"text": "Welcome"}], "context": {}})
    )
    filed = world.router.post(f"{API}/candidates/c1/files").mock(
        return_value=httpx.Response(201, json={"key": "biz_1--c1--f1.pdf"})
    )
    await send(client, "telegram", bot_update(601, 31, text="/start j_ABC123"))
    world.bots.files["cv-1"] = b"%PDF-1.7 resume"
    await send(
        client, "telegram", bot_update(602, 31, document=("cv-1", "cv.pdf", "application/pdf"))
    )
    assert filed.call_count == 1
    assert b"%PDF-1.7 resume" in filed.calls[0].request.content
    assert filed.calls[0].request.headers["X-Niroo-Business"] == "biz_1"
    assert world.bots.sent_to(31)[-1]["text"].startswith("Got your CV ✅")
    stored = await runtime.store.by_candidate("c1")
    assert stored is not None
    assert stored.chat_ref == "31"


async def test_messenger_login_shares_a_verified_contact(
    client: httpx.AsyncClient, world: World
) -> None:
    confirm = world.router.post(f"{IDENTITY}/internal/v1/messenger-logins/nonce123").mock(
        return_value=httpx.Response(200, json={"user_id": "usr_9", "name": "Sara", "locale": "en"})
    )
    linked = world.router.post(f"{API}/channel-links/direct").mock(
        return_value=httpx.Response(200, json={"user_id": "usr_9", "display_name": "Sara"})
    )
    await send(client, "telegram", bot_update(701, 44, text="/start login_nonce123"))
    asked = world.bots.methods("sendMessage")[-1]
    assert asked["reply_markup"]["keyboard"][0][0]["request_contact"] is True
    assert asked["reply_markup"]["keyboard"][0][0]["text"] == "📱 Share my number"
    assert asked["text"].startswith("To sign in")
    await send(
        client, "telegram", bot_update(702, 44, contact=("989121234567", 12345), language="en")
    )
    assert confirm.call_count == 0
    assert "own number" in world.bots.sent_to(44)[-1]["text"]
    await send(
        client,
        "telegram",
        bot_update(703, 44, contact=("989121234567", 44), language="en", name="Maryam"),
    )
    body = json.loads(confirm.calls[0].request.content)
    assert body == {
        "phone": "+989121234567",
        "platform": "telegram",
        "chat_ref": "44",
        "name": "Maryam",
    }
    assert json.loads(linked.calls[0].request.content)["user_id"] == "usr_9"
    done = world.bots.sent_to(44)[-1]
    assert done["reply_markup"] == {"remove_keyboard": True}
    assert done["text"].startswith("✅")


async def test_candidate_delivery_falls_back_to_sms(runtime: Runtime, world: World) -> None:
    world.bots.blocked.add("42")
    reserved = world.router.post(f"{API}/candidates/c1/usage").mock(
        return_value=httpx.Response(200, json={"status": "reserved", "id": "use_1"})
    )
    settled = world.router.post(f"{API}/usage/use_1/result").mock(
        side_effect=[
            httpx.Response(503),
            httpx.Response(200, json={"status": "used"}),
        ]
    )
    result = await channels.deliver(
        runtime,
        DeliveryIn(
            message_id="out_1",
            business_id="biz_1",
            recipient="candidate",
            kind="reminder",
            text="Your interview is tomorrow at 17:00",
            buttons=[[{"text": "My page", "url": "http://niroo.test/c/tok"}]],
            target={
                "channel": "telegram",
                "chat_ref": "telegram:42",
                "conversation": "cand:c1",
                "candidate_id": "c1",
                "phone": "+989121112233",
            },
        ),
    )
    assert result == {"status": "sent", "channel": "sms"}
    assert json.loads(reserved.calls.last.request.content) == {
        "meter": "sms",
        "reference": "out_1",
        "quantity": 1,
    }
    assert reserved.call_count == 1
    assert settled.call_count == 2
    assert len(world.outside.sms) == 1
    assert {c.request.headers["Idempotency-Key"] for c in settled.calls} == {"usage:use_1"}
    assert all(json.loads(c.request.content) == {"used": True} for c in settled.calls)
    sms = world.outside.sms[-1]
    assert sms["receptor"] == "09121112233"
    assert sms["message"].endswith("http://niroo.test/c/tok")
    history = await runtime.streams.history("cand:c1", 5)
    assert history[-1][1]["text"].startswith("Your interview")


async def test_owner_delivery_reaches_every_linked_chat(runtime: Runtime, world: World) -> None:
    result = await channels.deliver(
        runtime,
        DeliveryIn(
            message_id="out_2",
            business_id="biz_1",
            recipient="owner",
            kind="approval",
            text="Approval card",
            target={
                "recipients": [
                    {
                        "user_id": "usr_1",
                        "role": "owner",
                        "chats": [
                            {"platform": "bale", "chat_ref": "1"},
                            {"platform": "telegram", "chat_ref": "2"},
                        ],
                    },
                    {"user_id": "usr_2", "role": "delegate", "chats": []},
                ]
            },
        ),
    )
    assert result == {"status": "sent", "channel": "bale"}
    assert world.bots.sent_to("1")[0]["platform"] == "bale"
    assert world.bots.sent_to("2")[0]["platform"] == "telegram"
    assert (await runtime.streams.history("own:biz_1:usr_2", 1))[0][1]["text"] == "Approval card"


async def test_owner_links_open_as_a_telegram_mini_app_on_https(world: World) -> None:
    card = [
        [{"text": "Approve", "data": "apr:pa_1:approve"}],
        [{"text": "Edit on the web", "url": "https://niroo.app/approvals#pa_1"}],
        [{"text": "Help", "url": "https://help.example.com/approvals"}],
    ]
    target = {
        "recipients": [
            {
                "user_id": "usr_1",
                "role": "owner",
                "chats": [
                    {"platform": "telegram", "chat_ref": "31"},
                    {"platform": "bale", "chat_ref": "32"},
                ],
            }
        ]
    }
    async with httpx.AsyncClient() as http:
        secure = build_runtime(
            settings(web_url="https://niroo.app"), http=http, verifier=KEYS.verifier()
        )
        await channels.deliver(
            secure,
            DeliveryIn(
                message_id="out_mini",
                business_id="biz_1",
                recipient="owner",
                kind="approval",
                text="Approval card",
                buttons=card,
                target=target,
            ),
        )
        plain = build_runtime(settings(), http=http, verifier=KEYS.verifier())
        await channels.deliver(
            plain,
            DeliveryIn(
                message_id="out_plain",
                business_id="biz_1",
                recipient="owner",
                kind="approval",
                text="Approval card",
                buttons=[[{"text": "Edit on the web", "url": "http://niroo.test/approvals"}]],
                target={
                    "recipients": [
                        {"user_id": "usr_1", "chats": [target["recipients"][0]["chats"][0]]}
                    ]
                },
            ),
        )
    telegram = world.bots.sent_to("31")
    assert telegram[0]["reply_markup"]["inline_keyboard"] == [
        [{"text": "Approve", "callback_data": "apr:pa_1:approve"}],
        [
            {
                "text": "Edit on the web",
                "web_app": {"url": "https://niroo.app/mini?to=%2Fapprovals%23pa_1"},
            }
        ],
        [{"text": "Help", "url": "https://help.example.com/approvals"}],
    ]
    assert telegram[1]["reply_markup"]["inline_keyboard"] == [
        [{"text": "Edit on the web", "url": "http://niroo.test/approvals"}]
    ]
    bale = world.bots.sent_to("32")
    assert bale[0]["reply_markup"]["inline_keyboard"][1] == [
        {"text": "Edit on the web", "url": "https://niroo.app/approvals#pa_1"}
    ]
    history = await secure.streams.history("own:biz_1:usr_1", 1)
    assert history[0][1]["buttons"][1][0]["url"] == "https://niroo.app/approvals#pa_1"


async def test_deliveries_endpoint_is_idempotent(client: httpx.AsyncClient, world: World) -> None:
    body = {
        "message_id": "out_9",
        "business_id": "biz_1",
        "recipient": "candidate",
        "kind": "ack",
        "text": "Received",
        "target": {"channel": "bale", "chat_ref": "bale:5", "conversation": "cand:c5"},
    }
    for _ in range(2):
        response = await client.post(
            "/internal/v1/deliveries", json=body, headers=service_headers("niroo-agent")
        )
        assert response.json() == {"status": "sent", "channel": "bale"}
    assert len(world.bots.sent_to("5")) == 1
    forbidden = await client.post(
        "/internal/v1/deliveries", json=body, headers=service_headers("niroo-chat")
    )
    assert forbidden.status_code == 403


async def test_codes_go_by_sms_template(client: httpx.AsyncClient, world: World) -> None:
    response = await client.post(
        "/internal/v1/notify/code",
        json={"phone": "+989121112233", "code": "482913", "purpose": "niroo.dsr"},
        headers=service_headers("niroo-api"),
    )
    assert response.json() == {"sent_via": "sms"}
    sms = world.outside.sms[-1]
    assert sms["path"].endswith("/verify/lookup.json")
    assert (sms["receptor"], sms["token"], sms["template"]) == (
        "09121112233",
        "482913",
        "niroo-otp",
    )


async def test_codes_fall_back_to_the_candidate_messenger(world: World) -> None:
    async with httpx.AsyncClient() as http:
        rt = build_runtime(settings(kavenegar_api_key=None), http=http, verifier=KEYS.verifier())
        app = create_app(rt.settings, runtime=rt)
        async with (
            LifespanManager(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://chat.test"
            ) as client,
        ):
            await rt.store.save(
                Conversation(
                    conversation="cand:c3",
                    party="candidate",
                    channel="bale",
                    business_id="biz_1",
                    chat_ref="303",
                    candidate_id="c3",
                )
            )
            sent = await client.post(
                "/internal/v1/notify/code",
                json={
                    "phone": "+989121112233",
                    "code": "111222",
                    "purpose": "x",
                    "candidate_id": "c3",
                },
                headers=service_headers("niroo-api"),
            )
            assert sent.json() == {"sent_via": "bale"}
            code_text = world.bots.sent_to("303")[-1]["text"]
            assert code_text.startswith("Your Niroo verification code: 111222")
            nobody = await client.post(
                "/internal/v1/notify/code",
                json={"phone": "+989121112233", "code": "111222", "purpose": "x"},
                headers=service_headers("niroo-api"),
            )
            assert nobody.status_code == 503
            assert nobody.json()["code"] == "NIROO_OTP_UNDELIVERABLE"


async def test_own_channels_verify_post_and_delete(client: httpx.AsyncClient, world: World) -> None:
    world.bots.channel("naranj_jobs", -1001)
    world.bots.chats["@naranj_jobs"]["title"] = "Naranj Jobs"
    world.bots.channel("not_admin", -1002, admin=False)
    api = service_headers("niroo-api", "biz_1")
    verified = await client.post(
        "/internal/v1/channels/verify",
        json={"platform": "telegram", "handle": "@naranj_jobs"},
        headers=api,
    )
    assert verified.json() == {
        "bot_is_admin": True,
        "title": "Naranj Jobs",
        "connection_id": "-1001",
        "username": "naranj_jobs",
    }
    refused = await client.post(
        "/internal/v1/channels/verify",
        json={"platform": "telegram", "handle": "not_admin"},
        headers=api,
    )
    assert refused.json()["bot_is_admin"] is False
    missing = await client.post(
        "/internal/v1/channels/verify",
        json={"platform": "bale", "handle": "ghost_channel"},
        headers=api,
    )
    assert missing.status_code == 422
    sourcing = service_headers("niroo-sourcing", "biz_1")
    post = {
        "platform": "telegram",
        "connection_id": "-1001",
        "text": "Hiring: barista",
        "buttons": [[{"text": "Apply now", "url": "http://niroo.test/j/abc"}]],
        "idempotency_key": "pub_1",
    }
    first = await client.post("/internal/v1/channels/post", json=post, headers=sourcing)
    again = await client.post("/internal/v1/channels/post", json=post, headers=sourcing)
    assert first.json() == again.json()
    assert first.json()["url"] == "https://t.me/naranj_jobs/1"
    assert len(world.bots.sent_to("-1001")) == 1
    deleted = await client.post(
        "/internal/v1/channels/delete",
        json={"platform": "telegram", "connection_id": "-1001", "url": first.json()["url"]},
        headers=sourcing,
    )
    assert deleted.json() == {"deleted": True}
    assert world.bots.methods("deleteMessage") == [{"chat_id": "-1001", "message_id": 1}]
    by_reference = await client.post(
        "/internal/v1/channels/delete",
        json={"platform": "telegram", "connection_id": "-1001", "url": "-1001:7"},
        headers=sourcing,
    )
    assert by_reference.json() == {"deleted": True}
    for broken in ("https://t.me/naranj_jobs/abc", "0" * 290 + "x", "", "١٢"):
        refused = await client.post(
            "/internal/v1/channels/delete",
            json={"platform": "telegram", "connection_id": "-1001", "url": broken},
            headers=sourcing,
        )
        assert refused.status_code == 422, broken
    assert len(world.bots.methods("deleteMessage")) == 2


async def test_long_polling_reads_updates_once_and_keeps_the_offset(world: World) -> None:
    world.owner()
    agent = world.router.post(f"{AGENT}/turns").mock(
        return_value=httpx.Response(200, json={"messages": [{"text": "Hi"}], "context": {}})
    )
    world.bots.queued["telegram"] = [
        bot_update(900, 12, text="hello"),
        bot_update(901, 12, text="status"),
    ]
    async with httpx.AsyncClient() as http:
        rt = build_runtime(settings(), http=http, verifier=KEYS.verifier())
        kv = MemoryKV()
        stop = asyncio.Event()
        handled: list[str] = []

        async def handle(update: object) -> None:
            handled.append(update.update_id)
            if len(handled) == 2:
                stop.set()

        await asyncio.wait_for(
            bots.poll("telegram", rt.bots["telegram"], kv, handle, stop, timeout=0), 5
        )
        assert handled == ["900", "901"]
        assert as_text(await kv.get("chat:offset:telegram")) == "902"
        assert world.bots.methods("deleteWebhook")
    assert agent.call_count == 0


def test_resana_mode_still_accepts_core_comms() -> None:
    with respx.mock(assert_all_called=False) as router:
        core = CoreMock()
        core.install(router)
        router.get(f"{API}/channel-links").mock(
            return_value=httpx.Response(404, json={"code": "NIROO_NOT_FOUND"})
        )
        router.route(host="chat.test").pass_through()
        rt = build_runtime(
            settings(
                platform="resana",
                platform_api_url="http://core.test/platform/v1",
                oauth_endpoint="http://core.test/oauth/token",
            ),
            http=httpx.AsyncClient(),
            verifier=KEYS.verifier(),
        )
        app = create_app(rt.settings, runtime=rt)
        raw = json.dumps(
            {"update_id": "c1", "platform": "bale", "chat_ref": "19", "text": "hello"}
        ).encode()
        with TestClient(app) as http:
            bad = http.post(
                "/webhooks/comms", content=raw, headers={"X-Resana-Signature": "t=1,v1=x"}
            )
            assert bad.status_code == 401
            ok = http.post(
                "/webhooks/comms",
                content=raw,
                headers={
                    "X-Resana-Signature": signing.sign(raw, SECRET),
                    "content-type": "application/json",
                },
            )
            assert ok.status_code == 200
        assert "I'm Niroo" in core.sent_to("19")[0]["text"]


def test_websocket_requires_a_valid_ticket() -> None:
    runtime = build_runtime(settings(), http=httpx.AsyncClient(), verifier=KEYS.verifier())
    app = create_app(runtime.settings, runtime=runtime)
    ticket = tickets.issue(
        TICKETS, conversation="cand:c7", party="candidate", business_id="biz_1", subject="c7"
    )
    with TestClient(app) as http:
        asyncio.run(runtime.streams.append("cand:c7", {"from": "niroo", "text": "Hello"}))
        with http.websocket_connect("/v1/chat/ws") as ws:
            ws.send_json({"ticket": ticket})
            first = ws.receive_json()
            assert first["type"] == "history"
            assert first["items"][0]["text"] == "Hello"
        with http.websocket_connect("/v1/chat/ws") as ws:
            ws.send_json({"ticket": ticket + "x"})
            message = ws.receive()
            assert message["type"] == "websocket.close"
            assert message["code"] == 4401


async def test_candidate_limits_do_not_begin_an_expensive_attempt(
    runtime: Runtime, world: World
) -> None:
    from niroo_chat import inbound
    from niroo_chat.models import Update, Voice

    route = world.router.post(f"{API}/candidates/c1/usage").mock(
        return_value=httpx.Response(200, json={"status": "exhausted"})
    )
    item = DeliveryIn(
        message_id="out_2",
        business_id="biz_1",
        recipient="candidate",
        kind="sms_link",
        text="Check the message here.",
        target={"candidate_id": "c1", "channel": "sms", "phone": "+989121112233"},
    )
    assert (await channels.deliver(runtime, item))["status"] == "failed"
    assert not world.outside.sms
    assert route.call_count == 1
    await runtime.store.save(
        Conversation(
            conversation="cand:c1",
            party="candidate",
            channel="telegram",
            business_id="biz_1",
            candidate_id="c1",
            chat_ref="70",
        )
    )
    voice = Update(
        update_id="r1",
        platform="telegram",
        chat_ref="70",
        voice=Voice(file_id="sample", duration=48),
    )
    _, answer = await inbound.route(runtime, voice)
    assert "type" in answer[0]["text"]
    assert not world.heard
    assert json.loads(route.calls.last.request.content) == {
        "meter": "asr_seconds",
        "reference": "telegram:r1",
        "quantity": 48,
    }
    route.mock(return_value=httpx.Response(200, json={"status": "used"}))
    assert (await channels.deliver(runtime, item))["status"] == "sent"
    assert not world.outside.sms


async def test_candidate_voice_releases_on_failed_transcription(
    runtime: Runtime, world: World
) -> None:
    from niroo_chat import inbound
    from niroo_chat.models import Update, Voice

    world.router.post(f"{API}/candidates/c1/usage").mock(
        return_value=httpx.Response(200, json={"status": "reserved", "id": "use_2"})
    )
    settled = world.router.post(f"{API}/usage/use_2/result").mock(
        return_value=httpx.Response(200, json={"status": "released"})
    )
    world.bots.files["voice-sample"] = b"OggS" + bytes(400)
    world.router.post(f"{SPEECH}/v1/audio/transcriptions").mock(
        return_value=httpx.Response(200, json={"text": None})
    )
    await runtime.store.save(
        Conversation(
            conversation="cand:c1",
            party="candidate",
            channel="telegram",
            business_id="biz_1",
            candidate_id="c1",
            chat_ref="71",
        )
    )
    voice = Update(
        update_id="r2",
        platform="telegram",
        chat_ref="71",
        voice=Voice(file_id="voice-sample", duration=12),
    )
    _, answer = await inbound.route(runtime, voice)
    assert "type" in answer[0]["text"]
    assert json.loads(settled.calls.last.request.content) == {"used": False}


async def test_usage_refusal_is_not_retried(runtime: Runtime, world: World) -> None:
    from niroo_chat import allowance

    refused = world.router.post(f"{API}/usage/use_refused/result").mock(
        return_value=httpx.Response(409)
    )
    await allowance.finish(runtime, "biz_1", "use_refused", used=True)
    assert refused.call_count == 1
    assert not world.outside.sms
