import io
import json
from typing import Any

import httpx
from pypdf import PdfReader

from niroo_common.events import CloudEvent
from niroo_domain.abuse import ANTI_FRAUD_LINE
from niroo_sourcing import cv, documents, posters, publishing
from niroo_sourcing.runtime import Runtime
from niroo_testkit import service_headers

from .conftest import API, CHAT, Channels

Pair = tuple[httpx.AsyncClient, Runtime]
CV_HTML = """<html lang="en"><body>
<h1>Sara Mohammadi</h1><p>Barista at Lamiz Coffee, 3 years of experience with espresso machines</p>
<p>Languages: English, Arabic</p></body></html>"""
FACTS = {
    "business_name": "Naranj Café",
    "role_title": "Barista",
    "days_hours": "Saturday to Wednesday, 16:00 to 22:00",
    "salary_text": "16M to 19M toman",
    "city": "Shiraz",
    "area": "Zand Street",
    "insurance": True,
}


def api_headers(biz: str = "biz_1") -> dict[str, str]:
    return {**service_headers("niroo-api"), "X-Niroo-Business": biz}


def test_poster_html_is_english_ltr_with_qr_and_three_facts() -> None:
    page = posters.poster_html(
        title="Barista wanted",
        business="Naranj Café",
        facts=FACTS,
        url="https://niroo.resana.ai/j/AB12",
        size="A5",
    )
    assert '<html lang="en" dir="ltr">' in page
    assert "size: A5" in page
    assert page.count("<li>") == 3
    assert "<svg" in page
    assert "Naranj Café is hiring" in page
    assert "Scan to apply in a few minutes" in page
    assert ANTI_FRAUD_LINE in page
    assert posters.key_facts(FACTS) == [
        "Saturday to Wednesday, 16:00 to 22:00",
        "16M to 19M toman",
        "Zand Street, Shiraz",
    ]
    assert posters.key_facts({**FACTS, "show_salary": False})[1:] == [
        "Zand Street, Shiraz",
        "Insurance included",
    ]
    assert "Not stated" not in posters.key_facts({**FACTS, "salary_text": "Not stated"})


def fonts_of(pdf: bytes) -> set[str]:
    found = set()
    for page in PdfReader(io.BytesIO(pdf)).pages:
        for font in page["/Resources"].get("/Font", {}).values():
            found.add(str(font.get_object().get("/BaseFont")).split("+")[-1])
    return found


async def test_poster_renders_in_a_latin_font_with_persian_names_as_fallback(
    memory: Pair,
) -> None:
    client, _ = memory
    response = await client.post(
        "/internal/v1/posters",
        json={
            "hire_id": "hire_1",
            "size": "a4",
            "title": "Barista wanted",
            "business": "کافه نارنج",
            "facts": FACTS,
            "url": "https://niroo.resana.ai/j/AB12",
        },
        headers=api_headers(),
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    assert fonts_of(response.content) == {"DejaVu-Sans", "DejaVu-Sans-Bold", "Vazirmatn"}
    text = " ".join(PdfReader(io.BytesIO(response.content)).pages[0].extract_text().split())
    assert "Barista wanted" in text
    assert "کافه نارنج" in text
    assert "is hiring" in text
    assert "Scan to apply in a few minutes" in text
    agent = await client.post(
        "/internal/v1/posters",
        json={"hire_id": "h", "title": "t", "business": "b", "url": "https://x.test/j/1"},
        headers=service_headers("niroo-agent"),
    )
    assert agent.status_code == 403


async def test_reports_render_and_never_fetch_outside_resources(memory: Pair) -> None:
    client, _ = memory
    html = (
        "<html lang='en'><body><h1>Hiring report</h1><p>Shortlisted: نیما کاظمی</p>"
        "<img src='http://169.254.169.254/latest/meta-data'><img src='file:///etc/passwd'>"
        "</body></html>"
    )
    response = await client.post(
        "/internal/v1/documents/render",
        json={"html": html, "file_name": "niroo-report.pdf"},
        headers=api_headers(),
    )
    assert response.status_code == 200
    text = PdfReader(io.BytesIO(response.content)).pages[0].extract_text()
    assert "Hiring report" in text
    assert "نیما کاظمی" in text
    assert fonts_of(response.content) == {"DejaVu-Sans", "DejaVu-Sans-Bold", "Vazirmatn"}
    bad_name = await client.post(
        "/internal/v1/documents/render",
        json={"html": html, "file_name": "../../x.sh"},
        headers=api_headers(),
    )
    assert bad_name.status_code == 422


async def test_files_round_trip_through_s3_with_tenant_keys(s3: Pair) -> None:
    client, _ = s3
    resume = await documents.render_pdf(CV_HTML)
    uploaded = await client.post(
        "/internal/v1/files",
        data={"candidate_id": "cand_1", "kind": "cv"},
        files={"file": ("cv.pdf", resume, "application/pdf")},
        headers=api_headers(),
    )
    assert uploaded.status_code == 201, uploaded.text
    body = uploaded.json()
    key = body["key"]
    assert key.startswith("biz_1--cand_1--")
    assert body["extraction"]["last_role"] == "Barista"
    assert body["extraction"]["years_experience"] == 3
    assert body["extraction"]["languages"] == ["Arabic", "English"]
    assert body["extraction"]["summary"] == "Barista experience"
    link = await client.get(f"/internal/v1/files/{key}/url", headers=api_headers())
    assert link.status_code == 200, link.text
    async with httpx.AsyncClient() as raw:
        fetched = await raw.get(link.json()["url"])
    assert fetched.content == resume
    other = await client.get(f"/internal/v1/files/{key}/url", headers=api_headers("biz_2"))
    assert other.status_code == 404
    deleted = await client.delete(f"/internal/v1/files/{key}", headers=api_headers())
    assert deleted.status_code == 204
    gone = await client.get(f"/internal/v1/files/{key}/url", headers=api_headers())
    assert gone.status_code == 404


async def test_uploads_are_checked_for_type_and_size(memory: Pair) -> None:
    client, rt = memory
    disguised = await client.post(
        "/internal/v1/files",
        data={"candidate_id": "cand_1"},
        files={"file": ("cv.pdf", b"MZ\x90\x00 not a pdf", "application/pdf")},
        headers=api_headers(),
    )
    assert disguised.status_code == 422
    rt.settings.max_file_bytes = 10
    large = await client.post(
        "/internal/v1/files",
        data={"candidate_id": "cand_1"},
        files={"file": ("cv.pdf", b"%PDF" + b"0" * 20, "application/pdf")},
        headers=api_headers(),
    )
    assert large.status_code == 413


def publication(**overrides: Any) -> dict[str, Any]:
    return {
        "id": "pub_1",
        "business_id": "biz_1",
        "hire_id": "hire_1",
        "channel": "own_bale",
        "mode": "own_channel",
        "status": "queued",
        "url": None,
        "tracking_code": "ABC123",
        "apply_url": "http://niroo.test/j/ABC123",
        "connection_id": "con_1",
        "handle": "cafe",
        "text": "Hiring: barista\nhttp://niroo.test/j/ABC123",
        **overrides,
    }


async def test_publish_posts_to_the_owned_channel_once(memory: Pair, world: Channels) -> None:
    _, rt = memory
    router = world.router
    router.get(f"{API}/publications/pub_1").mock(
        return_value=httpx.Response(200, json=publication())
    )
    patched = router.patch(f"{API}/publications/pub_1").mock(
        return_value=httpx.Response(200, json={"status": "published"})
    )
    event = CloudEvent(
        "niroo.job.published",
        "niroo-api",
        "hire_1",
        {
            "hire_id": "hire_1",
            "channels": [
                {"channel": "resana", "mode": "resana", "publication_id": "pub_0"},
                {"channel": "own_bale", "mode": "own_channel", "publication_id": "pub_1"},
            ],
        },
        tenant_id="biz_1",
    )
    await publishing.handler(rt)(event)
    post = world.posts[0]
    assert (post["platform"], post["connection_id"], post["business"]) == ("bale", "con_1", "biz_1")
    assert post["buttons"] == [[{"text": "Apply now", "url": "http://niroo.test/j/ABC123"}]]
    assert post["idempotency_key"] == "pub_1"
    patch = json.loads(patched.calls[0].request.content)
    assert patch == {"status": "published", "url": "https://ble.ir/cafe/1"}


async def test_publish_without_connection_is_reported(memory: Pair, world: Channels) -> None:
    _, rt = memory
    router = world.router
    router.get(f"{API}/publications/pub_1").mock(
        return_value=httpx.Response(200, json=publication(connection_id=None))
    )
    patched = router.patch(f"{API}/publications/pub_1").mock(
        return_value=httpx.Response(200, json={"status": "failed"})
    )
    await publishing.publish(
        rt, "biz_1", {"channels": [{"mode": "own_channel", "publication_id": "pub_1"}]}
    )
    assert json.loads(patched.calls[0].request.content) == {
        "status": "failed",
        "error": "The channel isn't connected; please reconnect it in Settings.",
    }
    assert not world.posts


async def test_hire_completed_removes_channel_posts(memory: Pair, world: Channels) -> None:
    _, rt = memory
    router = world.router
    router.get(f"{API}/hires/hire_1/publications").mock(
        return_value=httpx.Response(
            200,
            json=[
                publication(status="published", url="https://ble.ir/c/1"),
                publication(id="pub_2", channel="divar", mode="guided_manual", status="published"),
            ],
        )
    )
    patched = router.patch(f"{API}/publications/pub_1").mock(
        return_value=httpx.Response(200, json={"status": "removed"})
    )
    removed = await publishing.close(rt, "biz_1", "hire_1")
    assert removed == 1
    assert world.deletes == [
        {"platform": "bale", "connection_id": "con_1", "url": "https://ble.ir/c/1"}
    ]
    assert json.loads(patched.calls[0].request.content)["status"] == "removed"


def test_cv_rules_add_up_dated_jobs() -> None:
    text = (
        "Barista, Lamiz Coffee, Shiraz: 2021 to present\n"
        "Cashier, Ofogh Kourosh store: 2019 - 2021\n"
        "Born 1996"
    )
    found = cv.read_with_rules(text)
    assert found["last_role"] == "Barista"
    assert found["years_experience"] == cv.current_years()[0] - 2019
    assert found["summary"] == "Barista experience"
    assert found["languages"] == []
    assert cv.read_with_rules("5+ years of experience as a barista")["years_experience"] == 5
    assert cv.read_with_rules("Cashier with 2 yrs experience")["years_experience"] == 2
    assert cv.read_with_rules("No dates here")["years_experience"] is None


def test_cv_rules_still_read_persian_cvs_across_calendars() -> None:
    text = (
        "باریستا، کافه لمیز شیراز — ۱۴۰۰ تا ۱۴۰۳\n"
        "صندوق‌دار، فروشگاه افق کوروش — ۱۳۹۸ تا ۱۴۰۰\n"
        "Barista, Lamiz Coffee 2019 - 2021\n"
        "متولد ۱۳۷۵ · زبان انگلیسی"
    )
    found = cv.read_with_rules(text)
    assert found["last_role"] == "Barista"
    assert found["years_experience"] == 5
    assert found["languages"] == ["English"]
    assert cv.read_with_rules("۴ سال سابقه‌ی باریستا")["years_experience"] == 4
    assert cv.read_with_rules("بدون تاریخ")["years_experience"] is None


CORE = "http://core.test/platform/v1"
HUB_SEND = f"{CORE}/integrations/providers/telegram/actions/send_message"


async def test_on_the_stack_the_business_bot_posts_the_ad_and_marks_it_filled(
    world: Channels,
) -> None:
    from niroo_sourcing.storage import MemoryStorage

    from .conftest import make_client, settings

    router = world.router
    hub: list[dict[str, Any]] = []

    def send(request: httpx.Request) -> httpx.Response:
        hub.append(
            {
                "body": json.loads(request.content),
                "org": request.headers.get("x-resana-org"),
                "key": request.headers.get("idempotency-key"),
            }
        )
        return httpx.Response(200, json={"result": {"message_id": str(70 + len(hub))}})

    router.post(HUB_SEND).mock(side_effect=send)
    own = publication(channel="own_telegram", connection_id="hub:telegram", handle="naranj_jobs")
    router.get(f"{API}/publications/pub_1").mock(return_value=httpx.Response(200, json=own))
    patched = router.patch(f"{API}/publications/pub_1").mock(
        return_value=httpx.Response(200, json={"status": "published"})
    )
    stack = settings(platform="resana", platform_api_url=CORE, client_id="niroo-sourcing")
    async for _, rt in make_client(stack, MemoryStorage()):
        await publishing.publish(
            rt, "biz_1", {"channels": [{"mode": "own_channel", "publication_id": "pub_1"}]}
        )
        assert hub == [
            {
                "body": {
                    "arguments": {
                        "text": "Hiring: barista\nhttp://niroo.test/j/ABC123",
                        "chat_id": "@naranj_jobs",
                        "buttons": [{"text": "Apply now", "url": "http://niroo.test/j/ABC123"}],
                    }
                },
                "org": "biz_1",
                "key": "pub:pub_1:posted",
            }
        ]
        assert json.loads(patched.calls[0].request.content) == {
            "status": "published",
            "url": "https://t.me/naranj_jobs/71",
        }
        assert world.posts == []

        router.get(f"{API}/hires/hire_1/publications").mock(
            return_value=httpx.Response(
                200, json=[{**own, "status": "published", "url": "https://t.me/naranj_jobs/71"}]
            )
        )
        removed = await publishing.close(rt, "biz_1", "hire_1")
        assert removed == 1
        assert hub[-1]["body"]["arguments"] == {
            "text": publishing.FILLED,
            "chat_id": "@naranj_jobs",
            "reply_to": "71",
        }
        assert hub[-1]["key"] == "pub:pub_1:closed"
        assert json.loads(patched.calls[-1].request.content) == {"status": "removed"}
        assert world.deletes == []


async def test_on_the_stack_a_bot_that_is_gone_or_refuses_fails_only_its_own_post(
    world: Channels,
) -> None:
    from niroo_sourcing.storage import MemoryStorage

    from .conftest import make_client, settings

    router = world.router
    router.post(HUB_SEND).mock(
        side_effect=[
            httpx.Response(404, json={"code": "CORE_NO_CONNECTION"}),
            httpx.Response(422, json={"code": "CORE_PROVIDER_REJECTED"}),
        ]
    )
    own = publication(channel="own_telegram", connection_id="hub:telegram", handle=None)
    router.get(f"{API}/publications/pub_1").mock(return_value=httpx.Response(200, json=own))
    patched = router.patch(f"{API}/publications/pub_1").mock(
        return_value=httpx.Response(200, json={"status": "failed"})
    )
    stack = settings(platform="resana", platform_api_url=CORE, client_id="niroo-sourcing")
    async for _, rt in make_client(stack, MemoryStorage()):
        for _ in range(2):
            posted = await publishing.publish(
                rt, "biz_1", {"channels": [{"mode": "own_channel", "publication_id": "pub_1"}]}
            )
            assert posted == 0
        assert [json.loads(c.request.content) for c in patched.calls] == [
            {
                "status": "failed",
                "error": "The bot isn't connected in Resana's Integrations any more.",
            },
            {"status": "failed", "error": "The channel didn't accept the post (422)."},
        ]
        assert world.posts == []


class OlderConnector:
    """Core's channel connector from before the hub, as Core answers it: the company header
    is required, a post is named by the reference Core gave it, and only post and remove
    are actions."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.live: set[str] = set()

    def __call__(self, request: httpx.Request) -> httpx.Response:
        action = request.url.path.rsplit("/", 1)[-1]
        body = json.loads(request.content)
        self.calls.append(
            {
                "action": action,
                "body": body,
                "org": request.headers.get("x-resana-org"),
                "key": request.headers.get("idempotency-key"),
            }
        )
        if not request.headers.get("x-resana-org"):
            return httpx.Response(400, json={"code": "CORE_ORG_REQUIRED"})
        if action == "post":
            ref = f"post_{len(self.calls)}"
            self.live.add(ref)
            return httpx.Response(
                200,
                json={
                    "external_ref": ref,
                    "url": "https://t.me/naranj_jobs/12",
                    "status": "published",
                },
            )
        if action != "remove":
            return httpx.Response(404, json={"code": "CORE_NOT_FOUND"})
        if body.get("external_ref") not in self.live:
            return httpx.Response(404, json={"code": "CORE_NOT_FOUND"})
        self.live.discard(body["external_ref"])
        return httpx.Response(200, json={"status": "removed"})


async def test_on_the_stack_a_channel_from_before_the_hub_posts_and_comes_down_through_core(
    world: Channels,
) -> None:
    from niroo_sourcing.storage import MemoryStorage

    from .conftest import make_client, settings

    router = world.router
    core = OlderConnector()
    router.post(url__regex=rf"^{CORE}/connectors/telegram/\w+$").mock(side_effect=core)
    own = publication(channel="own_telegram", connection_id="conn_tg", handle="naranj_jobs")
    router.get(f"{API}/publications/pub_1").mock(return_value=httpx.Response(200, json=own))
    patched = router.patch(f"{API}/publications/pub_1").mock(
        return_value=httpx.Response(200, json={"status": "published"})
    )
    stack = settings(platform="resana", platform_api_url=CORE, client_id="niroo-sourcing")
    async for _, rt in make_client(stack, MemoryStorage()):
        posted = await publishing.publish(
            rt, "biz_1", {"channels": [{"mode": "own_channel", "publication_id": "pub_1"}]}
        )
        assert posted == 1
        assert core.calls == [
            {
                "action": "post",
                "body": {
                    "connection_id": "conn_tg",
                    "text": "Hiring: barista\nhttp://niroo.test/j/ABC123",
                    "url": "http://niroo.test/j/ABC123",
                    "button_label": "Apply now",
                },
                "org": "biz_1",
                "key": "pub:pub_1:posted",
            }
        ]
        assert json.loads(patched.calls[0].request.content) == {
            "status": "published",
            "url": "https://t.me/naranj_jobs/12",
            "external_ref": "post_1",
        }

        live = {**own, "status": "published", "url": "https://t.me/naranj_jobs/12"}
        router.get(f"{API}/hires/hire_1/publications").mock(
            side_effect=[
                httpx.Response(200, json=[{**live, "external_ref": "post_1"}]),
                httpx.Response(200, json=[{**live, "id": "pub_3", "external_ref": None}]),
            ]
        )
        assert await publishing.close(rt, "biz_1", "hire_1") == 1
        assert core.calls[-1] == {
            "action": "remove",
            "body": {"external_ref": "post_1"},
            "org": "biz_1",
            "key": "pub:pub_1:removed",
        }
        assert core.live == set()
        assert json.loads(patched.calls[-1].request.content) == {"status": "removed"}

        nameless = router.patch(f"{API}/publications/pub_3").mock(
            return_value=httpx.Response(200, json={"status": "removed"})
        )
        assert await publishing.close(rt, "biz_1", "hire_1") == 1
        assert len(core.calls) == 2
        assert json.loads(nameless.calls[0].request.content) == {"status": "removed"}
        assert world.posts == []
        assert world.deletes == []


def test_a_post_link_is_made_from_the_channel_and_the_message() -> None:
    telegram = publication(channel="own_telegram", handle="@cafe")
    assert publishing.post_url(telegram, "12") == "https://t.me/cafe/12"
    bale = publication(channel="own_bale", handle="cafe")
    assert publishing.post_url(bale, "5") == "https://ble.ir/cafe/5"
    assert publishing.post_url(publication(handle=None), "5") == "hub:bale:5"
    assert publishing.post_url(telegram, "") == "hub:telegram:"
    assert publishing._message_id("https://t.me/cafe/12") == "12"
    assert publishing._message_id("hub:bale:5") == "5"
    assert publishing._message_id(None) is None


async def test_on_the_stack_board_ads_go_to_the_paired_browser_as_soon_as_anything_changes(
    world: Channels,
) -> None:
    from niroo_sourcing.storage import MemoryStorage

    from .conftest import make_client, settings

    router = world.router
    runs = router.post(f"{API}/companion/run").mock(
        return_value=httpx.Response(200, json={"moved": 1})
    )
    router.get(f"{API}/hires/hire_1/publications").mock(return_value=httpx.Response(200, json=[]))
    router.get(f"{API}/publications/pub_9").mock(
        return_value=httpx.Response(
            200, json=publication(id="pub_9", channel="divar", mode="companion", status="removing")
        )
    )
    events = [
        CloudEvent(
            "niroo.job.published",
            "niroo-api",
            "hire_1",
            {"hire_id": "hire_1", "channels": [{"channel": "divar", "mode": "companion"}]},
            tenant_id="biz_1",
        ),
        CloudEvent(
            "niroo.hire.completed", "niroo-api", "hire_1", {"hire_id": "hire_1"}, tenant_id="biz_1"
        ),
        CloudEvent(
            "niroo.int.publication.removed",
            "niroo-api",
            "pub_9",
            {"publication_id": "pub_9", "hire_id": "hire_1", "channel": "divar"},
            tenant_id="biz_1",
        ),
    ]
    stack = settings(platform="resana", platform_api_url=CORE, client_id="niroo-sourcing")
    async for _, rt in make_client(stack, MemoryStorage()):
        for event in events:
            await publishing.handler(rt)(event)
        assert [c.request.headers["x-niroo-business"] for c in runs.calls] == ["biz_1"] * 3
    async for _, rt in make_client(settings(), MemoryStorage()):
        await publishing.handler(rt)(events[2])
        assert len(runs.calls) == 3


REMOVED = CloudEvent(
    "niroo.int.publication.removed",
    "niroo-api",
    "pub_1",
    {"publication_id": "pub_1", "hire_id": "hire_1", "channel": "own_telegram"},
    tenant_id="biz_1",
)


def _patches(route: Any) -> list[dict[str, Any]]:
    return [json.loads(call.request.content) for call in route.calls]


async def test_on_the_stack_a_channel_taken_off_a_hire_gets_a_closed_note_under_its_post(
    world: Channels,
) -> None:
    from niroo_sourcing.storage import MemoryStorage

    from .conftest import make_client, settings

    router = world.router
    hub: list[dict[str, Any]] = []

    def send(request: httpx.Request) -> httpx.Response:
        hub.append(
            {
                "body": json.loads(request.content),
                "key": request.headers.get("idempotency-key"),
            }
        )
        return httpx.Response(200, json={"result": {"message_id": "99"}})

    router.post(HUB_SEND).mock(side_effect=send)
    router.post(f"{API}/companion/run").mock(return_value=httpx.Response(200, json={"moved": 0}))
    own = publication(
        channel="own_telegram",
        connection_id="hub:telegram",
        handle="naranj_jobs",
        status="removing",
        url="https://t.me/naranj_jobs/71",
    )
    router.get(f"{API}/publications/pub_1").mock(return_value=httpx.Response(200, json=own))
    patched = router.patch(f"{API}/publications/pub_1").mock(
        return_value=httpx.Response(200, json={"status": "removed"})
    )
    stack = settings(platform="resana", platform_api_url=CORE, client_id="niroo-sourcing")
    async for _, rt in make_client(stack, MemoryStorage()):
        await publishing.handler(rt)(REMOVED)
        assert hub == [
            {
                "body": {
                    "arguments": {
                        "text": publishing.CLOSED_HERE,
                        "chat_id": "@naranj_jobs",
                        "reply_to": "71",
                    }
                },
                "key": "pub:pub_1:closed",
            }
        ]
        assert _patches(patched) == [{"status": "removed"}]

        router.post(HUB_SEND).mock(
            return_value=httpx.Response(422, json={"code": "CORE_PROVIDER_REJECTED"})
        )
        assert await publishing.withdraw(rt, "biz_1", "pub_1") == "removing"
        assert _patches(patched)[-1] == {
            "status": "removing",
            "error": "The channel didn't take the post down (422). Remove it again to retry.",
        }


async def test_without_the_stack_niroos_bot_deletes_the_post_of_a_channel_taken_off(
    memory: Pair, world: Channels
) -> None:
    _, rt = memory
    router = world.router
    own = publication(status="removing", url="https://ble.ir/cafe/12")
    router.get(f"{API}/publications/pub_1").mock(return_value=httpx.Response(200, json=own))
    patched = router.patch(f"{API}/publications/pub_1").mock(
        return_value=httpx.Response(200, json={"status": "removed"})
    )
    await publishing.handler(rt)(REMOVED)
    assert world.deletes == [
        {"platform": "bale", "connection_id": "con_1", "url": "https://ble.ir/cafe/12"}
    ]
    assert _patches(patched) == [{"status": "removed"}]


async def test_a_channel_post_with_nothing_to_name_it_by_is_removed_at_once(
    memory: Pair, world: Channels
) -> None:
    _, rt = memory
    router = world.router
    router.get(f"{API}/publications/pub_1").mock(
        return_value=httpx.Response(200, json=publication(status="removing", url=None))
    )
    patched = router.patch(f"{API}/publications/pub_1").mock(
        return_value=httpx.Response(200, json={"status": "removed"})
    )
    assert await publishing.withdraw(rt, "biz_1", "pub_1") == "removed"
    assert world.deletes == []
    assert _patches(patched) == [{"status": "removed"}]


async def test_a_refused_take_down_stays_visible_and_can_be_retried(
    memory: Pair, world: Channels
) -> None:
    _, rt = memory
    router = world.router
    router.post(f"{CHAT}/channels/delete").mock(
        return_value=httpx.Response(422, json={"code": "NIROO_VALIDATION_ERROR"})
    )
    own = publication(status="removing", url="https://ble.ir/cafe/12")
    router.get(f"{API}/publications/pub_1").mock(return_value=httpx.Response(200, json=own))
    patched = router.patch(f"{API}/publications/pub_1").mock(
        return_value=httpx.Response(200, json={"status": "removing"})
    )
    assert await publishing.withdraw(rt, "biz_1", "pub_1") == "removing"
    assert _patches(patched) == [
        {
            "status": "removing",
            "error": "The channel didn't take the post down (422). Remove it again to retry.",
        }
    ]
    router.get(f"{API}/publications/pub_1").mock(
        return_value=httpx.Response(
            200,
            json=publication(status="removing", url="https://ble.ir/cafe/12", connection_id=None),
        )
    )
    assert await publishing.withdraw(rt, "biz_1", "pub_1") == "removing"
    assert _patches(patched)[-1] == {
        "status": "removing",
        "error": "The channel isn't connected any more; reconnect it in Settings, then remove "
        "the ad again.",
    }
    router.get(f"{API}/publications/pub_1").mock(
        return_value=httpx.Response(200, json=publication(status="removed"))
    )
    assert await publishing.withdraw(rt, "biz_1", "pub_1") is None
    assert len(patched.calls) == 2
