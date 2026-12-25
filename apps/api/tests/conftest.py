import json
import os
import re
import secrets
import zlib
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import httpx
import pytest
import respx
from alembic import command
from alembic.config import Config
from asgi_lifespan import LifespanManager
from testcontainers.community.postgres import PostgresContainer

from niroo_api.db import SCHEMA
from niroo_api.main import build_runtime, create_app
from niroo_api.runtime import Runtime
from niroo_api.services import captcha
from niroo_api.settings import Settings
from niroo_common.bus import MemoryBus
from niroo_common.kv import MemoryKV
from niroo_domain import assessment, screening
from niroo_testkit import (
    IDENTITY,
    KEYS,
    Outside,
    agent_headers,
    create_app_role,
    create_database,
    drop_database,
    owner_headers,
    service_headers,
)

API_DIR = Path(__file__).resolve().parents[1]
__all__ = ["KEYS", "Outside", "agent_headers", "owner_headers", "service_headers"]
MERCHANT = "1344b5d4-0048-11e8-94db-005056a205be"


@pytest.fixture(scope="session")
def postgres() -> Iterator[PostgresContainer]:
    admin = os.environ.get("NIROO_TEST_PG_ADMIN")
    if admin:  # a PostgreSQL that already runs, for machines without Docker
        create_app_role(admin)
        suffix, made = f"_{secrets.token_hex(4)}", list[str]()
        local = SimpleNamespace(get_connection_url=lambda: admin, suffix=suffix, made=made)
        yield cast(PostgresContainer, local)
        for name in made:
            drop_database(admin, name)
        return
    with PostgresContainer(
        "postgres:18-alpine",
        username="postgres",
        password="postgres",
        dbname="niroo",
        driver="asyncpg",
    ) as pg:
        create_app_role(pg.get_connection_url())
        yield pg


def provision(pg: PostgresContainer, dbname: str) -> str:
    if isinstance(pg, SimpleNamespace):  # shared server: a name of its own, dropped at the end
        dbname += pg.suffix
        pg.made.append(dbname)
    url = create_database(pg.get_connection_url(), dbname, schema=SCHEMA)
    cfg = Config(str(API_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    return url


@pytest.fixture(scope="session")
def database_url(postgres: PostgresContainer) -> str:
    return provision(postgres, "niroo")


def settings_for(database_url: str) -> Settings:
    return Settings(
        database_url=database_url,
        oauth_endpoint=f"{IDENTITY}/oauth/token",
        oidc_issuer=IDENTITY,
        web_url="http://niroo.test",
        api_public_url="http://niroo.test/api",
        zarinpal_merchant_id=MERCHANT,
        zarinpal_sandbox=True,
        sourcing_internal_url="http://sourcing.test",
        chat_internal_url="http://chat.test",
        redis_url="memory://",
        kafka_bootstrap="",
        run_relay=False,
        run_consumers=False,
        captcha_difficulty=4,
        webhooks_allow_private=True,
        webhook_timeout_seconds=3,
    )


@dataclass
class Siblings:
    outside: Outside = field(default_factory=Outside)
    codes: list[dict[str, Any]] = field(default_factory=list)
    rendered: list[str] = field(default_factory=list)
    router: respx.Router | None = None

    def code_for(self, phone_e164: str) -> str:
        code = next(c["code"] for c in reversed(self.codes) if c["phone"] == phone_e164)
        assert isinstance(code, str)
        return code

    def _code(self, request: httpx.Request) -> httpx.Response:
        self.codes.append(json.loads(request.content))
        return httpx.Response(200, json={"sent_via": "sms"})

    def _render(self, request: httpx.Request) -> httpx.Response:
        self.rendered.append(json.loads(request.content)["html"])
        return httpx.Response(
            200, content=b"%PDF report", headers={"content-type": "application/pdf"}
        )

    def _verify(self, request: httpx.Request) -> httpx.Response:
        handle = "@" + str(json.loads(request.content)["handle"]).lstrip("@")
        return httpx.Response(
            200,
            json={
                "bot_is_admin": True,
                "title": handle,
                "connection_id": f"-100{zlib.crc32(handle.encode())}",
                "username": handle[1:],
            },
        )

    def install(self, router: respx.Router) -> None:
        self.outside.install(router)
        router.post("http://chat.test/internal/v1/channels/verify").mock(side_effect=self._verify)
        router.post("http://chat.test/internal/v1/notify/code").mock(side_effect=self._code)
        router.post("http://sourcing.test/internal/v1/posters").mock(
            return_value=httpx.Response(
                200, content=b"%PDF poster", headers={"content-type": "application/pdf"}
            )
        )
        router.post("http://sourcing.test/internal/v1/documents/render").mock(
            side_effect=self._render
        )
        router.post("http://sourcing.test/internal/v1/files").mock(
            return_value=httpx.Response(
                201, json={"key": "biz/cv.pdf", "extraction": {"skills": ["espresso"]}}
            )
        )
        router.delete(url__regex=r"http://sourcing.test/internal/v1/files/.+").mock(
            return_value=httpx.Response(204)
        )
        router.post("http://chat.test/internal/v1/web-turns").mock(
            return_value=httpx.Response(200, json={"messages": [{"text": "Hi"}]})
        )


@pytest.fixture
def siblings() -> Iterator[Siblings]:
    doubles = Siblings()
    with respx.mock(assert_all_called=False, using="httpx") as router:
        doubles.install(router)
        doubles.router = router
        router.route(host="test").pass_through()
        router.route(host="niroo").pass_through()  # a tool calls its own route in this process
        router.route(host="openrouter.ai").pass_through()
        yield doubles


@pytest.fixture
async def runtime(database_url: str, siblings: Siblings) -> AsyncIterator[Runtime]:
    del siblings
    async with httpx.AsyncClient() as http:
        rt = build_runtime(
            settings_for(database_url),
            http=http,
            kv=MemoryKV(),
            publisher=MemoryBus(),
            verifier=KEYS.verifier(),
        )
        yield rt


@pytest.fixture
async def client(runtime: Runtime) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(runtime.settings, runtime=runtime)
    async with (
        LifespanManager(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as http,
    ):
        yield http


def solved_captcha(challenge: str) -> dict[str, str]:
    return {"challenge": challenge, "nonce": captcha.solve(challenge)}


STORY = "I need an experienced barista for the evening shift in Shiraz, Zand Street"
INTAKE_ANSWERS = {
    "role": "Barista",
    "hours": "Saturday to Wednesday, 4 to 10 pm",
    "salary": "That range works, with insurance",
    "experience": "At least 2 years",
    "area": "Zand Street",
    "start": "From the start of next month",
    "headcount": "One person",
    "employment": "Full-time",
}
STORY_FA = "یه باریستای باتجربه برای شیفت عصر می‌خوام، شیراز، خیابان زند"
INTAKE_ANSWERS_FA = {
    "role": "باریستا",
    "hours": "شنبه تا چهارشنبه ۴ تا ۱۰ شب",
    "salary": "همین بازه خوبه، با بیمه",
    "experience": "حداقل ۲ سال",
    "area": "خیابان زند",
    "start": "از اول ماه بعد",
    "headcount": "یک نفر",
    "employment": "تمام وقت",
}
PERSIAN = re.compile(r"[\u0600-\u06ff\u00ab\u00bb]")


@dataclass
class Flow:
    http: httpx.AsyncClient
    runtime: Runtime
    siblings: Siblings
    code: str = ""

    async def business(
        self,
        sub: str = "usr_owner",
        *,
        name: str = "Café Naranj",
        city: str = "Shiraz",
        **claims: Any,
    ) -> tuple[str, dict[str, str]]:
        response = await self.http.post(
            "/v1/business",
            json={"name": name, "city": city, "industry": "cafe_restaurant", "area": "Zand Street"},
            headers=owner_headers(sub, **claims),
        )
        assert response.status_code == 201, response.text
        biz = response.json()["id"]
        return biz, owner_headers(sub, biz, **claims)

    async def intake(
        self,
        headers: dict[str, str],
        text: str = STORY,
        answers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        replies = answers or INTAKE_ANSWERS
        response = await self.http.post("/v1/hires", json={"text": text}, headers=headers)
        assert response.status_code == 201, response.text
        body = response.json()
        hire_id = body["hire_id"]
        for _ in range(8):
            question = body["next_question"]
            if question is None:
                break
            response = await self.http.post(
                f"/v1/hires/{hire_id}/intake",
                json={"answer": replies[question["id"]]},
                headers=headers,
            )
            assert response.status_code == 200, response.text
            body = response.json()
        assert isinstance(body, dict)
        assert body["pending_action_id"], body
        return body

    async def decide(
        self, headers: dict[str, str], approval_id: str, decision: str = "approve", **extra: Any
    ) -> httpx.Response:
        return await self.http.post(
            f"/v1/approvals/{approval_id}/decision",
            json={"decision": decision, **extra},
            headers=headers,
        )

    async def published(self, headers: dict[str, str]) -> tuple[str, str]:
        body = await self.intake(headers)
        response = await self.decide(headers, body["pending_action_id"])
        assert response.status_code == 200, response.text
        hire_id = body["hire_id"]
        links = await self.http.get(f"/v1/hires/{hire_id}/links", headers=headers)
        assert links.status_code == 200, links.text
        code = next(link["code"] for link in links.json() if link["kind"] == "web")
        return hire_id, code

    async def pay(
        self, headers: dict[str, str], product: str = "project", hire_id: str | None = None
    ) -> None:
        checkout = await self.http.post(
            "/v1/billing/checkout", json={"product": product, "hire_id": hire_id}, headers=headers
        )
        assert checkout.status_code == 201, checkout.text
        authority = checkout.json()["checkout_url"].rsplit("/", 1)[1]
        back = await self.http.get(
            "/v1/public/payments/zarinpal",
            params={
                "payment": checkout.json()["session_id"],
                "Authority": authority,
                "Status": "OK",
            },
        )
        assert back.status_code == 303
        assert "paid=1" in back.headers["location"]

    async def apply(self, code: str, name: str, phone: str | None = None) -> dict[str, Any]:
        challenge = (await self.http.get("/v1/public/captcha")).json()["challenge"]
        response = await self.http.post(
            f"/v1/public/apply/{code}",
            json={"name": name, "phone": phone, "captcha": solved_captcha(challenge)},
        )
        assert response.status_code == 201, response.text
        body = response.json()
        assert isinstance(body, dict)
        return body

    async def screen(
        self, code: str, name: str, *, strong: bool = True, replies: dict[str, str] | None = None
    ) -> tuple[str, str, str]:
        applied = await self.apply(code, name)
        candidate_id = applied["conversation"].split(":", 1)[1]
        route = await self.http.get(
            f"/internal/v1/candidates/{candidate_id}/route", headers=service_headers("niroo-agent")
        )
        assert route.status_code == 200, route.text
        biz = route.json()["business_id"]
        agent = service_headers("niroo-agent", biz)
        context = await self.http.get(
            f"/internal/v1/candidates/{candidate_id}/context", headers=agent
        )
        assert context.status_code == 200, context.text
        data = context.json()
        consent = await self.http.post(
            f"/internal/v1/candidates/{candidate_id}/consent", json={"granted": True}, headers=agent
        )
        assert consent.status_code == 200, consent.text
        specs = [screening.QuestionSpec.from_dict(q) for q in data["questions"]]
        chosen = replies or (STRONG_REPLIES if strong else WEAK_REPLIES)
        answers = []
        for spec in specs:
            text = chosen.get(spec.key, "Yes")
            extraction = screening.extract(spec, text)
            answers.append(assessment.Answer(spec.key, text, extraction.structured))
            response = await self.http.post(
                f"/internal/v1/candidates/{candidate_id}/answers",
                json={
                    "question_id": spec.key,
                    "text": text,
                    "structured": extraction.structured,
                    "display": extraction.display,
                },
                headers=agent,
            )
            assert response.status_code == 200, response.text
        done = await self.http.post(
            f"/internal/v1/candidates/{candidate_id}/complete", headers=agent
        )
        assert done.status_code == 200, done.text
        result = assessment.assess(specs, answers, role_title=data["hire"]["role_title"])
        saved = await self.http.post(
            f"/internal/v1/candidates/{candidate_id}/assessment",
            json=result.to_dict(),
            headers=agent,
        )
        assert saved.status_code == 201, saved.text
        return candidate_id, applied["candidate_token"], biz


STRONG_REPLIES = {
    "skill": "Yes, I've used an espresso machine for two years",
    "experience": "3 years",
    "schedule": "Yes, I'm free in the evenings",
    "commute": "Under 15 minutes",
    "salary": "16 million toman",
    "start": "This week",
}
WEAK_REPLIES = {
    "skill": "No",
    "experience": "None",
    "schedule": "No, only mornings",
    "commute": "Over an hour",
    "salary": "40 million toman",
    "start": "More than two weeks",
}
STRONG_REPLIES_FA = {
    "skill": "بله، دو سال با دستگاه اسپرسو کار کردم",
    "experience": "۳ سال",
    "schedule": "بله، عصرها آزادم",
    "commute": "کمتر از ۱۵ دقیقه",
    "salary": "۱۶ میلیون تومان",
    "start": "همین هفته",
}


@pytest.fixture
def flow(client: httpx.AsyncClient, runtime: Runtime, siblings: Siblings) -> Flow:
    return Flow(client, runtime, siblings)
