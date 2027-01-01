import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Annotated, Any

import httpx
import jwt
from fastapi import Depends, Header, Request

from niroo_common.problems import Problem

HOOK_TOKEN_TYPE = "resana-hook+jwt"  # noqa: S105
# The principal the MCP server verified, on a request it makes to a route of this same process.
# It lives in the ASGI scope, which nothing outside the process can write.
CARRIED = "niroo.principal"


class ActorType(StrEnum):
    USER = "user"
    AGENT = "agent"
    SERVICE = "service"


@dataclass(frozen=True, slots=True)
class Principal:
    sub: str
    actor: ActorType
    scopes: frozenset[str] = field(default_factory=frozenset)
    client_id: str | None = None
    org_id: str | None = None
    name: str | None = None
    phone: str | None = None
    phone_verified: bool = False
    # a token Resana Core signed: the companies it was issued for, the product it is for and,
    # when an agent acts for the person (Copilot, the browser companion), that agent
    orgs: tuple[str, ...] = ()
    product: str | None = None
    agent: str | None = None
    phone_asserted: bool = False

    @property
    def human(self) -> bool:
        return self.actor is ActorType.USER

    def has(self, scope: str) -> bool:
        return scope in self.scopes


class TokenVerifier:
    def __init__(
        self,
        *,
        jwks_url: str,
        issuer: str,
        http: httpx.AsyncClient | None = None,
        static_keys: dict[str, Any] | None = None,
        ttl: float = 300.0,
    ) -> None:
        self.jwks_url = jwks_url
        self.issuer = issuer.rstrip("/")
        self._http = http
        self._keys: dict[str, Any] = dict(static_keys or {})
        self._static = static_keys is not None
        self._fetched = 0.0
        self._ttl = ttl

    async def _refresh(self) -> None:
        client = self._http or httpx.AsyncClient(timeout=5)
        try:
            response = await client.get(self.jwks_url)
            response.raise_for_status()
            keys = response.json().get("keys", [])
        finally:
            if self._http is None:
                await client.aclose()
        self._keys = {k["kid"]: jwt.PyJWK(k).key for k in keys if "kid" in k}
        self._fetched = time.monotonic()

    async def _key(self, kid: str) -> Any:
        if not self._static and (
            kid not in self._keys or time.monotonic() - self._fetched > self._ttl
        ):
            try:
                await self._refresh()
            except httpx.HTTPError as exc:
                if kid not in self._keys:
                    raise Problem(503, "upstream-unavailable", "identity keys unavailable") from exc
        if kid not in self._keys:
            raise Problem(401, "invalid-token", "unknown signing key")
        return self._keys[kid]

    async def verify(
        self, token: str, *, audience: str | list[str], typ: str | None = None
    ) -> dict[str, Any]:
        try:
            header = jwt.get_unverified_header(token)
            given = str(header.get("typ", "")).lower()
            if (typ and given != typ) or (not typ and given == HOOK_TOKEN_TYPE):
                raise Problem(401, "invalid-token", "this token is for something else")
            key = await self._key(str(header.get("kid", "")))
            claims: dict[str, Any] = jwt.decode(
                token,
                key,
                algorithms=["RS256", "ES256"],
                audience=audience,
                issuer=self.issuer,
                options={"require": ["exp", "iat", "sub"]},
            )
        except jwt.PyJWTError as exc:
            raise Problem(401, "invalid-token", "invalid or expired token") from exc
        return claims


def principal_from_claims(claims: dict[str, Any], org_id: str | None = None) -> Principal:
    """Niroo's identity names the actor ``resana:actor``; Resana Core names it
    ``resana_actor`` and puts an agent acting for a person in ``act``."""
    bound = claims.get("org_id")
    if bound and org_id and org_id != bound:
        raise Problem(403, "forbidden", "Token belongs to a different organization.")
    org_id = org_id or bound
    raw_act = claims.get("act")
    act: dict[str, Any] = raw_act if isinstance(raw_act, dict) else {}
    agent = claims.get("agent_id") or act.get("agent") or act.get("sub")
    actor_raw = claims.get("resana:actor") or claims.get("resana_actor") or "user"
    try:
        actor = ActorType(actor_raw)
    except ValueError:
        actor = ActorType.SERVICE
    if agent and actor is ActorType.USER:
        actor = ActorType.AGENT
    scope = claims.get("scope", "")
    scopes = frozenset(scope.split() if isinstance(scope, str) else scope)
    orgs = claims.get("orgs") or []
    client_id = claims.get("azp") or claims.get("client_id")
    verified = claims.get("phone_number_verified")
    phone_asserted = (
        actor is ActorType.USER
        and client_id == "niroo-web"
        and "phone" in scopes
        and isinstance(verified, bool)
    )
    standalone = claims.get("resana:actor") == "user" and "resana_actor" not in claims
    phone_verified = actor is ActorType.USER and verified is True and (standalone or phone_asserted)
    return Principal(
        sub=str(claims["sub"]),
        actor=actor,
        scopes=scopes,
        client_id=client_id,
        org_id=org_id,
        name=claims.get("name"),
        phone=claims.get("phone_number"),
        phone_verified=phone_verified,
        phone_asserted=phone_asserted,
        orgs=tuple(
            str(o.get("id") if isinstance(o, dict) else o)
            for o in (orgs if isinstance(orgs, list) else [])
        ),
        product=str(claims["product"]) if claims.get("product") else None,
        agent=str(agent) if agent else None,
    )


def bearer_token(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() == "bearer" and token:
        return token.strip()
    return None


def _verifier(request: Request) -> TokenVerifier:
    verifier: TokenVerifier = request.app.state.verifier
    return verifier


async def current_principal(
    request: Request,
    x_resana_org: Annotated[str | None, Header(description="Active business (biz_…)")] = None,
) -> Principal:
    carried = request.scope.get(CARRIED)
    if isinstance(carried, Principal):
        return carried
    token = bearer_token(request)
    if token is None:
        raise Problem(401, "unauthenticated")
    audience: str = request.app.state.audience
    claims = await _verifier(request).verify(token, audience=audience)
    return principal_from_claims(claims, x_resana_org)


async def optional_principal(request: Request) -> Principal | None:
    token = bearer_token(request)
    if token is None:
        return None
    claims = await _verifier(request).verify(token, audience=request.app.state.audience)
    return principal_from_claims(claims, request.headers.get("x-resana-org"))


def require_scope(scope: str) -> Callable[..., Awaitable[Principal]]:
    async def dependency(principal: Annotated[Principal, Depends(current_principal)]) -> Principal:
        if not principal.has(scope):
            raise Problem(403, "insufficient-scope", required_scope=scope)
        return principal

    return dependency


async def internal_principal(request: Request) -> Principal:
    token = bearer_token(request)
    if token is None:
        raise Problem(401, "unauthenticated")
    claims = await _verifier(request).verify(token, audience=request.app.state.internal_audience)
    principal = principal_from_claims(claims)
    if principal.actor is ActorType.USER:
        raise Problem(403, "forbidden", "internal API is for Niroo services only")
    return principal


def require_service(*clients: str) -> Callable[..., Awaitable[Principal]]:
    allowed = frozenset(clients)

    async def dependency(principal: Annotated[Principal, Depends(internal_principal)]) -> Principal:
        if allowed and principal.client_id not in allowed:
            raise Problem(
                403, "forbidden", f"client {principal.client_id} may not call this endpoint"
            )
        return principal

    return dependency
