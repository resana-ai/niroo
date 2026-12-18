import base64
import hashlib
import hmac
import json
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from niroo_common.ids import new_id
from niroo_common.integrations.sms import SmsError
from niroo_common.kv import hit_rate_limit
from niroo_common.problems import Problem
from niroo_common.signing import verify_web_app
from niroo_common.telemetry import business_counter, get_logger
from niroo_domain.text import normalize_phone
from niroo_identity.models import AuthCode, LoginFlow, MessengerAccount, RefreshToken, User
from niroo_identity.runtime import Runtime
from niroo_identity.settings import OWNER_SCOPES

log = get_logger("niroo.identity")
LOGINS = business_counter("niroo_identity_logins_total", "Completed logins")
CODE = "Your Niroo sign-in code: {code}\nDon't share it with anyone."


class OAuthError(Exception):
    def __init__(self, error: str, description: str, status: int = 400) -> None:
        super().__init__(description)
        self.error = error
        self.description = description
        self.status = status


def now() -> datetime:
    return datetime.now(UTC)


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def pkce(verifier: str) -> str:
    raw = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def granted(requested: str) -> str:
    asked = set(requested.split())
    base = [s for s in ("openid", "profile", "phone", "offline_access") if s in asked]
    return " ".join([*base, *OWNER_SCOPES.split()])


def check_client(rt: Runtime, client_id: str, redirect_uri: str) -> None:
    if client_id != rt.settings.web_client_id:
        raise Problem(400, "validation-error", "unknown client")
    if redirect_uri not in rt.settings.web_redirect_uris:
        raise Problem(400, "validation-error", "redirect_uri is not registered")


async def start_flow(rt: Runtime, session: AsyncSession, params: dict[str, str]) -> LoginFlow:
    check_client(rt, params.get("client_id", ""), params.get("redirect_uri", ""))
    if params.get("response_type", "code") != "code":
        raise Problem(400, "validation-error", "only response_type=code is supported")
    if not params.get("code_challenge") or params.get("code_challenge_method", "S256") != "S256":
        raise Problem(400, "validation-error", "PKCE with S256 is required")
    flow = LoginFlow(
        id=new_id("flw"),
        client_id=params["client_id"],
        redirect_uri=params["redirect_uri"],
        scope=granted(params.get("scope", "openid")),
        state=params.get("state"),
        nonce=params.get("nonce"),
        code_challenge=params["code_challenge"],
        locale="fa" if params.get("ui_locales", "").startswith("fa") else "en",
        expires_at=now() + timedelta(seconds=rt.settings.flow_ttl),
    )
    session.add(flow)
    await session.flush()
    return flow


async def load_flow(session: AsyncSession, flow_id: str, *, lock: bool = False) -> LoginFlow:
    stmt = select(LoginFlow).where(LoginFlow.id == flow_id)
    flow = await session.scalar(stmt.with_for_update() if lock else stmt)
    if flow is None or flow.expires_at < now():
        raise Problem(410, "gone", "This sign-in page has expired; please sign in again.")
    if flow.status == "done":
        raise Problem(409, "conflict", "This sign-in has already been completed.")
    return flow


def _otp_digest(rt: Runtime, flow_id: str, code: str) -> str:
    key = rt.settings.phone_pepper.get_secret_value().encode()
    return hmac.new(key, f"{flow_id}:{code}".encode(), hashlib.sha256).hexdigest()


async def send_code(
    rt: Runtime, session: AsyncSession, flow: LoginFlow, raw_phone: str, ip: str
) -> dict[str, Any]:
    phone = normalize_phone(raw_phone)
    if phone is None:
        raise Problem(422, "validation-error", "That mobile number isn't valid.")
    for key, limit, window in (
        (f"idp:otp:phone:{phone}", 1, 60),
        (f"idp:otp:phone-hour:{phone}", 5, 3600),
        (f"idp:otp:ip:{ip}", 10, 600),
    ):
        limited, _, reset = await hit_rate_limit(rt.kv, key, limit, window)
        if limited:
            raise Problem(429, "rate-limited", retry_after=reset)
    code = f"{secrets.randbelow(1_000_000):06d}"
    flow.phone_e164 = phone
    flow.otp_digest = _otp_digest(rt, flow.id, code)
    flow.otp_expires_at = now() + timedelta(seconds=rt.settings.otp_ttl)
    text = CODE.format(code=code)
    via = None
    if rt.sms is not None:
        try:
            await rt.sms.send_code(phone, code, text)
            via = "sms"
        except SmsError as exc:
            log.warning("identity.sms_failed", error=str(exc))
    out: dict[str, Any] = {"phone": phone, "expires_in": rt.settings.otp_ttl}
    if via is None and rt.settings.dev_codes and rt.settings.env == "dev":
        via = "dev"
        out["dev_code"] = code
        log.info("identity.dev_code", flow=flow.id)
    if via is None:
        raise Problem(
            503,
            "otp-undeliverable",
            "SMS isn't available right now; please sign in with Telegram or Bale.",
        )
    out["via"] = via
    return out


async def verify_code(
    rt: Runtime, session: AsyncSession, flow: LoginFlow, code: str, name: str | None
) -> str:
    if (
        flow.otp_digest is None
        or flow.phone_e164 is None
        or flow.otp_expires_at is None
        or flow.otp_expires_at < now()
    ):
        raise Problem(422, "otp-invalid", "This code has expired; please request a new one.")
    attempts_key = f"idp:attempts:{flow.id}:{flow.otp_digest[:12]}"
    attempts = int(await rt.kv.incr(attempts_key))
    await rt.kv.expire(attempts_key, rt.settings.otp_ttl)
    if attempts > rt.settings.otp_attempts:
        raise Problem(422, "otp-invalid", "Too many attempts; please request a new code.")
    if not hmac.compare_digest(flow.otp_digest, _otp_digest(rt, flow.id, code.strip())):
        raise Problem(422, "otp-invalid", "That code isn't right.")
    user = await user_for_phone(session, flow.phone_e164, name, flow.locale)
    return await complete(rt, session, flow, user)


async def user_for_phone(session: AsyncSession, phone: str, name: str | None, locale: str) -> User:
    user = await session.scalar(select(User).where(User.phone_e164 == phone))
    if user is None:
        user = User(
            id=new_id("usr"),
            phone_e164=phone,
            name=(name or "").strip()[:120],
            locale=locale,
            status="active",
        )
        session.add(user)
    elif name and not user.name:
        user.name = name.strip()[:120]
    if user.status != "active":
        raise Problem(403, "forbidden", "This account has been deactivated.")
    user.last_login_at = now()
    await session.flush()
    return user


async def complete(rt: Runtime, session: AsyncSession, flow: LoginFlow, user: User) -> str:
    code = secrets.token_urlsafe(32)
    session.add(
        AuthCode(
            digest=digest(code),
            flow_id=flow.id,
            user_id=user.id,
            client_id=flow.client_id,
            redirect_uri=flow.redirect_uri,
            scope=flow.scope,
            nonce=flow.nonce,
            code_challenge=flow.code_challenge,
            expires_at=now() + timedelta(seconds=rt.settings.code_ttl),
        )
    )
    flow.user_id = user.id
    flow.status = "done"
    flow.otp_digest = None
    LOGINS.inc()
    query = {"code": code, **({"state": flow.state} if flow.state else {})}
    return f"{flow.redirect_uri}?{urlencode(query)}"


def messenger_link(rt: Runtime, platform: str, nonce: str) -> str:
    bot = rt.settings.telegram_bot if platform == "telegram" else rt.settings.bale_bot
    if not bot:
        raise Problem(
            503, "channel-unavailable", f"Signing in with {platform.capitalize()} isn't available."
        )
    host = "https://t.me" if platform == "telegram" else "https://ble.ir"
    return f"{host}/{bot}?start=login_{nonce}"


async def start_messenger(
    rt: Runtime, session: AsyncSession, flow: LoginFlow, platform: str
) -> dict[str, Any]:
    if flow.messenger_nonce is None:
        flow.messenger_nonce = secrets.token_urlsafe(18)
        await session.flush()
    return {"url": messenger_link(rt, platform, flow.messenger_nonce), "platform": platform}


async def confirm_messenger(
    rt: Runtime,
    session: AsyncSession,
    nonce: str,
    *,
    phone: str,
    platform: str,
    chat_ref: str,
    name: str | None,
) -> dict[str, Any]:
    flow = await session.scalar(
        select(LoginFlow).where(LoginFlow.messenger_nonce == nonce).with_for_update()
    )
    if flow is None or flow.expires_at < now() or flow.status != "pending":
        raise Problem(410, "gone", "login link expired")
    normalized = normalize_phone(phone)
    if normalized is None:
        raise Problem(422, "validation-error", "bad phone")
    user = await user_for_phone(session, normalized, name, flow.locale)
    account = await session.scalar(
        select(MessengerAccount).where(MessengerAccount.chat_ref == f"{platform}:{chat_ref}")
    )
    if account is None:
        session.add(
            MessengerAccount(
                id=new_id("msa"),
                user_id=user.id,
                platform=platform,
                chat_ref=f"{platform}:{chat_ref}",
            )
        )
    else:
        account.user_id = user.id
    flow.phone_e164 = normalized
    flow.user_id = user.id
    flow.status = "confirmed"
    await session.flush()
    return {"user_id": user.id, "name": user.name, "locale": flow.locale}


async def flow_status(rt: Runtime, session: AsyncSession, flow: LoginFlow) -> dict[str, Any]:
    if flow.status == "confirmed" and flow.user_id:
        user = await session.get(User, flow.user_id)
        if user is not None:
            return {"status": "done", "redirect": await complete(rt, session, flow, user)}
    return {"status": flow.status, "phone": flow.phone_e164}


def access_token(rt: Runtime, user: User, client_id: str, scope: str) -> str:
    issued = int(now().timestamp())
    return rt.key.sign(
        {
            "iss": rt.settings.issuer,
            "sub": user.id,
            "aud": rt.settings.audience,
            "iat": issued,
            "exp": issued + rt.settings.access_ttl,
            "scope": scope,
            "azp": client_id,
            "name": user.name,
            "phone_number": user.phone_e164,
            "phone_number_verified": True,
            "locale": user.locale,
            "resana:actor": "user",
            "jti": secrets.token_urlsafe(12),
        }
    )


def id_token(rt: Runtime, user: User, client_id: str, nonce: str | None) -> str:
    issued = int(now().timestamp())
    claims: dict[str, Any] = {
        "iss": rt.settings.issuer,
        "sub": user.id,
        "aud": client_id,
        "iat": issued,
        "exp": issued + rt.settings.access_ttl,
        "name": user.name,
        "phone_number": user.phone_e164,
        "phone_number_verified": True,
        "locale": user.locale,
    }
    if nonce:
        claims["nonce"] = nonce
    return rt.key.sign(claims)


async def tokens_for(
    rt: Runtime,
    session: AsyncSession,
    user: User,
    client_id: str,
    scope: str,
    *,
    nonce: str | None = None,
    family: str | None = None,
) -> dict[str, Any]:
    refresh = secrets.token_urlsafe(40)
    session.add(
        RefreshToken(
            digest=digest(refresh),
            family=family or new_id("fam"),
            user_id=user.id,
            client_id=client_id,
            scope=scope,
            expires_at=now() + timedelta(seconds=rt.settings.refresh_ttl),
        )
    )
    await session.flush()
    return {
        "access_token": access_token(rt, user, client_id, scope),
        "id_token": id_token(rt, user, client_id, nonce),
        "refresh_token": refresh,
        "token_type": "Bearer",
        "expires_in": rt.settings.access_ttl,
        "scope": scope,
    }


MINI_APP_SCOPE = "openid profile phone offline_access"


def mini_app_identity(rt: Runtime, init_data: str) -> tuple[str, str]:
    bots = (("telegram", rt.settings.telegram_bot_token), ("bale", rt.settings.bale_bot_token))
    for platform, token in bots:
        if token is None or not token.get_secret_value():
            continue
        fields = verify_web_app(
            init_data, token.get_secret_value(), max_age=rt.settings.mini_app_max_age
        )
        if fields is None:
            continue
        try:
            user = json.loads(fields.get("user", ""))
        except ValueError:
            break
        if isinstance(user, dict) and user.get("id") is not None:
            return platform, str(user["id"])
        break
    raise OAuthError("invalid_grant", "the Mini App launch data is invalid or expired")


async def mini_app_tokens(
    rt: Runtime, session: AsyncSession, client_id: str, init_data: str
) -> dict[str, Any]:
    platform, user_ref = mini_app_identity(rt, init_data)
    account = await session.scalar(
        select(MessengerAccount).where(MessengerAccount.chat_ref == f"{platform}:{user_ref}")
    )
    user = await session.get(User, account.user_id) if account else None
    if user is None or user.status != "active":
        raise OAuthError(
            "account_not_linked", "sign in with your phone once to link this messenger account"
        )
    user.last_login_at = now()
    LOGINS.inc()
    return await tokens_for(rt, session, user, client_id, granted(MINI_APP_SCOPE))


async def link_mini_app(rt: Runtime, session: AsyncSession, user: User, init_data: str) -> str:
    try:
        platform, user_ref = mini_app_identity(rt, init_data)
    except OAuthError as exc:
        raise Problem(422, "validation-error", exc.description) from exc
    chat_ref = f"{platform}:{user_ref}"
    account = await session.scalar(
        select(MessengerAccount).where(MessengerAccount.chat_ref == chat_ref)
    )
    if account is None:
        session.add(
            MessengerAccount(
                id=new_id("msa"), user_id=user.id, platform=platform, chat_ref=chat_ref
            )
        )
    else:
        account.user_id = user.id
    await session.flush()
    return platform


async def exchange_code(
    rt: Runtime, session: AsyncSession, client_id: str, code: str, redirect_uri: str, verifier: str
) -> dict[str, Any]:
    row = await session.scalar(
        select(AuthCode).where(AuthCode.digest == digest(code)).with_for_update()
    )
    if row is None or row.client_id != client_id or row.redirect_uri != redirect_uri:
        raise OAuthError("invalid_grant", "the grant is invalid, expired or already used")
    if row.used:
        await session.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == row.user_id, RefreshToken.client_id == client_id)
            .values(revoked=True)
        )
        await session.commit()
        log.warning("identity.code_reuse", user=row.user_id)
        raise OAuthError("invalid_grant", "the grant is invalid, expired or already used")
    if row.expires_at < now():
        raise OAuthError("invalid_grant", "the grant is invalid, expired or already used")
    if not row.code_challenge or not hmac.compare_digest(pkce(verifier), row.code_challenge):
        raise OAuthError("invalid_grant", "the grant is invalid, expired or already used")
    row.used = True
    user = await session.get(User, row.user_id)
    if user is None or user.status != "active":
        raise OAuthError("invalid_grant", "the grant is invalid, expired or already used")
    return await tokens_for(rt, session, user, client_id, row.scope, nonce=row.nonce)


async def refresh(rt: Runtime, session: AsyncSession, client_id: str, token: str) -> dict[str, Any]:
    row = await session.scalar(
        select(RefreshToken).where(RefreshToken.digest == digest(token)).with_for_update()
    )
    if row is None or row.client_id != client_id or row.expires_at < now():
        raise OAuthError("invalid_grant", "the grant is invalid, expired or already used")
    if row.revoked:
        await session.execute(
            update(RefreshToken).where(RefreshToken.family == row.family).values(revoked=True)
        )
        await session.commit()
        log.warning("identity.refresh_reuse", family=row.family)
        raise OAuthError("invalid_grant", "the grant is invalid, expired or already used")
    row.revoked = True
    user = await session.get(User, row.user_id)
    if user is None or user.status != "active":
        raise OAuthError("invalid_grant", "the grant is invalid, expired or already used")
    return await tokens_for(rt, session, user, client_id, row.scope, family=row.family)


async def revoke(session: AsyncSession, token: str) -> None:
    row = await session.scalar(select(RefreshToken).where(RefreshToken.digest == digest(token)))
    if row is not None:
        await session.execute(
            update(RefreshToken).where(RefreshToken.family == row.family).values(revoked=True)
        )


def service_token(rt: Runtime, client_id: str, audience: str) -> str:
    issued = int(now().timestamp())
    return rt.key.sign(
        {
            "iss": rt.settings.issuer,
            "sub": client_id,
            "aud": audience,
            "iat": issued,
            "exp": issued + rt.settings.access_ttl,
            "scope": "niroo.internal",
            "azp": client_id,
            "resana:actor": "agent" if client_id == "niroo-agent" else "service",
            "jti": secrets.token_urlsafe(12),
        }
    )
