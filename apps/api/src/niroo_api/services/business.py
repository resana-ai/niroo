import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select, update

from niroo_api import schemas
from niroo_api.db import SYSTEM_TENANT, set_tenant, tenant_session
from niroo_api.models import (
    AutonomySetting,
    Availability,
    Business,
    BusinessMember,
    ChannelLink,
    HireProject,
    LinkToken,
    OwnChannel,
    ProjectCredit,
    StaffingPlan,
)
from niroo_api.services.context import Ctx, check_if_match, get_or_404
from niroo_common.ids import new_id, secret_token
from niroo_common.platform import PlatformError, PlatformUnavailable
from niroo_common.problems import Problem
from niroo_common.security import Principal
from niroo_domain import plans
from niroo_domain.autonomy import MemberRole

VIEWER_LIMIT = 5


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def business_out(b: Business) -> schemas.BusinessOut:
    return schemas.BusinessOut.model_validate(b).model_copy(
        update={"plan": b.current_plan(datetime.now(UTC))}
    )


async def _org_taken(ctx: Ctx, org_id: str) -> str | None:
    """The business already linked to that Resana company, if any (across all businesses)."""
    async with tenant_session(ctx.rt.sessionmaker, SYSTEM_TENANT) as session:
        taken: str | None = await session.scalar(
            select(Business.id).where(Business.resana_org_id == org_id)
        )
    return taken


async def _first_link(ctx: Ctx, principal: Principal) -> str | None:
    """On the Resana stack a new business is the Resana company its owner signed in with: the
    one named in X-Resana-Org, or the only one on the owner's Core token."""
    if not ctx.rt.settings.resana or not principal.orgs:
        return None
    if principal.org_id in principal.orgs:
        chosen = principal.org_id
    elif len(principal.orgs) == 1:
        chosen = principal.orgs[0]
    else:
        return None
    return None if chosen is None or await _org_taken(ctx, chosen) else chosen


async def link_resana_org(ctx: Ctx, principal: Principal, org_id: str) -> Business:
    """The owner links the business to a Resana company they belong to, so Resana's agents
    and the browser companion act on it for that company."""
    ctx.require_owner()
    if not ctx.rt.settings.resana:
        raise Problem(409, "conflict", "Only Niroo on the Resana stack links to a Resana company.")
    if org_id not in principal.orgs:
        raise Problem(403, "forbidden", "Sign in with Resana as a member of that company first.")
    taken = await _org_taken(ctx, org_id)
    if taken and taken != ctx.biz.id:
        raise Problem(409, "conflict", "Another Niroo business is linked to that company.")
    ctx.biz.resana_org_id = org_id
    ctx.biz.version += 1
    await ctx.log("resana_linked", "Linked to the Resana company")
    return ctx.biz


async def me(ctx: Ctx, principal: Principal) -> schemas.MeOut:
    await set_tenant(ctx.session, SYSTEM_TENANT)
    rows = (
        await ctx.session.execute(
            select(BusinessMember, Business)
            .join(Business, Business.id == BusinessMember.business_id)
            .where(
                BusinessMember.resana_user_id == principal.sub, BusinessMember.status == "active"
            )
            .order_by(Business.created_at)
        )
    ).all()
    # Only the assigned owner sees a budget badge. Do not expose payroll through /me.
    owners = [
        b.id
        for m, b in rows
        if principal.human and m.role == "owner" and b.owner_user_id == principal.sub
    ]
    pending: dict[str, int] = {}
    if owners:
        counts = await ctx.session.execute(
            select(StaffingPlan.tenant_id, func.count(StaffingPlan.id))
            .where(StaffingPlan.tenant_id.in_(owners), StaffingPlan.status == "pending")
            .group_by(StaffingPlan.tenant_id)
        )
        pending = {tenant: count for tenant, count in counts}
    return schemas.MeOut(
        user=schemas.UserOut(
            id=principal.sub, name=principal.name, phone_verified=principal.phone_verified
        ),
        businesses=[
            schemas.Membership(
                business_id=b.id,
                name=b.name,
                role=m.role,
                powers=m.powers,
                plan=b.current_plan(ctx.now),
                pending_budgets=pending.get(b.id, 0),
            )
            for m, b in rows
        ],
    )


async def create(ctx: Ctx, principal: Principal, body: schemas.BusinessCreate) -> Business:
    business_id = new_id("biz")
    await set_tenant(ctx.session, business_id)
    business = Business(
        id=business_id,
        tenant_id=business_id,
        owner_user_id=principal.sub,
        owner_name=principal.name or "",
        name=body.name.strip(),
        city=body.city.strip(),
        area=body.area,
        address=body.address,
        industry=body.industry,
        size=body.size,
        tone=body.tone,
        verified_phone=principal.phone_verified,
        resana_org_id=await _first_link(ctx, principal),
    )
    ctx.session.add(business)
    await ctx.session.flush()
    ctx.session.add(
        BusinessMember(
            id=new_id("mem"),
            tenant_id=business_id,
            business_id=business_id,
            resana_user_id=principal.sub,
            display_name=principal.name or "",
            role=MemberRole.OWNER.value,
            powers=["project", "publish", "message", "decide"],
        )
    )
    ctx.session.add(AutonomySetting(business_id=business_id, tenant_id=business_id))
    ctx.session.add(Availability(business_id=business_id, tenant_id=business_id))
    ctx.session.add(
        ProjectCredit(
            id=new_id("crd"),
            tenant_id=business_id,
            business_id=business_id,
            kind="free",
            status="available",
        )
    )
    ctx.business = business
    await ctx.session.flush()
    await ctx.log("business_created", f"Business “{business.name}” created")
    return business


async def patch(ctx: Ctx, body: schemas.BusinessPatch, if_match: str | None) -> Business:
    ctx.require_owner()
    business = ctx.biz
    check_if_match(if_match, business.version)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(business, field, value)
    business.version += 1
    return business


async def members(ctx: Ctx) -> list[schemas.MemberOut]:
    rows = (
        await ctx.session.scalars(
            select(BusinessMember)
            .where(BusinessMember.business_id == ctx.tenant, BusinessMember.status != "removed")
            .order_by(BusinessMember.created_at)
        )
    ).all()
    return [schemas.MemberOut.model_validate(m) for m in rows]


async def invite(ctx: Ctx, body: schemas.MemberInvite) -> schemas.MemberInviteOut:
    ctx.require_owner()
    await ctx.lock_allowance()
    await ctx.session.refresh(ctx.biz, ["plan", "plus_until"])
    current = [m for m in await members(ctx) if m.role == body.role]
    if body.role == "viewer":
        if len(current) >= VIEWER_LIMIT:
            raise Problem(
                409,
                "invalid-state-transition",
                f"You can have up to {VIEWER_LIMIT} read-only colleagues",
            )
    else:
        if ctx.biz.current_plan(ctx.now) != "plus":
            raise Problem(
                402,
                "project-credit-required",
                "Approvers come with the “Niroo Plus” plan.",
                product="plus",
            )
        if len(current) >= plans.quota("plus").delegates:
            raise Problem(409, "invalid-state-transition", "You can have up to 3 delegates")
    token = secret_token()
    member = BusinessMember(
        id=new_id("mem"),
        tenant_id=ctx.tenant,
        business_id=ctx.tenant,
        display_name=body.display_name,
        role=body.role,
        powers=list(dict.fromkeys(body.powers)),
        status="invited",
        invite_token_hash=_hash(token),
        invite_expires_at=ctx.now + timedelta(days=7),
    )
    ctx.session.add(member)
    await ctx.session.flush()
    who = "Read-only colleague" if body.role == "viewer" else "Delegate"
    await ctx.log("member_invited", f"{who} invited: {body.display_name}")
    return schemas.MemberInviteOut(
        member=schemas.MemberOut.model_validate(member),
        invite_url=f"{ctx.rt.settings.web_url}/invite/{token}",
        expires_at=member.invite_expires_at or ctx.now,
    )


async def _invitation(ctx: Ctx, token: str) -> BusinessMember:
    await set_tenant(ctx.session, SYSTEM_TENANT)
    member = await ctx.session.scalar(
        select(BusinessMember).where(BusinessMember.invite_token_hash == _hash(token))
    )
    if (
        member is None
        or member.status != "invited"
        or (member.invite_expires_at and member.invite_expires_at < ctx.now)
    ):
        raise Problem(
            410, "candidate-link-expired", "This invite link has expired or was already used."
        )
    await set_tenant(ctx.session, member.business_id)
    return member


async def _already_member(ctx: Ctx, business_id: str, user_id: str) -> bool:
    found = await ctx.session.scalar(
        select(BusinessMember.id).where(
            BusinessMember.business_id == business_id,
            BusinessMember.resana_user_id == user_id,
            BusinessMember.status != "removed",
        )
    )
    return found is not None


async def invitation(ctx: Ctx, principal: Principal, token: str) -> schemas.InvitationOut:
    member = await _invitation(ctx, token)
    biz = await get_or_404(ctx.session, Business, member.business_id, label="business")
    return schemas.InvitationOut(
        business_id=biz.id,
        business_name=biz.name,
        city=biz.city,
        owner_name=biz.owner_name,
        display_name=member.display_name,
        role=member.role,
        powers=list(member.powers),
        expires_at=member.invite_expires_at,
        already_member=await _already_member(ctx, biz.id, principal.sub),
    )


async def accept_invite(ctx: Ctx, principal: Principal, token: str) -> BusinessMember:
    member = await _invitation(ctx, token)
    if await _already_member(ctx, member.business_id, principal.sub):
        raise Problem(
            409, "invalid-state-transition", "You're already part of this business on Niroo."
        )
    member.resana_user_id = principal.sub
    member.display_name = member.display_name or principal.name or ""
    member.status = "active"
    member.invite_token_hash = None
    member.agents_delegation_id = new_id("dlg")
    return member


async def _release_assignments(ctx: Ctx, member: BusinessMember) -> None:
    # Lock the membership before the projects, in the same order as set_manager.
    await ctx.session.flush()
    await ctx.session.execute(
        update(HireProject)
        .where(
            HireProject.tenant_id == ctx.tenant,
            HireProject.business_id == ctx.tenant,
            HireProject.manager_member_id == member.id,
        )
        .values(manager_member_id=None, version=HireProject.version + 1)
    )


async def update_member(ctx: Ctx, member_id: str, powers: list[str]) -> BusinessMember:
    ctx.require_owner()
    member = await get_or_404(ctx.session, BusinessMember, member_id, label="member")
    if member.role == "owner":
        raise Problem(409, "invalid-state-transition", "owner powers can't change")
    if member.role == MemberRole.VIEWER and powers:
        raise Problem(
            409, "invalid-state-transition", "read-only members can't have approval powers"
        )
    member.powers = list(dict.fromkeys(powers))
    if "project" not in member.powers:
        await _release_assignments(ctx, member)
    await ctx.log("member_updated", f"{member.display_name}'s permissions changed")
    return member


async def remove_member(ctx: Ctx, member_id: str) -> None:
    ctx.require_owner()
    member = await get_or_404(ctx.session, BusinessMember, member_id, label="member")
    if member.role == "owner":
        raise Problem(409, "invalid-state-transition", "the owner can't be removed")
    member.status = "removed"
    member.powers = []
    member.agents_delegation_id = None
    await _release_assignments(ctx, member)
    who = "Read-only colleague" if member.role == MemberRole.VIEWER else "Delegate"
    await ctx.log("member_removed", f"{who} {member.display_name} removed and their access revoked")


async def link_token(ctx: Ctx, principal: Principal) -> schemas.LinkTokenOut:
    await set_tenant(ctx.session, SYSTEM_TENANT)
    token = secret_token(12)
    expires = ctx.now + timedelta(minutes=30)
    ctx.session.add(
        LinkToken(
            token_hash=_hash(token),
            resana_user_id=principal.sub,
            display_name=principal.name or "",
            expires_at=expires,
        )
    )
    settings = ctx.rt.settings
    return schemas.LinkTokenOut(
        token=token,
        bale_url=f"https://ble.ir/{settings.bale_bot}?start=link_{token}",
        telegram_url=f"https://t.me/{settings.telegram_bot}?start=link_{token}",
        expires_at=expires,
    )


async def claim_link(ctx: Ctx, token: str, platform: str, chat_ref: str) -> ChannelLink:
    await set_tenant(ctx.session, SYSTEM_TENANT)
    row = await ctx.session.get(LinkToken, _hash(token))
    if row is None or row.used_at is not None or row.expires_at < ctx.now:
        raise Problem(410, "candidate-link-expired", "This connection link has expired.")
    row.used_at = ctx.now
    return await link_chat(ctx, row.resana_user_id, row.display_name, platform, chat_ref)


async def link_chat(
    ctx: Ctx, user_id: str, display_name: str, platform: str, chat_ref: str
) -> ChannelLink:
    await set_tenant(ctx.session, SYSTEM_TENANT)
    existing = await ctx.session.scalar(
        select(ChannelLink).where(
            ChannelLink.platform == platform, ChannelLink.chat_ref == chat_ref
        )
    )
    if existing is not None:
        existing.resana_user_id = user_id
        existing.display_name = display_name or existing.display_name
        return existing
    link = ChannelLink(
        id=new_id("lnk"),
        resana_user_id=user_id,
        display_name=display_name,
        platform=platform,
        chat_ref=chat_ref,
    )
    ctx.session.add(link)
    await ctx.session.flush()
    return link


async def channels(ctx: Ctx) -> list[schemas.ChannelOut]:
    rows = (
        await ctx.session.scalars(
            select(OwnChannel).where(
                OwnChannel.business_id == ctx.tenant, OwnChannel.status != "removed"
            )
        )
    ).all()
    return [schemas.ChannelOut.model_validate(c) for c in rows]


async def _verify_channel(ctx: Ctx, platform: str, handle: str) -> dict[str, Any]:
    if ctx.rt.settings.resana:
        return await _hub_channel(ctx, platform, handle)
    verified: dict[str, Any] = await ctx.rt.chat.call(
        "POST",
        "/internal/v1/channels/verify",
        json={"platform": platform, "handle": handle},
        headers={"X-Niroo-Business": ctx.tenant},
        timeout=20,
    )
    return verified


async def _hub_channel(ctx: Ctx, platform: str, handle: str) -> dict[str, Any]:
    """On the Resana stack the business's bot is the one it connected in Core's integrations
    hub; Niroo posts through it, so the channel only needs that bot to be connected."""
    if platform not in await ctx.rt.platform.hub_providers(ctx.biz.resana_org_id or ctx.tenant):
        raise Problem(
            422,
            "channel-bot-not-connected",
            f"Connect your {platform.capitalize()} bot in Resana's Integrations first, "
            "make it an admin of the channel, then try again.",
        )
    return {"bot_is_admin": True, "connection_id": f"hub:{platform}", "title": handle}


async def connect_channel(ctx: Ctx, body: schemas.ChannelCreate) -> OwnChannel:
    ctx.require_owner()
    handle = body.handle.strip().lstrip("@").strip()
    if not handle:
        raise Problem(422, "validation-error", "Enter a channel handle")
    try:
        result = await _verify_channel(ctx, body.platform, handle)
    except PlatformUnavailable as exc:
        raise Problem(503, "channel-unavailable") from exc
    except PlatformError as exc:
        if exc.status >= 500:
            raise Problem(503, "channel-unavailable") from exc
        raise Problem(
            422,
            "channel-bot-not-admin",
            "Make the Niroo bot an admin of the channel and try again.",
        ) from exc
    if not result.get("bot_is_admin"):
        raise Problem(
            422,
            "channel-bot-not-admin",
            "Make the Niroo bot an admin of the channel and allow it to post.",
        )
    existing = await ctx.session.scalar(
        select(OwnChannel).where(
            OwnChannel.business_id == ctx.tenant,
            OwnChannel.platform == body.platform,
            OwnChannel.handle == handle,
        )
    )
    channel = existing or OwnChannel(
        id=new_id("ch"), tenant_id=ctx.tenant, business_id=ctx.tenant, platform=body.platform
    )
    channel.handle = handle
    # A verified provider title may include an @ sign in addition to the full handle.
    title = body.title.strip() or str(result.get("title") or "").strip()
    channel.title = title if title and len(title) <= 120 and "\x00" not in title else handle
    connection = result.get("connection_id")
    if connection is not None and (
        not isinstance(connection, str) or len(connection) > 64 or "\x00" in connection
    ):
        raise Problem(503, "channel-unavailable")
    channel.connection_id = connection
    channel.bot_is_admin = True
    channel.status = "active"
    channel.verified_at = ctx.now
    if existing is None:
        ctx.session.add(channel)
    await ctx.session.flush()
    await ctx.log(
        "channel_connected", f"{body.platform.capitalize()} channel “{channel.title}” connected"
    )
    return channel


async def disconnect_channel(ctx: Ctx, channel_id: str) -> None:
    ctx.require_owner()
    channel = await get_or_404(ctx.session, OwnChannel, channel_id, label="channel")
    channel.status = "removed"
    await ctx.log("channel_removed", f"Channel “{channel.title}” disconnected")
