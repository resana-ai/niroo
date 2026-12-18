import csv
import hashlib
import hmac
import io
from datetime import UTC, datetime, timedelta
from html import escape
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert

from niroo_api import schemas
from niroo_api.db import SYSTEM_TENANT, tenant_session
from niroo_api.models import Business, Candidate, Export, HireProject, Payment, ProjectCredit
from niroo_api.runtime import Runtime
from niroo_api.services import approvals, hires
from niroo_api.services.context import Actor, Ctx, get_or_404
from niroo_common.ids import new_id
from niroo_common.integrations.payments import PaymentError, Zarinpal
from niroo_common.platform import PlatformError, PlatformUnavailable
from niroo_common.problems import Problem
from niroo_common.telemetry import get_logger
from niroo_domain import plans
from niroo_domain.states import OPEN
from niroo_domain.text import format_toman

log = get_logger("niroo.api.billing")
GATEWAY = Actor("service", "zarinpal", "Payment gateway")

PRODUCT_LABELS = {
    "project": "Hiring project",
    "extension": "30-day extension",
    "plus": "Niroo Plus (one month)",
}


async def plan(ctx: Ctx) -> schemas.PlanOut:
    ctx.require_owner()
    credits = (
        await ctx.session.scalars(
            select(ProjectCredit)
            .where(ProjectCredit.business_id == ctx.tenant)
            .order_by(ProjectCredit.created_at.desc())
        )
    ).all()
    active = await ctx.session.scalar(
        select(func.count())
        .select_from(HireProject)
        .where(
            HireProject.business_id == ctx.tenant, HireProject.state.in_([s.value for s in OPEN])
        )
    )
    sms = await ctx.counter(ctx.tenant, "sms")
    asr = await ctx.counter(ctx.tenant, "asr_seconds")
    review = int(
        await ctx.session.scalar(
            select(func.count())
            .select_from(Payment)
            .where(Payment.business_id == ctx.tenant, Payment.status == "review")
        )
        or 0
    )
    available = [
        c
        for c in credits
        if c.status == "available" and (c.expires_at is None or c.expires_at > ctx.now)
    ]
    paid_count = sum(1 for c in available if c.kind in ("purchase", "refund"))
    trial = any(c.kind == "free" for c in available)
    plus = ctx.biz.current_plan(ctx.now) == "plus"
    slots = (
        plans.quota("plus").concurrent_projects
        if plus
        else max(int(active or 0) + paid_count, int(trial))
    )
    return schemas.PlanOut(
        plan=ctx.biz.current_plan(ctx.now),
        credits=[
            schemas.CreditOut(
                id=c.id,
                kind=c.kind,
                status=(
                    "expired"
                    if c.status in ("active", "available")
                    and c.expires_at is not None
                    and c.expires_at <= ctx.now
                    else c.status
                ),
                hire_id=c.hire_id,
                expires_at=c.expires_at,
                created_at=c.created_at,
            )
            for c in credits
        ],
        active_projects=int(active or 0),
        concurrent_limit=slots,
        usage={
            "sms_today": sms,
            "asr_seconds_today": asr,
            "payments_to_review": review,
            "unused_paid_credits": paid_count,
            "unused_trial": int(trial),
        },
        prices={
            k: schemas.Money(amount=plans.checkout_price(k))
            for k in ("project", "extension", "plus")
        },
    )


def gateway(rt: Runtime) -> Zarinpal | None:
    merchant = rt.settings.zarinpal_merchant_id
    if merchant is None:
        return None
    return Zarinpal(merchant.get_secret_value(), rt.http, sandbox=rt.settings.zarinpal_sandbox)


async def checkout(ctx: Ctx, body: schemas.CheckoutIn) -> schemas.CheckoutOut:
    ctx.require_owner()
    if body.product == "extension":
        if not body.hire_id:
            raise Problem(422, "validation-error", "hire_id is required for an extension")
        hire = await hires.load(ctx, body.hire_id)
        if hire.expires_at is None or hire.state not in OPEN:
            raise Problem(409, "hire-not-active", state=hire.state)
    elif body.hire_id is not None:
        raise Problem(422, "validation-error", "Only an extension takes a hire_id")
    amount = plans.checkout_price(body.product)
    if ctx.rt.settings.resana:
        out = await _resana_checkout(ctx, body, amount)
    else:
        out = await _zarinpal_checkout(ctx, body, amount)
    await ctx.log(
        "checkout",
        f"Payment link created: {PRODUCT_LABELS[body.product]} ({format_toman(amount)})",
        hire_id=body.hire_id,
    )
    return out


async def _resana_checkout(ctx: Ctx, body: schemas.CheckoutIn, amount: int) -> schemas.CheckoutOut:
    org = ctx.biz.resana_org_id or ctx.tenant
    identity = f"{org}:{ctx.tenant}:{ctx.actor.id}:{body.product}:{body.hire_id or ''}:{amount}:{ctx.now:%Y%m%d%H%M}"
    key = hashlib.sha256(identity.encode()).hexdigest()
    try:
        session = await ctx.rt.platform.create_checkout(
            product=body.product,
            amount_rial=amount,
            tenant=org,
            return_url=f"{ctx.rt.settings.web_url}/settings/billing?paid=1",
            key=key,
        )
    except (PlatformError, PlatformUnavailable) as exc:
        raise Problem(
            503, "upstream-unavailable", "The payment gateway isn't available right now"
        ) from exc
    sid = session.get("id")
    url = session.get("url")
    if (
        not isinstance(sid, str)
        or not sid.strip()
        or len(sid) > 64
        or not isinstance(url, str)
        or not url.strip()
    ):
        raise Problem(503, "upstream-unavailable", "The checkout response is incomplete")
    authority = "core:" + sid
    await ctx.session.execute(
        insert(Payment)
        .values(
            id=new_id("pay"),
            tenant_id=ctx.tenant,
            business_id=ctx.tenant,
            item=body.product,
            hire_id=body.hire_id,
            amount_rial=amount,
            provider="resana",
            status="pending",
            created_by=ctx.actor.id,
            authority=authority,
        )
        .on_conflict_do_nothing(index_elements=[Payment.authority])
    )
    receipt = await ctx.session.scalar(
        select(Payment).where(Payment.business_id == ctx.tenant, Payment.authority == authority)
    )
    if (
        receipt is None
        or receipt.provider != "resana"
        or receipt.item != body.product
        or receipt.hire_id != body.hire_id
        or receipt.amount_rial != amount
        or receipt.created_by != ctx.actor.id
        or receipt.status != "pending"
    ):
        raise Problem(
            409, "invalid-state-transition", "Check your credits before starting another checkout."
        )
    return schemas.CheckoutOut(session_id=sid, checkout_url=url)


async def _zarinpal_checkout(
    ctx: Ctx, body: schemas.CheckoutIn, amount: int
) -> schemas.CheckoutOut:
    zarinpal = gateway(ctx.rt)
    if zarinpal is None:
        raise Problem(503, "payment-failed", "The payment gateway isn't set up yet.")
    payment = Payment(
        id=new_id("pay"),
        tenant_id=ctx.tenant,
        business_id=ctx.tenant,
        item=body.product,
        hire_id=body.hire_id,
        amount_rial=amount,
        provider="zarinpal",
        status="pending",
        created_by=ctx.actor.id,
    )
    try:
        request = await zarinpal.request(
            amount_rial=amount,
            callback_url=f"{ctx.rt.settings.api_public_url}/v1/public/payments/zarinpal?payment={payment.id}",
            description=f"Niroo · {PRODUCT_LABELS[body.product]} · {ctx.biz.name}",
        )
    except PaymentError as exc:
        log.warning("payment.request_failed", error=str(exc))
        raise Problem(
            503,
            "payment-failed",
            "The payment gateway didn't respond; please try again in a moment.",
        ) from exc
    payment.authority = request.authority
    ctx.session.add(payment)
    await ctx.session.flush()
    return schemas.CheckoutOut(session_id=payment.id, checkout_url=request.url)


async def settle(rt: Runtime, payment_id: str, authority: str, status: str) -> bool:
    async with tenant_session(rt.sessionmaker, SYSTEM_TENANT) as session:
        found = await session.scalar(
            select(Payment.business_id).where(
                Payment.id == payment_id,
                Payment.authority == authority,
                Payment.provider == "zarinpal",
            )
        )
    if found is None:
        raise Problem(404, "not-found", "payment not found")
    async with tenant_session(rt.sessionmaker, found) as session:
        payment = await session.scalar(
            select(Payment).where(Payment.id == payment_id).with_for_update()
        )
        business = await session.get(Business, found)
        if payment is None or business is None:
            raise Problem(404, "not-found", "payment not found")
        if payment.status == "paid":
            return True
        if payment.status != "pending":
            return False
        ctx = Ctx(session=session, rt=rt, actor=GATEWAY, business=business)
        zarinpal = gateway(rt)
        if status != "OK" or zarinpal is None:
            payment.status = "canceled"
            await ctx.log(
                "payment",
                f"Payment for {PRODUCT_LABELS.get(payment.item, payment.item)} didn't go through",
            )
            return False
        try:
            result = await zarinpal.verify(amount_rial=payment.amount_rial, authority=authority)
        except PaymentError as exc:
            log.warning("payment.verify_failed", payment=payment.id, error=str(exc))
            return False
        if not result.paid:
            payment.status = "failed"
            await ctx.log(
                "payment",
                f"Payment for {PRODUCT_LABELS.get(payment.item, payment.item)} wasn't confirmed",
            )
            return False
        payment.status = "paid"
        payment.ref_id = result.ref_id
        payment.paid_at = ctx.now
        credit = await apply_entitlement(
            ctx,
            {
                "checkout_session_id": payment.id,
                "item": payment.item,
                "hire_id": payment.hire_id,
                "invoice_ref": f"zarinpal:{result.ref_id}",
            },
        )
        if credit is None:
            payment.status = "review"
            await ctx.log(
                "payment", "Payment received. This checkout needs review before it can be applied."
            )
            return False
        return True


async def apply_resana_purchase(ctx: Ctx, data: dict[str, Any]) -> None:
    """A Core purchase settles only the matching locally requested checkout."""
    sid = data.get("checkout_session_id")
    invoice = data.get("invoice_ref")
    if (
        data.get("product") != "niroo"
        or data.get("org_id") != (ctx.biz.resana_org_id or ctx.tenant)
        or data.get("reason") != "purchase"
        or data.get("status", "paid") != "paid"
        or not isinstance(sid, str)
        or not sid.strip()
        or len(sid) > 64
        or not isinstance(invoice, str)
        or not invoice.strip()
        or len(invoice) > 64
        or type(data.get("amount_irr")) is not int
    ):
        return
    payment = await ctx.session.scalar(
        select(Payment)
        .where(
            Payment.business_id == ctx.tenant,
            Payment.provider == "resana",
            Payment.authority == "core:" + sid,
        )
        .with_for_update()
    )
    if (
        payment is None
        or payment.status != "pending"
        or payment.item != data.get("item")
        or payment.item not in PRODUCT_LABELS
        or payment.amount_rial != data["amount_irr"]
        or data.get("hire_id", payment.hire_id) != payment.hire_id
    ):
        return
    end = None
    if payment.item == "plus" and "current_period_end" in data:
        raw_end = data["current_period_end"]
        if not isinstance(raw_end, str):
            return
        try:
            end = datetime.fromisoformat(raw_end)
        except ValueError:
            return
        if end.tzinfo is None:
            return
        end = end.astimezone(UTC)
    payment.ref_id = invoice
    payment.paid_at = ctx.now
    credit = await apply_entitlement(
        ctx,
        {
            "checkout_session_id": sid,
            "item": payment.item,
            "invoice_ref": invoice,
            "hire_id": payment.hire_id,
            "period_end": end,
        },
    )
    if credit is None:
        payment.status = "review"
        await ctx.log(
            "payment", "Payment received. This checkout needs review before it can be applied."
        )
    else:
        payment.status = "paid"


async def apply_entitlement(ctx: Ctx, data: dict[str, Any]) -> ProjectCredit | None:
    session_id = data.get("checkout_session_id")
    item = data.get("item")
    if (
        not isinstance(session_id, str)
        or not session_id
        or not isinstance(item, str)
        or item not in PRODUCT_LABELS
    ):
        return None
    await ctx.lock_allowance()
    await ctx.session.refresh(ctx.biz, ["plan", "plus_until"])
    if await ctx.session.scalar(
        select(ProjectCredit).where(ProjectCredit.checkout_session_id == session_id)
    ):
        return None
    if item == "extension":
        if not data.get("hire_id"):
            return None
        hire = await ctx.session.scalar(
            select(HireProject)
            .where(HireProject.id == data["hire_id"], HireProject.business_id == ctx.tenant)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if hire is None or hire.state not in OPEN or hire.expires_at is None:
            return None
        await hires.apply_extension(ctx, hire)
        credit = ProjectCredit(
            id=new_id("crd"),
            tenant_id=ctx.tenant,
            business_id=ctx.tenant,
            kind="purchase",
            status="consumed",
            checkout_session_id=session_id,
            hire_id=hire.id,
            invoice_ref=data.get("invoice_ref"),
        )
    elif item == "plus":
        end = data.get("period_end") or max(ctx.biz.plus_until or ctx.now, ctx.now) + timedelta(
            days=30
        )
        advances = ctx.biz.plus_until is None or end > ctx.biz.plus_until
        if advances:
            ctx.biz.plus_until = end
            await ctx.session.execute(
                update(ProjectCredit)
                .where(
                    ProjectCredit.business_id == ctx.tenant,
                    ProjectCredit.kind == "plus",
                    ProjectCredit.status == "active",
                )
                .values(status="superseded")
            )
        credit = ProjectCredit(
            id=new_id("crd"),
            tenant_id=ctx.tenant,
            business_id=ctx.tenant,
            kind="plus",
            status="active" if advances else "superseded",
            checkout_session_id=session_id,
            invoice_ref=data.get("invoice_ref"),
            expires_at=end,
        )
    else:
        if ctx.biz.plan == "free":
            ctx.biz.plan = "project"
        credit = ProjectCredit(
            id=new_id("crd"),
            tenant_id=ctx.tenant,
            business_id=ctx.tenant,
            kind="purchase",
            status="available",
            checkout_session_id=session_id,
            invoice_ref=data.get("invoice_ref"),
        )
        await _upgrade_running_free_project(ctx, credit)
    ctx.session.add(credit)
    await ctx.session.flush()
    await ctx.log("payment", f"Payment received: {PRODUCT_LABELS.get(item, item)}")
    pending = (
        await ctx.session.scalars(
            select(Candidate).where(
                Candidate.tenant_id == ctx.tenant, Candidate.assessment_pending.is_(True)
            )
        )
    ).all()
    for candidate in pending:
        ctx.emit(
            "niroo.int.session.completed",
            candidate.id,
            {"hire_id": candidate.hire_id, "candidate_id": candidate.id, "reason": "credit_added"},
        )
    return credit


async def _upgrade_running_free_project(ctx: Ctx, credit: ProjectCredit) -> None:
    hire = await ctx.session.scalar(
        select(HireProject)
        .join(ProjectCredit, ProjectCredit.id == HireProject.credit_id)
        .where(
            HireProject.business_id == ctx.tenant,
            ProjectCredit.kind == "free",
            HireProject.state.in_([s.value for s in OPEN]),
        )
        .limit(1)
    )
    if hire is not None and hire.published_at is not None:
        hire.credit_id = credit.id
        free_end = plans.expires_at("free", hire.published_at)
        extra = max((hire.expires_at or free_end) - free_end, timedelta(0))
        hire.expires_at = plans.expires_at("purchase", hire.published_at) + extra
        credit.status = "consumed"
        credit.hire_id = hire.id


def _sign(secret: str, export_id: str, expires: int) -> str:
    return hmac.new(secret.encode(), f"{export_id}.{expires}".encode(), hashlib.sha256).hexdigest()


def export_url(ctx: Ctx, export: Export) -> str | None:
    if export.status != "ready" or export.expires_at is None:
        return None
    expires = int(export.expires_at.timestamp())
    sig = _sign(ctx.rt.settings.link_secret.get_secret_value(), export.id, expires)
    return f"{ctx.rt.settings.web_url}/api/v1/exports/{export.id}/file?e={expires}&s={sig}"


def verify_export(secret: str, export_id: str, expires: int, signature: str, now: float) -> bool:
    return expires > now and hmac.compare_digest(_sign(secret, export_id, expires), signature)


def export_out(ctx: Ctx, e: Export) -> schemas.ExportOut:
    return schemas.ExportOut(
        id=e.id,
        kind=e.kind,
        status=e.status,
        url=export_url(ctx, e),
        expires_at=e.expires_at,
        created_at=e.created_at,
    )


async def create_export(ctx: Ctx, body: schemas.ExportIn) -> Export:
    ctx.require_owner()
    count = await ctx.bump(ctx.tenant, f"exports_{ctx.now:%H}")
    if count > 5:
        raise Problem(429, "rate-limited", retry_after=3600)
    export = Export(
        id=new_id("exp"),
        tenant_id=ctx.tenant,
        kind=body.kind,
        hire_id=body.hire_id,
        requested_by=ctx.actor.id,
        status="pending",
    )
    ctx.session.add(export)
    if body.kind == "candidates_csv":
        export.content = await _candidates_csv(ctx, body.hire_id)
        export.content_type = "text/csv; charset=utf-8"
        export.file_name = f"niroo-candidates-{body.hire_id or 'all'}.csv"
    else:
        html = await _project_html(ctx, body.hire_id)
        try:
            export.content = await render_pdf(ctx, html, "niroo-report.pdf")
            export.content_type = "application/pdf"
            export.file_name = "niroo-report.pdf"
        except PlatformError, PlatformUnavailable:
            export.content = html.encode()
            export.content_type = "text/html; charset=utf-8"
            export.file_name = "niroo-report.html"
    export.status = "ready"
    export.expires_at = ctx.now + timedelta(hours=24)
    await ctx.session.flush()
    await ctx.log("export", "Your export is ready")
    return export


async def render_pdf(ctx: Ctx, html: str, file_name: str) -> bytes:
    if ctx.rt.settings.resana:
        return await ctx.rt.platform.render(template="niroo/report", html=html, file_name=file_name)
    response = await ctx.rt.sourcing.request(
        "POST",
        "/internal/v1/documents/render",
        json={"html": html, "file_name": file_name},
        timeout=60,
    )
    if response.status_code != 200:
        raise PlatformError(response.status_code, response.text[:300])
    return response.content


async def _candidates_csv(ctx: Ctx, hire_id: str | None) -> bytes:
    stmt = (
        select(Candidate, HireProject.role_title)
        .join(HireProject, HireProject.id == Candidate.hire_id)
        .where(Candidate.tenant_id == ctx.tenant)
    )
    if hire_id:
        stmt = stmt.where(Candidate.hire_id == hire_id)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "candidate_id",
            "role",
            "name",
            "phone",
            "status",
            "band",
            "score",
            "source",
            "completed_at",
            "created_at",
        ]
    )
    for c, role in (await ctx.session.execute(stmt.order_by(Candidate.created_at))).all():
        writer.writerow(
            [
                c.id,
                role,
                c.full_name,
                c.phone_e164 or "",
                c.status,
                c.band or "",
                f"{c.score:.2f}" if c.score is not None else "",
                c.source,
                c.completed_at.isoformat() if c.completed_at else "",
                c.created_at.isoformat(),
            ]
        )
    return ("﻿" + buffer.getvalue()).encode()


async def _project_html(ctx: Ctx, hire_id: str | None) -> str:
    if not hire_id:
        raise Problem(422, "validation-error", "hire_id is required")
    hire = await hires.load(ctx, hire_id)
    summary = await hires.summary(ctx, hire)
    f = summary.funnel
    rows = "".join(
        f"<tr><td>{escape(approvals.channel_label(c.channel))}</td><td>{c.clicks}</td><td>{c.starts}</td><td>{c.completions}</td></tr>"
        for c in summary.channels
    )
    return (
        "<!doctype html><html dir='ltr' lang='en'><head><meta charset='utf-8'><style>"
        "body{font-family:Vazirmatn,sans-serif;padding:32px;color:#0B1020;direction:ltr;text-align:left}"
        "h1{color:#0369A1}table{border-collapse:collapse;width:100%}td,th{border:1px solid #ddd;padding:8px;text-align:left}</style></head><body>"
        f"<h1>Project report: {escape(hire.role_title)}</h1><p>{escape(ctx.biz.name)}</p>"
        f"<p>Views {f.views} · Started {f.starts} · Finished {f.completions} · Shortlisted {f.shortlisted} · Interviews {f.interviews} · Hired {f.hired}</p>"
        f"<table><tr><th>Channel</th><th>Views</th><th>Started</th><th>Finished</th></tr>{rows}</table></body></html>"
    )


async def load_export(ctx: Ctx, export_id: str) -> Export:
    export = await get_or_404(ctx.session, Export, export_id, label="export")
    return export
