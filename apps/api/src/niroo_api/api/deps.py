from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Annotated, Any

from fastapi import Depends, Request
from sqlalchemy import select

from niroo_api.db import SYSTEM_TENANT, tenant_session
from niroo_api.models import Business, BusinessMember
from niroo_api.runtime import Runtime
from niroo_api.services.context import Actor, Ctx
from niroo_common.kv import hit_rate_limit
from niroo_common.problems import Problem
from niroo_common.security import (
    ActorType,
    Principal,
    bearer_token,
    current_principal,
    internal_principal,
    require_scope,
)
from niroo_domain.autonomy import MemberRole

PUBLIC_LIMIT = 30
READ_LIMIT = 300
VIEWER_WRITES = frozenset({"patch_notifications"})
WRITE_LIMIT = 60


def runtime(request: Request) -> Runtime:
    rt: Runtime = request.app.state.runtime
    return rt


async def _rate_limit(request: Request, key: str, limit: int) -> None:
    limited, remaining, reset = await hit_rate_limit(runtime(request).kv, key, limit)
    request.state.ratelimit = (limit, remaining, reset)
    if limited:
        raise Problem(429, "rate-limited", retry_after=reset)


def _actor(principal: Principal, request: Request) -> Actor:
    kind = (
        "agent" if principal.actor is ActorType.AGENT else "user" if principal.human else "service"
    )
    return Actor(kind, principal.sub, principal.name or "", bearer_token(request))


def business_ctx(scope: str) -> Callable[..., AsyncIterator[Ctx]]:
    async def dependency(
        request: Request, principal: Annotated[Principal, Depends(require_scope(scope))]
    ) -> AsyncIterator[Ctx]:
        if not principal.org_id:
            raise Problem(422, "validation-error", "X-Resana-Org header (biz_…) is required")
        write = request.method not in {"GET", "HEAD"}
        await _rate_limit(
            request,
            f"api:{principal.sub}:{'w' if write else 'r'}",
            WRITE_LIMIT if write else READ_LIMIT,
        )
        rt = runtime(request)
        async with tenant_session(rt.sessionmaker, principal.org_id) as session:
            business = await session.get(Business, principal.org_id)
            if business is None:
                raise Problem(404, "not-found", "business not found")
            member = await session.scalar(
                select(BusinessMember).where(
                    BusinessMember.business_id == business.id,
                    BusinessMember.resana_user_id == principal.sub,
                    BusinessMember.status == "active",
                )
            )
            if member is None:
                raise Problem(403, "forbidden", "you are not a member of this business")
            route = request.scope.get("route")
            if (
                write
                and member.role == MemberRole.VIEWER
                and getattr(route, "name", "") not in VIEWER_WRITES
            ):
                raise Problem(
                    403, "forbidden", "Read-only colleagues can look but not change anything."
                )
            ctx = Ctx(
                session=session,
                rt=rt,
                actor=_actor(principal, request),
                business=business,
                member=member,
            )
            if write and business.status == "suspended":
                raise Problem(403, "business-suspended")
            if (
                principal.human
                and principal.phone_asserted
                and member.role == MemberRole.OWNER
                and business.owner_user_id == principal.sub
                and business.verified_phone != principal.phone_verified
            ):
                await session.refresh(business, with_for_update=True)
                if (
                    business.owner_user_id == principal.sub
                    and business.verified_phone != principal.phone_verified
                ):
                    business.verified_phone = principal.phone_verified
                    business.version += 1
            yield ctx

    return dependency


async def user_ctx(
    request: Request, principal: Annotated[Principal, Depends(current_principal)]
) -> AsyncIterator[tuple[Ctx, Principal]]:
    write = request.method not in {"GET", "HEAD"}
    await _rate_limit(
        request,
        f"api:{principal.sub}:{'uw' if write else 'ur'}",
        WRITE_LIMIT if write else READ_LIMIT,
    )
    rt = runtime(request)
    async with tenant_session(rt.sessionmaker, SYSTEM_TENANT) as session:
        yield Ctx(session=session, rt=rt, actor=_actor(principal, request)), principal


async def public_ctx(request: Request) -> AsyncIterator[Ctx]:
    rt = runtime(request)
    async with tenant_session(rt.sessionmaker, SYSTEM_TENANT) as session:
        yield Ctx(session=session, rt=rt, actor=Actor("candidate", "public", "Candidate"))


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    return forwarded.split(",")[0].strip() or (request.client.host if request.client else "unknown")


async def public_limit(request: Request) -> None:
    await _rate_limit(request, f"pub:{client_ip(request)}", PUBLIC_LIMIT)


async def internal_ctx(
    request: Request, principal: Annotated[Principal, Depends(internal_principal)]
) -> AsyncIterator[Ctx]:
    rt = runtime(request)
    tenant = request.headers.get("x-niroo-business") or SYSTEM_TENANT
    acting_user = request.headers.get("x-niroo-acting-user")
    async with tenant_session(rt.sessionmaker, tenant) as session:
        business = await session.get(Business, tenant) if tenant != SYSTEM_TENANT else None
        member = None
        if acting_user and principal.client_id == "niroo-chat" and business is not None:
            member = await session.scalar(
                select(BusinessMember).where(
                    BusinessMember.business_id == business.id,
                    BusinessMember.resana_user_id == acting_user,
                    BusinessMember.status == "active",
                )
            )
            if member is None:
                raise Problem(403, "forbidden", "acting user is not a member")
            actor = Actor("user", acting_user, member.display_name)
        else:
            actor = Actor(
                "agent" if principal.actor is ActorType.AGENT else "service",
                principal.client_id or principal.sub,
                principal.client_id or "",
            )
        yield Ctx(session=session, rt=rt, actor=actor, business=business, member=member)


def ops_scope(request: Request) -> str:
    return runtime(request).settings.ops_scope


async def ops_principal(
    principal: Annotated[Principal, Depends(current_principal)], request: Request
) -> Principal:
    if not principal.has(ops_scope(request)):
        raise Problem(403, "insufficient-scope", required_scope=ops_scope(request))
    return principal


def biz(scope: str) -> Any:
    return Depends(business_ctx(scope), scope="function")


UserCtx = Annotated[tuple[Ctx, Principal], Depends(user_ctx, scope="function")]
PublicCtx = Annotated[Ctx, Depends(public_ctx, scope="function")]
InternalCtx = Annotated[Ctx, Depends(internal_ctx, scope="function")]
Check = Callable[..., Awaitable[None]]
