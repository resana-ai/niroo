from datetime import date, timedelta
from typing import Any

from sqlalchemy import select

from niroo_api.db import SYSTEM_TENANT, tenant_session
from niroo_api.models import HireProject, JobAd
from niroo_api.services.context import Ctx
from niroo_common.platform import PlatformError, PlatformUnavailable
from niroo_common.telemetry import get_logger
from niroo_domain import salary
from niroo_domain.catalog import find_city, find_role
from niroo_domain.intake import HireNeeds
from niroo_domain.text import loose

log = get_logger("niroo.api.market")


def canonical_place(city: str, province: str | None = None) -> tuple[str, str | None]:
    known = find_city(city) if city else None
    return (known.name, known.province) if known else (city, province)


def same_role(left: str, right: str) -> bool:
    if not left or not right:
        return False
    if loose(left) == loose(right):
        return True
    a, b = find_role(left), find_role(right)
    return a is not None and b is not None and a.title == b.title


async def niroo_ads(ctx: Ctx, needs: HireNeeds, *, window_days: int) -> list[salary.ComparableAd]:
    since = ctx.now - timedelta(days=window_days)
    role = needs.role_title or ""
    async with tenant_session(ctx.rt.sessionmaker, SYSTEM_TENANT) as session:
        rows = (
            await session.execute(
                select(
                    HireProject.id,
                    HireProject.role_title,
                    HireProject.needs,
                    HireProject.published_at,
                    JobAd.fact_sheet,
                )
                .join(JobAd, JobAd.hire_id == HireProject.id)
                .where(
                    HireProject.published_at.is_not(None),
                    HireProject.published_at >= since,
                    JobAd.status.in_(["approved", "superseded"]),
                )
                .order_by(HireProject.id, JobAd.version.desc())
            )
        ).all()
    seen: set[str] = set()
    ads: list[salary.ComparableAd] = []
    for hire_id, title, raw_needs, published_at, sheet in rows:
        if hire_id in seen or not same_role(title, role):
            continue
        low, high = sheet.get("salary_min_rial"), sheet.get("salary_max_rial")
        if not low and not high:
            continue
        seen.add(hire_id)
        city, province = canonical_place(
            str(raw_needs.get("city") or sheet.get("city") or ""), raw_needs.get("province")
        )
        ads.append(
            salary.ComparableAd(
                city=city,
                province=province,
                min_rial=int(low) if low else None,
                max_rial=int(high) if high else None,
                posted_on=published_at.date(),
            )
        )
    return ads


async def resana_ads(ctx: Ctx, needs: HireNeeds, *, city: str) -> list[salary.ComparableAd]:
    try:
        rows: list[dict[str, Any]] = await ctx.rt.platform.salary_stats(
            role=needs.role_title or "",
            city=city,
            province=needs.province,
            window_days=salary.WINDOW_DAYS,
        )
    except (PlatformError, PlatformUnavailable) as exc:
        log.warning("salary.core_unavailable", error=type(exc).__name__)
        return []
    return market_sample(rows, role=needs.role_title or "", today=ctx.now.date())


def market_sample(
    rows: list[dict[str, Any]], *, role: str, today: date
) -> list[salary.ComparableAd]:
    """A Core search matches body text as well as job titles. Verify each comparable."""
    ads: list[salary.ComparableAd] = []
    seen: set[str] = set()
    for row in rows:
        identifier = str(row.get("id") or "")
        if not identifier or identifier in seen:
            continue
        if not any(same_role(str(row.get(key) or ""), role) for key in ("title", "title_en")):
            continue
        try:
            posted = date.fromisoformat(str(row.get("posted_at") or row.get("published_at"))[:10])
        except ValueError:
            continue
        if not today - timedelta(days=salary.WINDOW_DAYS) <= posted <= today:
            continue
        low, high = row.get("salary_min"), row.get("salary_max")
        if any(
            value is not None and (type(value) is not int or value <= 0) for value in (low, high)
        ):
            continue
        if (low is None and high is None) or (low and high and low > high):
            continue
        city, province = canonical_place(str(row.get("city") or ""), row.get("province"))
        ads.append(salary.ComparableAd(city, province, low, high, posted))
        seen.add(identifier)
    return ads


async def suggest(ctx: Ctx, needs: HireNeeds) -> dict[str, Any]:
    city, _ = canonical_place(needs.city or ctx.biz.city)
    if ctx.rt.settings.resana:
        ads, source = await resana_ads(ctx, needs, city=city), salary.Source.RESANA_ADS
    else:
        ads, source = (
            await niroo_ads(ctx, needs, window_days=salary.WINDOW_DAYS),
            salary.Source.NIROO_ADS,
        )
    result = salary.suggest(
        ads, city=city, province=needs.province, today=ctx.now.date(), source=source
    )
    return {**result.to_dict(), "text": result.text(needs.role_title or "")}
