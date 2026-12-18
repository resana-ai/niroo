import base64
import hmac
from collections.abc import AsyncIterator
from typing import Annotated, Any, Literal
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from niroo_common.problems import Problem
from niroo_common.security import Principal, bearer_token, require_service
from niroo_domain.text import to_ascii_digits
from niroo_identity import service
from niroo_identity.models import User
from niroo_identity.runtime import Runtime
from niroo_identity.service import OAuthError
from niroo_identity.settings import OWNER_SCOPES

router = APIRouter()
internal = APIRouter(prefix="/internal/v1", include_in_schema=False)
FLOW_KEYS = (
    "response_type",
    "client_id",
    "redirect_uri",
    "scope",
    "state",
    "nonce",
    "code_challenge",
    "code_challenge_method",
    "ui_locales",
)


def runtime_of(request: Request) -> Runtime:
    rt: Runtime = request.app.state.runtime
    return rt


async def db(request: Request) -> AsyncIterator[AsyncSession]:
    async with runtime_of(request).sessionmaker() as session, session.begin():
        yield session


Db = Annotated[AsyncSession, Depends(db)]


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    return forwarded.split(",")[0].strip() or (request.client.host if request.client else "-")


async def oauth_error(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, OAuthError):
        raise exc
    return JSONResponse(
        {"error": exc.error, "error_description": exc.description},
        status_code=exc.status,
        headers={"Cache-Control": "no-store"},
    )


@router.get("/.well-known/openid-configuration", tags=["oidc"])
async def discovery(request: Request) -> dict[str, Any]:
    issuer = runtime_of(request).settings.issuer.rstrip("/")
    return {
        "issuer": issuer,
        "authorization_endpoint": f"{issuer}/oauth/authorize",
        "token_endpoint": f"{issuer}/oauth/token",
        "userinfo_endpoint": f"{issuer}/oauth/userinfo",
        "revocation_endpoint": f"{issuer}/oauth/revoke",
        "jwks_uri": f"{issuer}/.well-known/jwks.json",
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code", "refresh_token", "client_credentials"],
        "code_challenge_methods_supported": ["S256"],
        "token_endpoint_auth_methods_supported": ["client_secret_basic", "client_secret_post"],
        "subject_types_supported": ["public"],
        "id_token_signing_alg_values_supported": ["RS256"],
        "scopes_supported": ["openid", "profile", "phone", "offline_access", *OWNER_SCOPES.split()],
        "claims_supported": ["sub", "name", "phone_number", "phone_number_verified", "locale"],
        "ui_locales_supported": ["en", "fa"],
    }


@router.get("/.well-known/jwks.json", tags=["oidc"])
async def jwks(request: Request) -> dict[str, Any]:
    return {"keys": [key.jwk for key in runtime_of(request).keys]}


@router.get("/oauth/authorize", tags=["oidc"], response_class=RedirectResponse)
async def authorize(request: Request, session: Db) -> RedirectResponse:
    rt = runtime_of(request)
    params = {k: v for k, v in request.query_params.items() if k in FLOW_KEYS}
    flow = await service.start_flow(rt, session, params)
    query = urlencode({"flow": flow.id, "lang": flow.locale})
    return RedirectResponse(f"{rt.settings.login_url}?{query}", status_code=303)


def _client(form: dict[str, str], authorization: str | None) -> tuple[str, str | None]:
    client_id, secret = form.get("client_id", ""), form.get("client_secret")
    if authorization and authorization.lower().startswith("basic "):
        try:
            decoded = base64.b64decode(authorization.split(" ", 1)[1]).decode()
        except ValueError as exc:
            raise OAuthError("invalid_client", "malformed basic credentials", 401) from exc
        client_id, _, secret = decoded.partition(":")
    return client_id, secret


def _secret_ok(expected: str, given: str | None) -> bool:
    return given is not None and hmac.compare_digest(expected.encode(), given.encode())


def _service_grant(
    rt: Runtime, form: dict[str, str], client_id: str, secret: str | None
) -> dict[str, Any]:
    expected = rt.settings.service_secrets.get(client_id)
    if expected is None or not _secret_ok(expected.get_secret_value(), secret):
        raise OAuthError("invalid_client", "unknown service client", 401)
    audience = form.get("audience") or rt.settings.internal_audience
    if audience not in {rt.settings.internal_audience, "resana-platform"}:
        raise OAuthError("invalid_target", "audience is not allowed")
    return {
        "access_token": service.service_token(rt, client_id, audience),
        "token_type": "Bearer",
        "expires_in": rt.settings.access_ttl,
        "scope": "niroo.internal",
    }


async def _user_grant(
    rt: Runtime, session: AsyncSession, form: dict[str, str], client_id: str, secret: str | None
) -> dict[str, Any]:
    if client_id != rt.settings.web_client_id or not _secret_ok(
        rt.settings.web_client_secret.get_secret_value(), secret
    ):
        raise OAuthError("invalid_client", "unknown client or bad secret", 401)
    match form.get("grant_type"):
        case "authorization_code":
            return await service.exchange_code(
                rt,
                session,
                client_id,
                form.get("code", ""),
                form.get("redirect_uri", ""),
                form.get("code_verifier", ""),
            )
        case "refresh_token":
            return await service.refresh(rt, session, client_id, form.get("refresh_token", ""))
        case "urn:niroo:params:oauth:grant-type:mini-app":
            return await service.mini_app_tokens(rt, session, client_id, form.get("init_data", ""))
        case grant:
            raise OAuthError("unsupported_grant_type", f"grant {grant} is not supported")


@router.post("/oauth/token", tags=["oidc"])
async def token(
    request: Request, session: Db, authorization: Annotated[str | None, Header()] = None
) -> JSONResponse:
    rt = runtime_of(request)
    form = {k: str(v) for k, v in (await request.form()).items()}
    client_id, secret = _client(form, authorization)
    if form.get("grant_type") == "client_credentials":
        body = _service_grant(rt, form, client_id, secret)
    else:
        body = await _user_grant(rt, session, form, client_id, secret)
    return JSONResponse(body, headers={"Cache-Control": "no-store", "Pragma": "no-cache"})


@router.post("/oauth/revoke", tags=["oidc"], status_code=200)
async def revoke_token(request: Request, session: Db) -> dict[str, bool]:
    form = await request.form()
    await service.revoke(session, str(form.get("token", "")))
    return {"revoked": True}


async def current_user(request: Request, session: Db) -> User:
    token = bearer_token(request)
    if token is None:
        raise Problem(401, "unauthenticated")
    rt = runtime_of(request)
    claims = await rt.verifier.verify(token, audience=rt.settings.audience)
    user = await session.get(User, str(claims["sub"]))
    if user is None or user.status != "active":
        raise Problem(401, "invalid-token")
    return user


Me = Annotated[User, Depends(current_user)]


class UserOut(BaseModel):
    sub: str
    name: str
    phone_number: str
    phone_number_verified: bool = True
    locale: str


def user_out(user: User) -> UserOut:
    return UserOut(sub=user.id, name=user.name, phone_number=user.phone_e164, locale=user.locale)


@router.get("/oauth/userinfo", tags=["oidc"])
async def userinfo(user: Me) -> UserOut:
    return user_out(user)


class ProfileIn(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    locale: Literal["en", "fa"] | None = None


@router.patch("/v1/me", tags=["account"])
async def update_me(body: ProfileIn, user: Me) -> UserOut:
    if body.name is not None:
        user.name = body.name.strip()
    if body.locale is not None:
        user.locale = body.locale
    return user_out(user)


class MiniAppIn(BaseModel):
    init_data: str = Field(min_length=10, max_length=8192)


@router.post("/v1/messenger-accounts", tags=["account"], status_code=201)
async def link_messenger(
    body: MiniAppIn, request: Request, session: Db, user: Me
) -> dict[str, str]:
    platform = await service.link_mini_app(runtime_of(request), session, user, body.init_data)
    return {"platform": platform, "status": "linked"}


class FlowOut(BaseModel):
    id: str
    status: str
    locale: str
    phone: str | None = None
    messengers: list[str]
    sms: bool


@router.get("/v1/flows/{flow_id}", tags=["login"])
async def get_flow(flow_id: str, request: Request, session: Db) -> dict[str, Any]:
    rt = runtime_of(request)
    flow = await service.load_flow(session, flow_id)
    status = await service.flow_status(rt, session, flow)
    messengers = [
        p
        for p, bot in (("telegram", rt.settings.telegram_bot), ("bale", rt.settings.bale_bot))
        if bot
    ]
    return {
        **FlowOut(
            id=flow.id,
            status=flow.status,
            locale=flow.locale,
            phone=flow.phone_e164,
            messengers=messengers,
            sms=rt.sms is not None or (rt.settings.dev_codes and rt.settings.env == "dev"),
        ).model_dump(),
        **status,
    }


class CodeIn(BaseModel):
    phone: str = Field(min_length=8, max_length=20)


@router.post("/v1/flows/{flow_id}/code", tags=["login"])
async def send_code(flow_id: str, body: CodeIn, request: Request, session: Db) -> dict[str, Any]:
    rt = runtime_of(request)
    flow = await service.load_flow(session, flow_id, lock=True)
    return await service.send_code(rt, session, flow, body.phone, client_ip(request))


class VerifyIn(BaseModel):
    code: str = Field(pattern=r"^\s*[0-9۰-۹٠-٩]{6}\s*$")
    name: str | None = Field(default=None, max_length=120)


@router.post("/v1/flows/{flow_id}/verify", tags=["login"])
async def verify(flow_id: str, body: VerifyIn, request: Request, session: Db) -> JSONResponse:
    rt = runtime_of(request)
    flow = await service.load_flow(session, flow_id, lock=True)
    code = to_ascii_digits(body.code.strip())
    redirect = await service.verify_code(rt, session, flow, code, body.name)
    return JSONResponse({"redirect": redirect})


class MessengerIn(BaseModel):
    platform: Literal["telegram", "bale"]


@router.post("/v1/flows/{flow_id}/messenger", tags=["login"])
async def messenger(
    flow_id: str, body: MessengerIn, request: Request, session: Db
) -> dict[str, Any]:
    rt = runtime_of(request)
    flow = await service.load_flow(session, flow_id, lock=True)
    return await service.start_messenger(rt, session, flow, body.platform)


Chat = Annotated[Principal, Depends(require_service("niroo-chat"))]


class ContactIn(BaseModel):
    phone: str = Field(min_length=8, max_length=20)
    platform: Literal["telegram", "bale"]
    chat_ref: str = Field(min_length=1, max_length=64)
    name: str | None = Field(default=None, max_length=120)


@internal.post("/messenger-logins/{nonce}")
async def messenger_login(
    nonce: str, body: ContactIn, request: Request, session: Db, _: Chat
) -> dict[str, Any]:
    return await service.confirm_messenger(
        runtime_of(request),
        session,
        nonce,
        phone=body.phone,
        platform=body.platform,
        chat_ref=body.chat_ref,
        name=body.name,
    )
