import base64
import hashlib
import secrets
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from alembic import command
from alembic.config import Config
from asgi_lifespan import LifespanManager
from testcontainers.community.postgres import PostgresContainer

from niroo_identity.main import create_app
from niroo_identity.models import SCHEMA
from niroo_identity.settings import Settings
from niroo_testkit import create_app_role, create_database

IDENTITY_DIR = Path(__file__).resolve().parents[1]
ISSUER = "http://identity.test"
REDIRECT = "http://niroo.test/auth/callback"
WEB_SECRET = "web-secret-for-tests"


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    with PostgresContainer(
        "postgres:18-alpine",
        username="postgres",
        password="postgres",
        dbname="niroo",
        driver="asyncpg",
    ) as pg:
        create_app_role(pg.get_connection_url())
        url = create_database(pg.get_connection_url(), "identity", schema=SCHEMA)
        cfg = Config(str(IDENTITY_DIR / "alembic.ini"))
        cfg.set_main_option("script_location", str(IDENTITY_DIR / "migrations"))
        cfg.set_main_option("sqlalchemy.url", url)
        command.upgrade(cfg, "head")
        yield url


def settings_for(database_url: str, **overrides: object) -> Settings:
    values: dict[str, object] = {
        "env": "dev",
        "database_url": database_url,
        "issuer": ISSUER,
        "public_url": "http://niroo.test",
        "redis_url": "memory://",
        "web_redirect_uris": [REDIRECT],
        "web_client_secret": WEB_SECRET,
        "login_url": "http://niroo.test/login",
        "dev_codes": True,
        "telegram_bot": "niroo_test_bot",
        "bale_bot": "niroo_test_bot",
    }
    values.update(overrides)
    return Settings.model_validate(values)


@dataclass
class Browser:
    http: httpx.AsyncClient
    verifier: str
    state: str

    @property
    def challenge(self) -> str:
        return (
            base64.urlsafe_b64encode(hashlib.sha256(self.verifier.encode()).digest())
            .rstrip(b"=")
            .decode()
        )

    async def start(self, **extra: str) -> str:
        response = await self.http.get(
            "/oauth/authorize",
            params={
                "response_type": "code",
                "client_id": "niroo-web",
                "redirect_uri": REDIRECT,
                "scope": "openid profile phone offline_access",
                "state": self.state,
                "nonce": "n-1",
                "code_challenge": self.challenge,
                "code_challenge_method": "S256",
                **extra,
            },
        )
        assert response.status_code == 303, response.text
        location = urlparse(response.headers["location"])
        assert location.path == "/login"
        return parse_qs(location.query)["flow"][0]

    async def code_for(self, flow: str, phone: str, name: str | None = None) -> str:
        sent = await self.http.post(f"/v1/flows/{flow}/code", json={"phone": phone})
        assert sent.status_code == 200, sent.text
        verified = await self.http.post(
            f"/v1/flows/{flow}/verify", json={"code": sent.json()["dev_code"], "name": name}
        )
        assert verified.status_code == 200, verified.text
        return self.callback_code(verified.json()["redirect"])

    def callback_code(self, redirect: str) -> str:
        parsed = urlparse(redirect)
        query = parse_qs(parsed.query)
        assert f"{parsed.scheme}://{parsed.netloc}{parsed.path}" == REDIRECT
        assert query["state"] == [self.state]
        return query["code"][0]

    async def exchange(self, code: str, verifier: str | None = None) -> httpx.Response:
        return await self.http.post(
            "/oauth/token",
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": REDIRECT,
                "code_verifier": verifier or self.verifier,
            },
            auth=("niroo-web", WEB_SECRET),
        )


async def client_for(settings: Settings) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(settings)
    async with LifespanManager(app) as manager:
        transport = httpx.ASGITransport(app=manager.app, client=("203.0.113.7", 5000))
        async with httpx.AsyncClient(transport=transport, base_url=ISSUER) as http:
            yield http


@pytest.fixture
async def http(database_url: str) -> AsyncIterator[httpx.AsyncClient]:
    async for client in client_for(settings_for(database_url)):
        yield client


@pytest.fixture
def browser(http: httpx.AsyncClient) -> Browser:
    return Browser(http, secrets.token_urlsafe(48), secrets.token_urlsafe(12))


def phone() -> str:
    return f"0912{secrets.randbelow(10_000_000):07d}"
