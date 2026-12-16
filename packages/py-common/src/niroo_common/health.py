from collections.abc import Awaitable, Callable

from fastapi import APIRouter, Request, Response, status

Check = Callable[[Request], Awaitable[None]]


def health_router(*checks: Check) -> APIRouter:
    router = APIRouter(include_in_schema=False)

    @router.get("/livez")
    async def livez() -> dict[str, str]:
        return {"status": "ok"}

    @router.get("/readyz")
    async def readyz(request: Request, response: Response) -> dict[str, str]:
        if getattr(request.app.state, "draining", False):
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
            return {"status": "draining"}
        for check in checks:
            try:
                await check(request)
            except Exception:
                response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
                return {"status": "unavailable"}
        return {"status": "ok"}

    return router
