import re
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from opentelemetry import trace
from pydantic import BaseModel, ConfigDict
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Receive, Scope, Send

PROBLEM_BASE = "https://niroo.resana.ai/problems/"
_PERSIAN = re.compile(r"[\u0600-\u06ff]")


class ProblemDetails(BaseModel):
    model_config = ConfigDict(extra="allow", title="Problem")

    type: str
    title: str
    status: int
    detail: str | None = None
    instance: str | None = None
    code: str
    trace_id: str | None = None


PROBLEM_RESPONSES: dict[int | str, dict[str, Any]] = {
    "default": {
        "description": "Problem Details (RFC 9457)",
        "content": {"application/problem+json": {"schema": ProblemDetails.model_json_schema()}},
    }
}

TITLES: dict[str, tuple[str, str]] = {
    "requires-human": (
        "این تصمیم فقط با صاحب کار است",
        "Only the business owner can take this decision",
    ),
    "delegate-power-missing": ("این اختیار را ندارید", "You don't have this power"),
    "ad-not-approved": ("آگهی هنوز تأیید نشده است", "The ad has not been approved yet"),
    "discriminatory-request": (
        "این شرط در آگهی نوشته نمی‌شود",
        "This condition can't be part of an ad",
    ),
    "prohibited-content": (
        "این آگهی قانون‌های ضد کلاهبرداری را رعایت نمی‌کند",
        "This ad breaks the anti-fraud rules",
    ),
    "project-credit-required": (
        "برای این کار اعتبار پروژه لازم است",
        "A project credit is required",
    ),
    "candidate-cap-reached": (
        "سقف کاندیدهای این پروژه پر شده است",
        "The candidate cap of this project is reached",
    ),
    "hire-not-active": ("این پروژه فعال نیست", "This hiring project is not active"),
    "invalid-state-transition": ("این تغییر وضعیت ممکن نیست", "This state change is not allowed"),
    "approval-pending": (
        "همین کار الان منتظر تأیید است",
        "This action already waits for approval",
    ),
    "slot-unavailable": ("این زمان دیگر آزاد نیست", "This time slot is no longer available"),
    "reschedule-limit": (
        "بیش از دو بار نمی‌شود زمان را عوض کرد",
        "A candidate can reschedule at most twice",
    ),
    "channel-bot-not-admin": (
        "بات نیرو در کانال ادمین نیست",
        "The Niroo bot is not an admin of the channel",
    ),
    "media-too-large": (
        "فایل یا صدا خیلی بزرگ است",
        "The file or voice message is too large",
    ),
    "candidate-link-expired": ("مهلت این لینک تمام شده است", "This link has expired"),
    "unauthenticated": ("اول وارد شوید", "Authentication required"),
    "invalid-token": ("مهلت ورودتان تمام شده؛ دوباره وارد شوید", "Invalid or expired token"),
    "insufficient-scope": ("اجازه‌ی این کار را ندارید", "Missing scope"),
    "forbidden": ("اجازه‌ی این کار را ندارید", "Forbidden"),
    "not-found": ("پیدا نشد", "Not found"),
    "version-conflict": (
        "یک نفر دیگر این مورد را عوض کرده است؛ صفحه را دوباره باز کنید",
        "The resource changed",
    ),
    "precondition-required": ("هدر If-Match لازم است", "If-Match is required"),
    "idempotency-key-reused": (
        "این کلید قبلاً برای درخواست دیگری استفاده شده است",
        "Idempotency-Key reused with a different body",
    ),
    "idempotency-in-progress": (
        "درخواست قبلی هنوز در حال انجام است. کمی بعد دوباره تلاش کنید.",
        "The original request is still in progress. Try again shortly.",
    ),
    "validation-error": ("اطلاعات درست وارد نشده است", "Invalid input"),
    "rate-limited": ("درخواست‌ها زیاد است؛ کمی صبر کنید", "Too many requests"),
    "captcha-required": (
        "نتوانستیم مطمئن شویم ربات نیستید؛ دوباره امتحان کنید",
        "Captcha verification failed",
    ),
    "phone-not-verified": (
        "موبایل صاحب کار هنوز تأیید نشده است",
        "The owner's phone is not verified",
    ),
    "availability-required": ("اول ساعت‌های آزاد مصاحبه را بگویید", "Set interview hours first"),
    "upstream-unavailable": (
        "یکی از سرویس‌ها جواب نمی‌دهد؛ کمی بعد امتحان کنید",
        "An upstream service is unavailable",
    ),
    "upstream-error": ("یکی از سرویس‌ها خطا داد؛ کمی بعد امتحان کنید", "An upstream service failed"),
    "otp-undeliverable": ("کد فرستاده نشد؛ دوباره امتحان کنید", "The code could not be delivered"),
    "payment-failed": ("پرداخت تأیید نشد", "The payment was not confirmed"),
    "ai-unavailable": ("هوش مصنوعی نیرو فعلاً در دسترس نیست", "Niroo AI is currently unavailable"),
    "channel-unavailable": ("پیام‌رسان در دسترس نیست", "The messenger is not configured"),
    "business-suspended": ("حساب این کسب‌وکار فعلاً بسته است", "This business is suspended"),
    "gone": ("مهلت این مورد تمام شده است", "This has expired"),
    "conflict": ("این کار قبلاً انجام شده است", "This was already done"),
    "otp-invalid": ("کد تأیید درست نیست", "The verification code is wrong"),
    "kadr-not-connected": ("کادر به این کسب‌وکار وصل نیست", "Kadr is not connected"),
    "internal-error": ("مشکلی پیش آمد؛ کمی بعد دوباره امتحان کنید", "Internal error"),
}


class Problem(Exception):
    def __init__(
        self,
        status: int,
        slug: str,
        detail: str | None = None,
        *,
        title: str | None = None,
        **extra: Any,
    ) -> None:
        super().__init__(slug)
        self.status = status
        self.slug = slug
        self.detail = detail
        self.title = title
        self.extra = extra


def _trace_id() -> str:
    ctx = trace.get_current_span().get_span_context()
    return format(ctx.trace_id, "032x") if ctx.is_valid else ""


def _locale(request: Request) -> int:
    return 0 if request.headers.get("accept-language", "en").lower().startswith("fa") else 1


def problem_body(
    status: int,
    slug: str,
    *,
    detail: str | None,
    instance: str,
    locale: int = 1,
    title: str | None = None,
    **extra: Any,
) -> dict[str, Any]:
    default = TITLES.get(slug, (slug, slug))
    english = extra.pop("detail_en", None)
    if locale == 1:
        detail = english or (None if detail and _PERSIAN.search(detail) else detail)
        title = None if title and _PERSIAN.search(title) else title
    return {
        "type": PROBLEM_BASE + slug,
        "title": title or default[locale],
        "status": status,
        "detail": detail,
        "instance": instance,
        "code": "NIROO_" + slug.replace("-", "_").upper(),
        "trace_id": _trace_id(),
        **extra,
    }


def problem_response(
    request: Request, status: int, slug: str, detail: str | None = None, **extra: Any
) -> JSONResponse:
    body = problem_body(
        status, slug, detail=detail, instance=request.url.path, locale=_locale(request), **extra
    )
    headers = {"Retry-After": str(extra["retry_after"])} if "retry_after" in extra else None
    return JSONResponse(
        jsonable_encoder(body),
        status_code=status,
        media_type="application/problem+json",
        headers=headers,
    )


_STATUS_SLUGS = {
    401: "unauthenticated",
    403: "forbidden",
    404: "not-found",
    405: "not-found",
    429: "rate-limited",
}


NUL_DETAIL = "Text can't contain NUL characters."


def has_nul(value: object) -> bool:
    if isinstance(value, str):
        return "\x00" in value
    if isinstance(value, dict):
        return any(has_nul(k) or has_nul(v) for k, v in value.items())
    if isinstance(value, (list, tuple)):
        return any(has_nul(v) for v in value)
    return False


class RejectNul:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and (
            b"%00" in bytes(scope.get("query_string", b""))
            or b"%00" in bytes(scope.get("raw_path") or b"")
            or "\x00" in str(scope.get("path", ""))
        ):
            response = problem_response(Request(scope), 422, "validation-error", NUL_DETAIL)
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)


def install_problem_handlers(app: FastAPI) -> None:
    app.add_middleware(RejectNul)

    @app.exception_handler(Problem)
    async def on_problem(request: Request, exc: Problem) -> JSONResponse:
        body = problem_body(
            exc.status,
            exc.slug,
            detail=exc.detail,
            instance=request.url.path,
            locale=_locale(request),
            title=exc.title,
            **exc.extra,
        )
        headers = (
            {"Retry-After": str(exc.extra["retry_after"])} if "retry_after" in exc.extra else None
        )
        return JSONResponse(
            jsonable_encoder(body),
            status_code=exc.status,
            media_type="application/problem+json",
            headers=headers,
        )

    @app.exception_handler(RequestValidationError)
    async def on_validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            {"loc": list(e.get("loc", ())), "msg": e.get("msg"), "type": e.get("type")}
            for e in exc.errors()
        ]
        return problem_response(request, 422, "validation-error", errors=errors)

    @app.exception_handler(StarletteHTTPException)
    async def on_http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        slug = _STATUS_SLUGS.get(
            exc.status_code, "internal-error" if exc.status_code >= 500 else "validation-error"
        )
        return problem_response(
            request, exc.status_code, slug, str(exc.detail) if exc.detail else None
        )
