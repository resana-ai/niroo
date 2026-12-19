import mimetypes
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, File, Form, Header, Request, Response, UploadFile, status
from pydantic import BaseModel, Field

from niroo_common.ids import new_id
from niroo_common.platform import PlatformError, PlatformUnavailable
from niroo_common.problems import Problem
from niroo_common.security import Principal, require_service
from niroo_common.telemetry import get_logger
from niroo_sourcing import cv, documents, posters
from niroo_sourcing.runtime import Runtime

router = APIRouter(prefix="/internal/v1", include_in_schema=False)
Api = Annotated[Principal, Depends(require_service("niroo-api"))]
log = get_logger("niroo.sourcing.files")
FILE_TYPES = {
    "application/pdf": ".pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
MAGIC = {
    ".pdf": (b"%PDF",),
    ".docx": (b"PK\x03\x04",),
    ".jpg": (b"\xff\xd8\xff",),
    ".png": (b"\x89PNG",),
    ".webp": (b"RIFF",),
}


def runtime_of(request: Request) -> Runtime:
    rt: Runtime = request.app.state.runtime
    return rt


class PosterIn(BaseModel):
    hire_id: str
    size: Literal["A4", "A5", "a4", "a5"] = "A4"
    title: str = Field(min_length=1, max_length=200)
    business: str = Field(min_length=1, max_length=200)
    facts: dict[str, Any] = Field(default_factory=dict)
    url: str = Field(min_length=8, max_length=400)


@router.post("/posters", response_class=Response)
async def poster(body: PosterIn, _: Api) -> Response:
    document = posters.poster_html(
        title=body.title,
        business=body.business,
        facts=body.facts,
        url=body.url,
        size="A5" if body.size.upper() == "A5" else "A4",
    )
    pdf = await documents.render_pdf(document)
    return Response(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="niroo-{body.hire_id}.pdf"'},
    )


class RenderIn(BaseModel):
    html: str = Field(min_length=1, max_length=2_000_000)
    file_name: str = Field(default="niroo.pdf", max_length=120, pattern=r"^[\w.-]+\.pdf$")


@router.post("/documents/render", response_class=Response)
async def render(body: RenderIn, _: Api) -> Response:
    pdf = await documents.render_pdf(body.html)
    return Response(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{body.file_name}"'},
    )


def _tenant(key: str, business: str | None) -> None:
    if not business or not key.startswith(f"{business}--"):
        raise Problem(404, "not-found")


def object_key(key: str) -> str:
    return key.replace("--", "/")


@router.post("/files", status_code=status.HTTP_201_CREATED)
async def upload(
    request: Request,
    _: Api,
    file: Annotated[UploadFile, File()],
    candidate_id: Annotated[str, Form(min_length=1, max_length=40)],
    kind: Annotated[Literal["cv", "certificate", "voice", "forward"], Form()] = "cv",
    x_niroo_business: Annotated[str | None, Header()] = None,
) -> dict[str, Any]:
    rt = runtime_of(request)
    if not x_niroo_business:
        raise Problem(422, "validation-error", "X-Niroo-Business is required")
    content = await file.read()
    if len(content) > rt.settings.max_file_bytes:
        raise Problem(
            413,
            "media-too-large",
            f"Files can be up to {rt.settings.max_file_bytes // 1_048_576} MB.",
        )
    content_type = file.content_type or mimetypes.guess_type(file.filename or "")[0] or ""
    extension = FILE_TYPES.get(content_type)
    if extension is None or not content.startswith(MAGIC[extension]):
        raise Problem(422, "validation-error", "Only PDF, DOCX or image files are accepted.")
    key = f"{x_niroo_business}--{candidate_id}--{new_id('f')}{extension}"
    await rt.storage.put(object_key(key), content, content_type)
    extraction: dict[str, Any] | None = None
    if rt.settings.parse_documents and kind == "cv":
        extraction = await parse(rt, content, file.filename or "cv", content_type, x_niroo_business)
    return {
        "key": key,
        "size": len(content),
        "content_type": content_type,
        "extraction": extraction,
    }


async def parse(
    rt: Runtime, content: bytes, name: str, content_type: str, business: str
) -> dict[str, Any] | None:
    if not rt.settings.resana:
        return await cv.read(rt.ai, content, content_type)
    try:
        uploaded = await rt.platform.upload_file(
            content=content, name=name, content_type=content_type, tenant=business
        )
        file_id = str(uploaded["id"])
        parsed = await rt.platform.parse_document(file_id=file_id)
        await rt.platform.delete_file(file_id)
    except (PlatformError, PlatformUnavailable) as exc:
        log.warning("files.parse_unavailable", error=type(exc).__name__)
        return None
    fields: dict[str, Any] = parsed.get("fields") or {}
    return {
        name: value.get("value") if isinstance(value, dict) else value
        for name, value in fields.items()
        if not isinstance(value, dict) or float(value.get("confidence", 1)) >= 0.5
    }


@router.get("/files/{key}/url")
async def file_url(
    key: str, request: Request, _: Api, x_niroo_business: Annotated[str | None, Header()] = None
) -> dict[str, Any]:
    rt = runtime_of(request)
    _tenant(key, x_niroo_business)
    if not await rt.storage.exists(object_key(key)):
        raise Problem(404, "not-found")
    ttl = rt.settings.file_url_ttl
    return {"url": await rt.storage.url(object_key(key), ttl), "expires_in": ttl}


@router.delete("/files/{key}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_file(
    key: str, request: Request, _: Api, x_niroo_business: Annotated[str | None, Header()] = None
) -> None:
    rt = runtime_of(request)
    _tenant(key, x_niroo_business)
    await rt.storage.delete(object_key(key))
