from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from niroo_api.models import (
    ActivityItem,
    Business,
    BusinessMember,
    DailyCounter,
    OutboxEvent,
    WebhookEvent,
)
from niroo_api.runtime import Runtime
from niroo_common import contracts
from niroo_common.events import CloudEvent
from niroo_common.ids import new_id
from niroo_common.problems import Problem
from niroo_domain.autonomy import MemberRole, Power, has_power

SOURCE = "//niroo.resana.ai/api"


@dataclass(frozen=True, slots=True)
class Actor:
    kind: str
    id: str
    name: str = ""
    token: str | None = None

    @property
    def human(self) -> bool:
        return self.kind == "user"

    @property
    def ledger_kind(self) -> str:
        return {
            "user": "owner",
            "agent": "agent",
            "service": "system",
            "candidate": "system",
            "system": "system",
        }.get(self.kind, "system")


SYSTEM = Actor("system", "system", "System")


@dataclass
class Ctx:
    session: AsyncSession
    rt: Runtime
    actor: Actor
    business: Business | None = None
    member: BusinessMember | None = None
    now: datetime = field(default_factory=lambda: datetime.now(UTC))
    events: list[CloudEvent] = field(default_factory=list)

    async def lock_allowance(self) -> None:
        await self.session.execute(
            select(
                func.pg_advisory_xact_lock(
                    func.hashtextextended("niroo:allowance:" + self.tenant, 0)
                )
            )
        )

    @property
    def tenant(self) -> str:
        if self.business is None:
            raise Problem(422, "validation-error", "X-Resana-Org is required")
        return self.business.id

    @property
    def biz(self) -> Business:
        if self.business is None:
            raise Problem(422, "validation-error", "X-Resana-Org is required")
        return self.business

    @property
    def role(self) -> MemberRole:
        if self.member is None:
            return (
                MemberRole.OWNER
                if self.actor.kind in {"agent", "service", "system"}
                else MemberRole.VIEWER
            )
        return MemberRole(self.member.role)

    def require_role(self, *roles: MemberRole) -> None:
        if self.role not in roles:
            raise Problem(403, "forbidden", "your role can't do this")

    def require_power(self, power: Power | None) -> None:
        if self.member is None and self.actor.kind != "user":
            return
        powers = frozenset(Power(p) for p in (self.member.powers if self.member else []))
        if self.role is MemberRole.VIEWER:
            raise Problem(403, "forbidden", "read-only member")
        if not has_power(self.role, powers, power):
            raise Problem(
                403, "delegate-power-missing", required_power=power.value if power else None
            )

    def require_owner(self) -> None:
        if self.actor.kind == "user" and self.role is not MemberRole.OWNER:
            raise Problem(403, "forbidden", "only the business owner")

    def require_writable(self) -> None:
        if self.business is not None and self.business.status == "suspended":
            raise Problem(403, "business-suspended")

    def emit(
        self, event_type: str, subject: str, data: dict[str, Any], *, key: str | None = None
    ) -> CloudEvent:
        contracts.validate(event_type, data)
        event = CloudEvent(
            event_type,
            SOURCE,
            subject,
            data,
            tenant_id=self.business.id if self.business else data.get("business_id"),
        )
        self.session.add(
            OutboxEvent(
                id=event.id, topic=event.topic, key=key or subject, payload=event.to_bytes()
            )
        )
        if (
            event_type in contracts.PUBLIC
            and self.business is not None
            and self.business.current_plan(self.now) == "plus"
        ):
            self.session.add(
                WebhookEvent(
                    id=event.id,
                    tenant_id=self.business.id,
                    type=event_type,
                    payload={
                        "id": event.id,
                        "type": event_type,
                        "time": event.time.isoformat().replace("+00:00", "Z"),
                        "business_id": self.business.id,
                        "data": contracts.webhook_data(event_type, data),
                    },
                )
            )
        self.events.append(event)
        return event

    async def log(
        self,
        kind: str,
        summary: str,
        *,
        hire_id: str | None = None,
        undo: dict[str, Any] | None = None,
        undo_minutes: int = 10,
        approval_ref: str | None = None,
        actor: Actor | None = None,
    ) -> ActivityItem:
        who = actor or self.actor
        kind_label = who.ledger_kind
        if who.kind == "user" and self.member is not None and self.member.role == "delegate":
            kind_label = "delegate"
        item = ActivityItem(
            id=new_id("act"),
            tenant_id=self.tenant,
            hire_id=hire_id,
            kind=kind,
            summary=summary,
            actor=kind_label,
            actor_id=who.id,
            actor_name=who.name,
            approval_ref=approval_ref,
            undo=undo,
            undoable_until=self.now + timedelta(minutes=undo_minutes) if undo else None,
            at=self.now,
        )
        self.session.add(item)
        return item

    async def bump(self, scope_id: str, kind: str, by: int = 1, day: date | None = None) -> int:
        today = day or self.now.date()
        stmt = (
            insert(DailyCounter)
            .values(tenant_id=self.tenant, scope_id=scope_id, kind=kind, day=today, count=by)
            .on_conflict_do_update(
                index_elements=["scope_id", "kind", "day"], set_={"count": DailyCounter.count + by}
            )
            .returning(DailyCounter.count)
        )
        return int((await self.session.execute(stmt)).scalar_one())

    async def counter(self, scope_id: str, kind: str) -> int:
        value = await self.session.scalar(
            select(DailyCounter.count).where(
                DailyCounter.scope_id == scope_id,
                DailyCounter.kind == kind,
                DailyCounter.day == self.now.date(),
            )
        )
        return int(value or 0)


async def get_or_404[T](
    session: AsyncSession, model: type[T], ident: str, *, label: str = "resource"
) -> T:
    row = await session.get(model, ident)
    if row is None:
        raise Problem(404, "not-found", f"{label} not found")
    return row


def check_if_match(if_match: str | None, version: int) -> None:
    if if_match is None:
        raise Problem(428, "precondition-required")
    if if_match.strip() not in {f'"{version}"', f'W/"{version}"', str(version)}:
        raise Problem(412, "version-conflict", current_version=version)


def etag(version: int) -> str:
    return f'"{version}"'


async def bump_version(session: AsyncSession, row: Any) -> None:
    row.version = row.version + 1
    await session.flush()
