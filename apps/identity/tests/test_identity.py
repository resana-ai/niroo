import json
import secrets
import time

import httpx
import pytest

from niroo_common import signing
from niroo_common.platform import TokenProvider
from niroo_common.security import TokenVerifier

from .conftest import ISSUER, WEB_SECRET, Browser, client_for, phone, settings_for

pytestmark = pytest.mark.integration


def verifier_for(http: httpx.AsyncClient) -> TokenVerifier:
    return TokenVerifier(jwks_url=f"{ISSUER}/.well-known/jwks.json", issuer=ISSUER, http=http)


async def test_discovery_publishes_endpoints_and_keys(http: httpx.AsyncClient) -> None:
    config = (await http.get("/.well-known/openid-configuration")).json()
    assert config["issuer"] == ISSUER
    assert config["code_challenge_methods_supported"] == ["S256"]
    assert "niroo.hires:write" in config["scopes_supported"]
    keys = (await http.get("/.well-known/jwks.json")).json()["keys"]
    assert keys
    assert keys[0]["alg"] == "RS256"
    assert "d" not in keys[0]


async def test_phone_login_issues_verifiable_tokens(
    browser: Browser, http: httpx.AsyncClient
) -> None:
    number = phone()
    flow = await browser.start()
    state = (await http.get(f"/v1/flows/{flow}")).json()
    assert state["status"] == "pending"
    assert state["sms"] is True
    assert set(state["messengers"]) == {"telegram", "bale"}
    sent = (await http.post(f"/v1/flows/{flow}/code", json={"phone": number})).json()
    assert sent["via"] == "dev"
    assert sent["phone"] == "+98" + number[1:]
    assert state["locale"] == "en"
    wrong = await http.post(f"/v1/flows/{flow}/verify", json={"code": "000000"})
    assert wrong.status_code == 422
    assert wrong.json()["detail"] == "That code isn't right."
    verified = await http.post(
        f"/v1/flows/{flow}/verify", json={"code": sent["dev_code"], "name": "Maryam Rezaei"}
    )
    code = browser.callback_code(verified.json()["redirect"])
    response = await browser.exchange(code)
    assert response.status_code == 200, response.text
    tokens = response.json()
    assert response.headers["cache-control"] == "no-store"
    claims = await verifier_for(http).verify(tokens["access_token"], audience="niroo")
    assert claims["sub"].startswith("usr_")
    assert claims["phone_number"] == "+98" + number[1:]
    assert claims["phone_number_verified"] is True
    assert "niroo.hires:write" in claims["scope"].split()
    identity = await verifier_for(http).verify(tokens["id_token"], audience="niroo-web")
    assert identity["nonce"] == "n-1"
    me = await http.get(
        "/oauth/userinfo", headers={"Authorization": f"Bearer {tokens['access_token']}"}
    )
    assert me.json()["name"] == "Maryam Rezaei"
    assert me.json()["locale"] == "en"
    renamed = await http.patch(
        "/v1/me",
        json={"name": "Maryam R.", "locale": "en"},
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert renamed.json()["name"] == "Maryam R."
    assert renamed.json()["locale"] == "en"


async def test_codes_typed_with_persian_digits_are_accepted(
    browser: Browser, http: httpx.AsyncClient
) -> None:
    flow = await browser.start()
    sent = (await http.post(f"/v1/flows/{flow}/code", json={"phone": phone()})).json()
    persian = sent["dev_code"].translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))
    verified = await http.post(
        f"/v1/flows/{flow}/verify", json={"code": f" {persian} ", "name": "مریم رضایی"}
    )
    assert verified.status_code == 200, verified.text
    tokens = (await browser.exchange(browser.callback_code(verified.json()["redirect"]))).json()
    me = await http.get(
        "/oauth/userinfo", headers={"Authorization": f"Bearer {tokens['access_token']}"}
    )
    assert me.json()["name"] == "مریم رضایی"


async def test_codes_are_single_use_and_pkce_bound(
    browser: Browser, http: httpx.AsyncClient
) -> None:
    code = await browser.code_for(await browser.start(), phone())
    stolen = await browser.exchange(code, verifier="x" * 50)
    assert stolen.status_code == 400
    assert stolen.json()["error"] == "invalid_grant"
    first = await browser.exchange(code)
    assert first.status_code == 200
    replay = await browser.exchange(code)
    assert replay.json()["error"] == "invalid_grant"
    after = await http.post(
        "/oauth/token",
        data={"grant_type": "refresh_token", "refresh_token": first.json()["refresh_token"]},
        auth=("niroo-web", "web-secret-for-tests"),
    )
    assert after.json()["error"] == "invalid_grant"


async def test_refresh_rotates_and_detects_reuse(browser: Browser, http: httpx.AsyncClient) -> None:
    tokens = (await browser.exchange(await browser.code_for(await browser.start(), phone()))).json()

    async def refresh(token: str) -> httpx.Response:
        return await http.post(
            "/oauth/token",
            data={"grant_type": "refresh_token", "refresh_token": token},
            auth=("niroo-web", "web-secret-for-tests"),
        )

    rotated = await refresh(tokens["refresh_token"])
    assert rotated.status_code == 200
    assert rotated.json()["refresh_token"] != tokens["refresh_token"]
    reused = await refresh(tokens["refresh_token"])
    assert reused.json()["error"] == "invalid_grant"
    family_revoked = await refresh(rotated.json()["refresh_token"])
    assert family_revoked.json()["error"] == "invalid_grant"


async def test_phone_and_messenger_logins_share_one_account(
    browser: Browser, http: httpx.AsyncClient
) -> None:
    number = phone()
    first = (await browser.exchange(await browser.code_for(await browser.start(), number))).json()
    flow = await browser.start()
    link = (await http.post(f"/v1/flows/{flow}/messenger", json={"platform": "bale"})).json()
    service = await TokenProvider(
        token_url=f"{ISSUER}/oauth/token",
        client_id="niroo-chat",
        client_secret="dev-secret",
        http=http,
    ).token("niroo-internal")
    await http.post(
        f"/internal/v1/messenger-logins/{link['url'].split('login_', 1)[1]}",
        json={"phone": "+98" + number[1:], "platform": "bale", "chat_ref": "42"},
        headers={"Authorization": f"Bearer {service}"},
    )
    done = (await http.get(f"/v1/flows/{flow}")).json()
    second = (await browser.exchange(browser.callback_code(done["redirect"]))).json()
    verifier = verifier_for(http)
    a = await verifier.verify(first["access_token"], audience="niroo")
    b = await verifier.verify(second["access_token"], audience="niroo")
    assert a["sub"] == b["sub"]


async def test_bad_clients_and_redirects_are_refused(
    browser: Browser, http: httpx.AsyncClient
) -> None:
    unknown = await http.get(
        "/oauth/authorize",
        params={
            "client_id": "niroo-web",
            "redirect_uri": "https://evil.example/cb",
            "code_challenge": browser.challenge,
        },
    )
    assert unknown.status_code == 400
    no_pkce = await http.get(
        "/oauth/authorize",
        params={"client_id": "niroo-web", "redirect_uri": "http://niroo.test/auth/callback"},
    )
    assert no_pkce.status_code == 400
    bad_secret = await http.post(
        "/oauth/token",
        data={"grant_type": "authorization_code", "code": "x"},
        auth=("niroo-web", "wrong"),
    )
    assert bad_secret.status_code == 401
    assert bad_secret.json()["error"] == "invalid_client"


async def test_otp_attempts_and_resend_are_limited(
    browser: Browser, http: httpx.AsyncClient
) -> None:
    flow = await browser.start()
    number = phone()
    sent = await http.post(f"/v1/flows/{flow}/code", json={"phone": number})
    assert sent.status_code == 200
    again = await http.post(f"/v1/flows/{flow}/code", json={"phone": number})
    assert again.status_code == 429
    for _ in range(5):
        assert (
            await http.post(f"/v1/flows/{flow}/verify", json={"code": "111111"})
        ).status_code == 422
    locked = await http.post(f"/v1/flows/{flow}/verify", json={"code": sent.json()["dev_code"]})
    assert locked.status_code == 422
    assert locked.json()["detail"] == "Too many attempts; please request a new code."


async def test_services_get_internal_tokens(http: httpx.AsyncClient) -> None:
    provider = TokenProvider(
        token_url=f"{ISSUER}/oauth/token",
        client_id="niroo-agent",
        client_secret="dev-secret",
        http=http,
    )
    token = await provider.token("niroo-internal")
    claims = await verifier_for(http).verify(token, audience="niroo-internal")
    assert claims["azp"] == "niroo-agent"
    assert claims["resana:actor"] == "agent"
    assert claims["scope"] == "niroo.internal"
    refused = await http.post(
        "/oauth/token",
        data={
            "grant_type": "client_credentials",
            "client_id": "niroo-api",
            "client_secret": "nope",
        },
    )
    assert refused.status_code == 401
    other = await http.post(
        "/oauth/token",
        data={
            "grant_type": "client_credentials",
            "client_id": "niroo-api",
            "client_secret": "dev-secret",
            "audience": "https://elsewhere",
        },
    )
    assert other.json()["error"] == "invalid_target"


async def test_messenger_login_confirms_with_a_shared_contact(
    browser: Browser, http: httpx.AsyncClient
) -> None:
    flow = await browser.start(ui_locales="en")
    link = (await http.post(f"/v1/flows/{flow}/messenger", json={"platform": "telegram"})).json()
    assert link["url"].startswith("https://t.me/niroo_test_bot?start=login_")
    nonce = link["url"].split("login_", 1)[1]
    service = await TokenProvider(
        token_url=f"{ISSUER}/oauth/token",
        client_id="niroo-chat",
        client_secret="dev-secret",
        http=http,
    ).token("niroo-internal")
    waiting = (await http.get(f"/v1/flows/{flow}")).json()
    assert waiting["status"] == "pending"
    assert waiting["locale"] == "en"
    number = phone()
    confirmed = await http.post(
        f"/internal/v1/messenger-logins/{nonce}",
        json={
            "phone": "+98" + number[1:],
            "platform": "telegram",
            "chat_ref": "777",
            "name": "Sara",
        },
        headers={"Authorization": f"Bearer {service}"},
    )
    assert confirmed.status_code == 200, confirmed.text
    done = (await http.get(f"/v1/flows/{flow}")).json()
    assert done["status"] == "done"
    tokens = (await browser.exchange(browser.callback_code(done["redirect"]))).json()
    claims = await verifier_for(http).verify(tokens["access_token"], audience="niroo")
    assert claims["phone_number"] == "+98" + number[1:]
    assert claims["locale"] == "en"
    finished = await http.get(f"/v1/flows/{flow}")
    assert finished.status_code == 409
    assert finished.json()["detail"] == "This sign-in has already been completed."


async def test_messenger_login_needs_a_service_token(
    browser: Browser, http: httpx.AsyncClient
) -> None:
    flow = await browser.start()
    link = (await http.post(f"/v1/flows/{flow}/messenger", json={"platform": "bale"})).json()
    assert link["url"].startswith("https://ble.ir/niroo_test_bot?start=login_")
    refused = await http.post(
        f"/internal/v1/messenger-logins/{link['url'].split('login_', 1)[1]}",
        json={"phone": "+989121234567", "platform": "bale", "chat_ref": "1"},
    )
    assert refused.status_code == 401


async def test_without_sms_or_dev_codes_phone_login_says_why(database_url: str) -> None:
    async for http in client_for(settings_for(database_url, dev_codes=False)):
        browser = Browser(http, "v" * 60, "s")
        flow = await browser.start()
        state = (await http.get(f"/v1/flows/{flow}")).json()
        assert state["sms"] is False
        response = await http.post(f"/v1/flows/{flow}/code", json={"phone": phone()})
        assert response.status_code == 503
        assert response.json()["code"] == "NIROO_OTP_UNDELIVERABLE"
        assert "Telegram or Bale" in response.json()["detail"]


BOT_TOKEN = "123456:mini-app-test-token"
MINI_GRANT = "urn:niroo:params:oauth:grant-type:mini-app"


def launch(user_id: int, *, age: int = 0, token: str = BOT_TOKEN) -> str:
    user = json.dumps({"id": user_id, "first_name": "Reza"}, separators=(",", ":"))
    fields = {"auth_date": str(int(time.time()) - age), "query_id": "AAQ", "user": user}
    return signing.sign_web_app(fields, token)


async def mini_grant(http: httpx.AsyncClient, init_data: str) -> httpx.Response:
    return await http.post(
        "/oauth/token",
        data={"grant_type": MINI_GRANT, "init_data": init_data},
        auth=("niroo-web", WEB_SECRET),
    )


async def test_the_mini_app_signs_in_once_the_messenger_account_is_linked(
    database_url: str,
) -> None:
    telegram_user = 700_000 + secrets.randbelow(100_000)
    settings = settings_for(database_url, telegram_bot_token=BOT_TOKEN)
    async for http in client_for(settings):
        unlinked = await mini_grant(http, launch(telegram_user))
        assert unlinked.status_code == 400
        assert unlinked.json()["error"] == "account_not_linked"
        browser = Browser(http, secrets.token_urlsafe(48), secrets.token_urlsafe(12))
        number = phone()
        signed_in = (
            await browser.exchange(await browser.code_for(await browser.start(), number))
        ).json()
        bearer = {"Authorization": f"Bearer {signed_in['access_token']}"}
        refused = await http.post(
            "/v1/messenger-accounts",
            json={"init_data": launch(telegram_user, age=7200)},
            headers=bearer,
        )
        assert refused.status_code == 422
        linked = await http.post(
            "/v1/messenger-accounts", json={"init_data": launch(telegram_user)}, headers=bearer
        )
        assert linked.status_code == 201, linked.text
        assert linked.json() == {"platform": "telegram", "status": "linked"}
        anonymous = await http.post(
            "/v1/messenger-accounts", json={"init_data": launch(telegram_user)}
        )
        assert anonymous.status_code == 401
        granted = await mini_grant(http, launch(telegram_user))
        assert granted.status_code == 200, granted.text
        tokens = granted.json()
        assert "niroo.hires:read" in tokens["scope"]
        assert tokens["refresh_token"]
        verifier = verifier_for(http)
        mini = await verifier.verify(tokens["access_token"], audience="niroo")
        phone_login = await verifier.verify(signed_in["access_token"], audience="niroo")
        assert mini["sub"] == phone_login["sub"]
        assert mini["phone_number"] == "+98" + number[1:]
        for bad in (
            launch(telegram_user, age=7200),
            launch(telegram_user, token="999:someone-else"),
            launch(telegram_user).replace("Reza", "Mina"),
            "",
        ):
            denied = await mini_grant(http, bad)
            assert denied.status_code == 400
            assert denied.json()["error"] == "invalid_grant"
        wrong_client = await http.post(
            "/oauth/token",
            data={"grant_type": MINI_GRANT, "init_data": launch(telegram_user)},
            auth=("niroo-web", "not-the-secret"),
        )
        assert wrong_client.status_code == 401


async def test_without_a_bot_token_mini_app_launches_are_refused(database_url: str) -> None:
    async for http in client_for(settings_for(database_url, telegram_bot_token="")):
        for token in (BOT_TOKEN, ""):
            denied = await mini_grant(http, launch(123, token=token))
            assert denied.status_code == 400
            assert denied.json()["error"] == "invalid_grant"
