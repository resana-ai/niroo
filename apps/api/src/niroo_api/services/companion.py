"""Job boards done by the browser the business paired in Resana Core.

On the Resana stack a board ad (Divar, and job boards without a partner API) is posted by that
browser with the business's own board account. Once the publish card is approved the ad waits
as ``queued``; Niroo hands it to Core, the browser reports the ad's link, its manage page and its
applicants page, and the same browser closes the ad when the hire ends or the owner takes the
channel down. The applicants it reads every few hours join the hire as candidates, each
remembered by a hashed key (the board's id for them, their page, or their mobile).

All of Core's companion calls happen here, after the publication is committed: when the sourcing
worker hears that something changed, in the per-minute sweep, or when the owner asks to read
applicants now. Niroo applies a result from Core's ``core.companion`` events when it shares
Core's bus, and otherwise finds it in the sweep.
"""

import hashlib
import re
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from sqlalchemy import select

from niroo_api.models import Business, Candidate, HireProject, Publication
from niroo_api.services import hires, messaging
from niroo_api.services.context import Ctx
from niroo_common.platform import PlatformError, PlatformUnavailable
from niroo_common.problems import Problem
from niroo_common.telemetry import get_logger
from niroo_domain.intake import HireNeeds
from niroo_domain.states import TERMINAL
from niroo_domain.text import hash_phone, normalize_phone

log = get_logger("niroo.api.companion")

COMPANION = "companion"
# boards a small business hires on, all of them done by the paired browser
BOARDS: dict[str, str] = {
    "divar": "Divar",
    "jobinja": "Jobinja",
    "e-estekhdam": "e-Estekhdam",
    "karboom": "Karboom",
    "jobvision": "JobVision",
    "irantalent": "IranTalent",
}
PLANNED = ("divar", "jobinja", "e-estekhdam")  # proposed on a new hire's publish card
LINKS = ("manage_url", "applicants_url")
OPEN = ("queued", "claimed", "running", "attention")
WAITING = ("queued", "publishing", "published", "removing")
SYNC_EVERY = timedelta(hours=6)
MAX_APPLICANTS = 200
MAX_REMOVALS = 3
PERSIAN = re.compile(r"[؀-ۿ]")
FILE_ID = re.compile(r"file_[0-9A-Za-z]{10,40}")
CV_TYPES = frozenset(
    {
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "image/jpeg",
        "image/png",
    }
)


def core_org(ctx: Ctx) -> str:
    """The Resana company Core knows the business as (its own id until it is linked)."""
    linked = ctx.business.resana_org_id if ctx.business is not None else None
    return linked or ctx.tenant


def available(ctx: Ctx) -> bool:
    """Only the previous Resana Core has the browser companion: standalone Niroo has none."""
    return bool(ctx.rt.settings.resana and ctx.rt.settings.legacy_companion)


def mode_for(ctx: Ctx, channel: str, requested: str | None = None) -> str:
    if channel == "resana":
        return "resana"
    if channel in ("own_bale", "own_telegram"):
        return "own_channel"
    if channel in BOARDS and available(ctx) and requested != "guided_manual":
        return COMPANION
    return "guided_manual"


def board_name(channel: str) -> str:
    return BOARDS.get(channel, channel)


def _web(value: Any) -> str | None:
    text = str(value or "").strip()
    return text[:400] if text.startswith(("https://", "http://")) else None


async def board_job(ctx: Ctx, pub: Publication) -> dict[str, Any] | None:
    """The ad as the browser fills the board's "post a job" form; ``None`` without a live ad."""
    hire = await ctx.session.get(HireProject, pub.hire_id)
    ad = await hires.live_ad(ctx, pub.hire_id)
    if hire is None or ad is None:
        return None
    needs = HireNeeds.from_dict(hire.needs)
    variant = (
        ad.variants.get("divar" if pub.channel == "divar" else "boards")
        or ad.variants.get("resana")
        or {}
    )
    primary = await hires.primary_link(ctx, hire)
    careers = hires.public_url(ctx, primary.code)
    apply_url = hires.public_url(ctx, pub.tracking_code) if pub.tracking_code else careers
    title = str(variant.get("title") or hire.role_title)
    body = str(variant.get("body") or "").replace(careers, apply_url)
    business = await ctx.session.get(Business, hire.business_id)
    pay = needs.salary
    shown = ad.fact_sheet.get("show_salary", True) and pay.min_rial is not None
    return {
        "id": hire.id,
        "title": title,
        "description": body,
        "requirements": [],
        "city": needs.city,
        "employment_type": needs.schedule.employment_type or "full_time",
        "remote_type": "onsite",
        "seniority": None,
        "category": None,
        "skills": [],
        "salary": {"min": pay.min_rial, "max": pay.max_rial, "currency": "IRR", "period": "monthly"}
        if shown
        else None,
        "headcount": needs.headcount,
        "apply_url": apply_url,
        "company": business.name if business else None,
        "careers_url": careers,
        "locale": "fa" if PERSIAN.search(title + body) else "en",
    }


def _task(
    pub: Publication, kind: str, title: str, payload: dict[str, Any], key: str
) -> dict[str, Any]:
    return {
        "provider": pub.channel,
        "kind": kind,
        "title": title[:200],
        "ref": pub.id,
        "payload": {**payload, "publication_id": pub.id},
        "idempotency_key": key,
    }


async def _failed(ctx: Ctx, pub: Publication, error: str) -> None:
    pub.status, pub.error = "failed", error[:300]
    await messaging.to_owner(
        ctx,
        kind="publish_failed",
        text=f"Publishing on {board_name(pub.channel)} failed: {pub.error}",
        hire_id=pub.hire_id,
        urgent=True,
    )


async def _post(ctx: Ctx, pub: Publication) -> bool:
    job = await board_job(ctx, pub)
    if job is None:
        return False
    try:
        task = await ctx.rt.platform.companion_task(
            core_org(ctx),
            _task(
                pub,
                "publish_job",
                f"{job['title']} · {board_name(pub.channel)}",
                {"job": job},
                f"publish:{pub.id}:{pub.attempts}",
            ),
        )
    except PlatformUnavailable:
        return False
    except PlatformError as exc:
        detail = exc.body.get("detail") if isinstance(exc.body, dict) else None
        await _failed(
            ctx, pub, str(detail or f"The browser companion didn't take the ad ({exc.status}).")
        )
        return True
    pub.status, pub.error = "publishing", None
    pub.companion_task = str(task["id"])
    pub.board_links = {}
    return True


async def _take_down(ctx: Ctx, pub: Publication) -> bool:
    """Cancel what the browser has not started; a live ad is closed by the browser. An ad the
    browser posted just before is found here and closed too."""
    try:
        for task in await ctx.rt.platform.companion_tasks(core_org(ctx), ref=pub.id):
            if task.get("status") in OPEN:
                await ctx.rt.platform.companion_cancel(core_org(ctx), str(task["id"]))
                continue
            posted = task.get("kind") == "publish_job" and task.get("status") == "done"
            if posted and not pub.posted_at:
                full = await ctx.rt.platform.companion_get(core_org(ctx), str(task["id"]))
                if full is not None:
                    await apply(ctx, pub, full)
    except PlatformUnavailable:
        return False
    except PlatformError as exc:
        log.info("companion.cancel_skipped", publication=pub.id, status=exc.status)
    target = (pub.board_links or {}).get("manage_url") or pub.url
    if not target or not pub.posted_at:
        pub.status, pub.error, pub.removed_at = "removed", None, ctx.now
        pub.companion_task = None
        return True
    if pub.attempts >= MAX_REMOVALS:
        return False
    try:
        task = await ctx.rt.platform.companion_task(
            core_org(ctx),
            _task(
                pub,
                "remove_job",
                f"{board_name(pub.channel)}: close the ad",
                {"url": target, "external_ref": pub.external_ref},
                f"remove:{pub.id}:{pub.attempts}",
            ),
        )
    except PlatformUnavailable:
        return False
    except PlatformError as exc:
        pub.error = (
            f"The ad on {board_name(pub.channel)} could not be queued for closing ({exc.status})."
        )
        pub.attempts += 1
        return True
    pub.companion_task = str(task["id"])
    pub.error = f"Waiting for your connected browser to close the ad on {board_name(pub.channel)}."
    return True


async def request_sync(ctx: Ctx, pub: Publication, *, key: str | None = None) -> str | None:
    """Ask the browser to read the ad's applicants; ``None`` when it can't be read yet."""
    url = (pub.board_links or {}).get("applicants_url")
    if pub.mode != COMPANION or pub.status != "published" or not url:
        return None
    if pub.companion_task:
        return pub.companion_task
    task = await ctx.rt.platform.companion_task(
        core_org(ctx),
        {
            **_task(
                pub,
                "sync_applicants",
                f"{board_name(pub.channel)}: read the applicants",
                {"url": url},
                key or f"sync:{pub.id}:{ctx.now:%Y%m%d%H%M%S}",
            ),
            "ttl_hours": 12,
        },
    )
    pub.companion_task = str(task["id"])
    return pub.companion_task


async def apply(ctx: Ctx, pub: Publication, task: dict[str, Any]) -> bool:
    """Apply a finished task the browser reported; ``False`` while it is still open."""
    status = task.get("status")
    if status in OPEN:
        return False
    if pub.companion_task == task.get("id"):
        pub.companion_task = None
    kind, done = task.get("kind"), status == "done"
    result = task.get("result") or {}
    name = board_name(pub.channel)
    if kind == "publish_job":
        if not done:
            if pub.status == "publishing":
                await _failed(
                    ctx,
                    pub,
                    str(task.get("error") or "The browser companion couldn't post the ad."),
                )
            return True
        url = _web(result.get("url"))
        pub.url = url or pub.url
        pub.external_ref = (str(result.get("external_ref") or "") or url or "")[:64] or None
        pub.board_links = {k: v for k in LINKS if (v := _web(result.get(k)))}
        pub.posted_at = pub.posted_at or ctx.now
        pub.error = None
        hire = await ctx.session.get(HireProject, pub.hire_id)
        if pub.status in ("removing", "removed") or hire is None or hire.state in TERMINAL:
            pub.status = "removing"
        else:
            pub.status = "published"
            await ctx.log("board_posted", f"Your ad is live on {name}", hire_id=pub.hire_id)
        return True
    if kind == "remove_job":
        if done:
            pub.status, pub.error, pub.removed_at = "removed", None, ctx.now
            await ctx.log("board_closed", f"Your ad on {name} is closed", hire_id=pub.hire_id)
        else:
            pub.attempts += 1
            pub.error = str(task.get("error") or "The board didn't confirm the ad is closed.")[:300]
        return True
    if kind == "sync_applicants":
        if done:
            people = [p for p in result.get("applicants") or [] if isinstance(p, dict)]
            batch = await import_applicants(ctx, pub, people[:MAX_APPLICANTS])
            pub.synced_at = ctx.now
            log.info(
                "companion.applicants_read",
                publication=pub.id,
                created=batch.created,
                updated=batch.updated,
                skipped=batch.skipped,
            )
        return True
    return True


async def settle(ctx: Ctx, pub: Publication) -> bool:
    """Look the waiting task up in Core and apply it if the browser has finished."""
    if not pub.companion_task:
        return False
    task = await ctx.rt.platform.companion_get(core_org(ctx), pub.companion_task)
    if task is None:
        pub.companion_task = None
        return True
    return await apply(ctx, pub, task)


async def step(ctx: Ctx, pub: Publication) -> bool:
    """Move one board ad forward; ``True`` when something changed."""
    if pub.companion_task:
        return await settle(ctx, pub)
    if pub.status == "queued":
        return await _post(ctx, pub)
    if pub.status == "removing":
        return await _take_down(ctx, pub)
    if pub.status == "published" and (pub.board_links or {}).get("applicants_url"):
        if pub.synced_at and ctx.now - pub.synced_at < SYNC_EVERY:
            return False
        return await request_sync(ctx, pub, key=f"sync:{pub.id}:{ctx.now:%Y%m%d%H}") is not None
    return False


async def sweep(ctx: Ctx) -> int:
    """Every board ad of this business that waits on Niroo or on the browser."""
    if not available(ctx):
        return 0
    moved = 0
    rows = (
        await ctx.session.scalars(
            select(Publication).where(
                Publication.tenant_id == ctx.tenant,
                Publication.mode == COMPANION,
                Publication.status.in_(WAITING),
            )
        )
    ).all()
    for pub in rows:
        try:
            moved += await step(ctx, pub)
        except (PlatformError, PlatformUnavailable) as exc:
            log.warning("companion.step_failed", publication=pub.id, error=type(exc).__name__)
    return moved


async def take_down(ctx: Ctx, pub: Publication) -> None:
    """The owner or the end of the hire took the channel down: the browser closes the ad."""
    if pub.mode == COMPANION and pub.status in ("queued", "publishing", "published", "failed"):
        pub.status = "removing"
        pub.error = None
        pub.companion_task = None  # the post or the read it waited on is cancelled


async def on_event(ctx: Ctx, data: dict[str, Any]) -> None:
    """``core.companion.task_done`` / ``task_failed`` on Core's bus."""
    if data.get("product") != "niroo" or not data.get("ref"):
        return
    pub = await ctx.session.get(Publication, str(data["ref"]))
    if pub is None or pub.tenant_id != ctx.tenant or pub.mode != COMPANION:
        return
    task = await ctx.rt.platform.companion_get(core_org(ctx), str(data.get("task_id") or ""))
    if task is not None:
        await apply(ctx, pub, task)


# --- applicants ------------------------------------------------------------------------------


@dataclass(slots=True)
class Batch:
    created: int = 0
    updated: int = 0
    skipped: int = 0
    candidate_ids: list[str] = field(default_factory=list)


def applicant_ref(board: str, item: dict[str, Any]) -> str | None:
    """The hashed key a board applicant is remembered by: the board's id for them, their page
    or résumé link, or their mobile."""
    external = str(item.get("external_id") or "").strip()[:120]
    page = next(
        (
            str(item[k]).split("#", 1)[0].strip()
            for k in ("profile_url", "resume_url")
            if str(item.get(k) or "").startswith(("https://", "http://"))
        ),
        "",
    )
    phone = normalize_phone(str(item.get("phone") or "")) if item.get("phone") else None
    value = (
        f"id:{external}"
        if external
        else (f"url:{page}" if page else (f"phone:{phone}" if phone else ""))
    )
    if not value:
        return None
    return f"board:{hashlib.sha256(f'{board}|{value}'.encode()).hexdigest()[:40]}"


async def _copy_cv(ctx: Ctx, candidate: Candidate, item: dict[str, Any]) -> None:
    """A résumé the browser uploaded to Core moves into Niroo's own file store (and is erased
    with the candidate); Core's copy is deleted."""
    file_id = str(item.get("resume_file_id") or "")
    kind = str(item.get("resume_type") or "application/pdf")
    if not FILE_ID.fullmatch(file_id) or candidate.cv_file_key or kind not in CV_TYPES:
        return
    name = str(item.get("resume_name") or "cv")[:200]
    try:
        content = await ctx.rt.platform.file_bytes(file_id)
        stored = await ctx.rt.sourcing.call(
            "POST",
            "/internal/v1/files",
            files={"file": (name, content, kind)},
            data={"candidate_id": candidate.id, "kind": "cv"},
            headers={"x-niroo-business": ctx.tenant},
            timeout=40,
        )
    except (PlatformError, PlatformUnavailable) as exc:
        log.warning("companion.cv_not_copied", candidate=candidate.id, error=type(exc).__name__)
        return
    candidate.cv_file_key = stored["key"]
    candidate.cv_file_name = name
    candidate.extraction = stored.get("extraction")
    try:
        await ctx.rt.platform.delete_file(file_id)
    except (PlatformError, PlatformUnavailable) as exc:
        log.info("companion.core_cv_kept", file=file_id, error=type(exc).__name__)


async def import_applicants(ctx: Ctx, pub: Publication, people: list[dict[str, Any]]) -> Batch:
    """A board ad's applicants as the paired browser read them. They join the hire with status
    new and nothing is sent to them; reading the same list again adds nobody twice."""
    batch = Batch()
    hire = await ctx.session.get(HireProject, pub.hire_id)
    if hire is None:
        return batch
    pepper = ctx.rt.settings.phone_pepper.get_secret_value().encode()
    seen: set[str] = set()
    for item in people:
        name = " ".join(str(item.get("name") or "").split())[:120]
        ref = applicant_ref(pub.channel, item)
        if len(name) < 2 or ref is None or ref in seen:
            batch.skipped += 1
            continue
        seen.add(ref)
        phone = normalize_phone(str(item.get("phone") or "")) if item.get("phone") else None
        known = await ctx.session.scalar(
            select(Candidate).where(
                Candidate.hire_id == hire.id, Candidate.channel_identity_ref == ref
            )
        )
        if known is None and phone is not None:
            known = await ctx.session.scalar(
                select(Candidate).where(
                    Candidate.hire_id == hire.id, Candidate.phone_hash == hash_phone(phone, pepper)
                )
            )
        if known is not None:
            batch.updated += 1
            continue
        from niroo_api.services import candidates  # candidates → ads → hires → here

        try:
            candidate, existed, _ = await candidates.create_candidate(
                ctx,
                hire,
                name=name,
                phone=phone,
                channel="sms" if phone else "web",
                source=pub.channel[:40],
                added_by="owner",
                identity_ref=ref,
            )
        except Problem as exc:
            log.info("companion.applicant_skipped", publication=pub.id, reason=exc.slug)
            batch.skipped += 1
            continue
        if existed:
            batch.updated += 1
            continue
        await _copy_cv(ctx, candidate, item)
        batch.created += 1
        batch.candidate_ids.append(candidate.id)
    if batch.created:
        await ctx.log(
            "board_applicants",
            f"{batch.created} applicants from {board_name(pub.channel)} joined the hire",
            hire_id=hire.id,
        )
    return batch
