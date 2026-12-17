"""Registration with the shared Resana Core (platform=resana).

On the Resana stack Niroo announces itself to Core once at startup: the scopes it serves, the
authority class of every MCP tool (Core's agent policy and approvals read them), the scopes
Core's agents may carry, and where Core's MCP gateway reaches Niroo's ``/mcp/``. Resana Copilot
and the browser companion can then call ``niroo.*`` tools for a company's people.

Registration runs in the background, is idempotent and retries while Core does not answer; a
failure is logged and never stops the API. Standalone Niroo never registers.
"""

import asyncio
from typing import Any

from niroo_api.mcp import CLASSES, SCOPES
from niroo_api.runtime import Runtime
from niroo_api.settings import Settings
from niroo_common.platform import PlatformError, PlatformUnavailable
from niroo_common.telemetry import get_logger

log = get_logger("niroo.api.core")

PRODUCT = "niroo"
RESOURCES: dict[str, tuple[str, str]] = {
    "hires": ("hiring projects and ads", "پروژه‌های استخدام و آگهی‌ها"),
    "candidates": ("candidates and shortlists", "کاندیدها و فهرست کوتاه"),
    "decisions": ("hiring decisions", "تصمیم‌های استخدام"),
    "interviews": ("interviews", "مصاحبه‌ها"),
    "approvals": ("approval cards", "کارت‌های تأیید"),
    "settings": ("the business's settings", "تنظیمات کسب‌وکار"),
    "billing": ("plans and payments", "پلن و پرداخت"),
    "exports": ("exports", "خروجی‌ها"),
}
ACCESS: dict[str, tuple[str, ...]] = {
    "hires": ("read", "write"),
    "candidates": ("read", "write"),
    "decisions": ("write",),
    "interviews": ("read", "write"),
    "approvals": ("write",),
    "settings": ("read", "write"),
    "billing": ("write",),
    "exports": ("write",),
}
SCOPE_NAMES = [f"{PRODUCT}.{r}:{a}" for r, kinds in ACCESS.items() for a in kinds]


def _scope(name: str) -> dict[str, str]:
    resource, access = name.split(".", 1)[1].split(":")
    en, fa = RESOURCES[resource]
    return {
        "name": name,
        "description_en": f"{'See' if access == 'read' else 'Manage'} {en}",
        "description_fa": f"{'دیدن' if access == 'read' else 'مدیریت'} {fa}",
    }


def manifest(settings: Settings) -> dict[str, Any]:
    """What Niroo tells Core about itself; every scope and tool is Niroo's own."""
    return {
        "name_en": "Niroo",
        "name_fa": "نیرو",
        "app_url": settings.web_url.rstrip("/"),
        "scopes": [_scope(name) for name in SCOPE_NAMES],
        "agent_scopes": sorted(set(SCOPES.values())),
        "actions": dict(CLASSES),
        "gateway": {"base_url": settings.mcp_base_url},
        "dsr": True,
    }


async def register(rt: Runtime) -> dict[str, Any]:
    result: dict[str, Any] = await rt.platform.call(
        "PUT", f"/products/{PRODUCT}", json=manifest(rt.settings)
    )
    return result


async def register_until_done(rt: Runtime, *, attempts: int = 40, delay: float = 2.0) -> bool:
    for attempt in range(attempts):
        try:
            result = await register(rt)
        except (PlatformError, PlatformUnavailable) as exc:
            log.warning("core.registration_retry", attempt=attempt + 1, error=type(exc).__name__)
            await asyncio.sleep(min(delay * 2**attempt, 30.0))
            continue
        log.info("core.registered", product=PRODUCT, scopes=len(result.get("scopes") or []))
        return True
    log.error("core.registration_gave_up", product=PRODUCT)
    return False
