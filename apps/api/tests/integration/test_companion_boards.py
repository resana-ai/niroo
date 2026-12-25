"""On the Resana stack, Divar and the job boards are done by the browser the business paired in
Core: Niroo hands the approved ad over, the browser posts it with the business's own account,
reads its applicants into the hire and closes it when the hire ends. Nobody posts, pastes a
link or removes an ad by hand."""

import itertools
import json
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from asgi_lifespan import LifespanManager
from sqlalchemy import select

from niroo_api.db import tenant_session
from niroo_api.main import build_runtime, create_app
from niroo_api.models import Candidate, OutboundMessage, PendingAction, ProjectCredit, Publication
from niroo_api.runtime import Runtime
from niroo_common.bus import MemoryBus
from niroo_common.kv import MemoryKV
from niroo_testkit import KEYS

from ..conftest import Flow, Siblings, service_headers, settings_for

pytestmark = pytest.mark.integration

CORE = "http://core.test/platform/v1"
SITES = {"divar", "jobinja", "e-estekhdam", "karboom", "jobvision", "irantalent"}
OPEN = ("queued", "claimed")
AD = "https://divar.ir/v/barista-zand/AbCd123"
MANAGE = "https://divar.ir/my-divar/my-posts/AbCd123"
APPLICANTS = "https://divar.ir/my-divar/my-posts/AbCd123/applicants"
CV = "file_01JDQ3R8WZK5V0Y3B6N4M2X7TA"
PEOPLE = [
    {"name": "Sara Mohammadi", "phone": "09121112233", "external_id": "701"},
    {
        "name": "Reza Ahmadi",
        "phone": "09354445566",
        "profile_url": "https://divar.ir/applicant/88",
        "resume_file_id": CV,
        "resume_name": "reza.pdf",
        "resume_type": "application/pdf",
    },
    {"name": "X", "external_id": "703"},
]


class Companion:
    """Core's browser companion as Core answers it: tasks are queued once per idempotency
    key, a service sees the payload and the result, and only open tasks can be cancelled."""

    def __init__(self) -> None:
        self.tasks: dict[str, dict[str, Any]] = {}
        self.ids = itertools.count(1)
        self.deleted: list[str] = []

    def install(self, router: Any) -> None:
        router.post(f"{CORE}/companion/tasks").mock(side_effect=self._create)
        router.get(f"{CORE}/companion/tasks").mock(side_effect=self._list)
        router.get(url__regex=rf"^{CORE}/companion/tasks/ctk_\d+$").mock(side_effect=self._get)
        router.post(url__regex=rf"^{CORE}/companion/tasks/ctk_\d+/cancel$").mock(
            side_effect=self._cancel
        )
        router.get(f"{CORE}/companion/status").mock(
            return_value=httpx.Response(200, json={"devices": 1, "online": 1, "open_tasks": 0})
        )
        router.get(f"{CORE}/files/{CV}/url").mock(
            return_value=httpx.Response(200, json={"url": f"http://core.test/blob/{CV}?sig=1"})
        )
        router.get(f"http://core.test/blob/{CV}").mock(
            return_value=httpx.Response(200, content=b"%PDF-1.4 reza")
        )
        router.delete(f"{CORE}/files/{CV}").mock(side_effect=self._delete)
        router.route(host="core.test").mock(
            return_value=httpx.Response(404, json={"code": "CORE_NOT_FOUND"})
        )

    def _org(self, request: httpx.Request) -> str:
        org = request.headers.get("x-resana-org")
        assert org, "Core needs the company"
        return org

    def _create(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        org = self._org(request)
        if body["provider"] not in SITES:
            return httpx.Response(422, json={"detail": "not a site the companion knows"})
        for task in self.tasks.values():
            if task["org"] == org and task["idempotency_key"] == body["idempotency_key"]:
                return httpx.Response(201, json=self._view(task))
        task = {
            "id": f"ctk_{next(self.ids)}",
            "org": org,
            "product": "niroo",
            "status": "queued",
            "result": {},
            "error": None,
            **body,
        }
        self.tasks[task["id"]] = task
        return httpx.Response(201, json=self._view(task))

    def _view(self, task: dict[str, Any], *, full: bool = False) -> dict[str, Any]:
        shown = {k: v for k, v in task.items() if k not in ("payload", "result", "org")}
        if full:
            shown |= {"payload": task["payload"], "result": task["result"]}
        return shown

    def _list(self, request: httpx.Request) -> httpx.Response:
        org, ref = self._org(request), request.url.params.get("ref")
        open_only = request.url.params.get("open_only") == "true"
        items = [
            self._view(t)
            for t in reversed(self.tasks.values())
            if t["org"] == org
            and (ref is None or t["ref"] == ref)
            and (not open_only or t["status"] in OPEN)
        ]
        return httpx.Response(200, json={"items": items})

    def _get(self, request: httpx.Request) -> httpx.Response:
        task = self.tasks.get(request.url.path.rsplit("/", 1)[-1])
        if task is None or task["org"] != self._org(request):
            return httpx.Response(404, json={"code": "CORE_NOT_FOUND"})
        return httpx.Response(200, json=self._view(task, full=True))

    def _cancel(self, request: httpx.Request) -> httpx.Response:
        task = self.tasks[request.url.path.rsplit("/", 2)[-2]]
        if task["status"] in OPEN:
            task["status"] = "cancelled"
        return httpx.Response(200, json=self._view(task))

    def _delete(self, request: httpx.Request) -> httpx.Response:
        self.deleted.append(request.url.path.rsplit("/", 1)[-1])
        return httpx.Response(204)

    def only(self, ref: str, kind: str) -> dict[str, Any]:
        [task] = [t for t in self.tasks.values() if t["ref"] == ref and t["kind"] == kind]
        return task

    def of(self, ref: str, kind: str) -> list[dict[str, Any]]:
        return [t for t in self.tasks.values() if t["ref"] == ref and t["kind"] == kind]

    def finish(self, task: dict[str, Any], *, result: Any = None, error: str | None = None) -> None:
        task["status"] = "failed" if error else "done"
        task["result"], task["error"] = result or {}, error


@pytest.fixture
async def stack(database_url: str, siblings: Siblings) -> AsyncIterator[Flow]:
    on_stack = settings_for(database_url).model_copy(
        update={
            "platform": "resana",
            "platform_api_url": CORE,
            "client_id": "niroo-api",
            "core_register": False,
            "legacy_companion": True,
        }
    )
    async with httpx.AsyncClient() as http:
        rt: Runtime = build_runtime(
            on_stack, http=http, kv=MemoryKV(), publisher=MemoryBus(), verifier=KEYS.verifier()
        )
        app = create_app(on_stack, runtime=rt)
        async with (
            LifespanManager(app),
            httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c,
        ):
            yield Flow(c, rt, siblings)


@pytest.fixture
def core(stack: Flow) -> Companion:
    fake = Companion()
    assert stack.siblings.router is not None
    fake.install(stack.siblings.router)
    return fake


async def paid_business(stack: Flow, sub: str) -> tuple[str, dict[str, str]]:
    biz, headers = await stack.business(sub)
    async with tenant_session(stack.runtime.sessionmaker, biz) as session:
        for credit in (await session.scalars(select(ProjectCredit))).all():
            credit.kind = "purchase"
    return biz, headers


async def run(stack: Flow, biz: str) -> int:
    done = await stack.http.post(
        "/internal/v1/companion/run", headers=service_headers("niroo-sourcing", biz)
    )
    assert done.status_code == 200, done.text
    return int(done.json()["moved"])


async def boards(stack: Flow, hire_id: str, headers: dict[str, str]) -> dict[str, dict[str, Any]]:
    listed = await stack.http.get(f"/v1/hires/{hire_id}/publications", headers=headers)
    assert listed.status_code == 200, listed.text
    return {p["channel"]: p for p in listed.json()}


async def test_board_ads_are_posted_read_and_closed_by_the_paired_browser(
    stack: Flow, core: Companion
) -> None:
    biz, headers = await paid_business(stack, "usr_boards")
    body = await stack.intake(headers)
    hire_id = body["hire_id"]
    async with tenant_session(stack.runtime.sessionmaker, biz) as session:
        card = await session.get(PendingAction, body["pending_action_id"])
        assert card is not None
        assert {"divar", "jobinja", "e-estekhdam"} <= set(card.payload["channels"])
        assert card.payload["modes"]["divar"] == "companion"
        assert "boards" not in card.payload["channels"]
    approved = await stack.decide(headers, body["pending_action_id"])
    assert approved.status_code == 200, approved.text

    pubs = await boards(stack, hire_id, headers)
    divar, jobinja = pubs["divar"], pubs["jobinja"]
    assert (divar["mode"], divar["status"], divar["guide"]) == ("companion", "queued", None)
    assert core.tasks == {}

    assert await run(stack, biz) == 3
    posted = core.only(divar["id"], "publish_job")
    assert posted["provider"] == "divar"
    assert posted["idempotency_key"] == f"publish:{divar['id']}:0"
    job = posted["payload"]["job"]
    assert job["apply_url"].endswith(f"/j/{divar['tracking_code']}")
    assert job["apply_url"] in job["description"]
    assert (job["city"], job["remote_type"], job["company"], job["locale"]) == (
        "Shiraz",
        "onsite",
        "Café Naranj",
        "en",
    )
    assert job["salary"] is None or job["salary"]["currency"] == "IRR"
    assert job["careers_url"] != job["apply_url"]
    assert (await boards(stack, hire_id, headers))["divar"]["status"] == "publishing"
    assert await run(stack, biz) == 0

    core.finish(posted, result={"url": AD, "manage_url": MANAGE, "applicants_url": APPLICANTS})
    core.finish(
        core.only(jobinja["id"], "publish_job"), error="Sign in to Jobinja in this browser first"
    )
    assert await run(stack, biz) == 2
    pubs = await boards(stack, hire_id, headers)
    assert (pubs["divar"]["status"], pubs["divar"]["url"], pubs["divar"]["error"]) == (
        "published",
        AD,
        None,
    )
    assert pubs["divar"]["board_links"] == {"manage_url": MANAGE, "applicants_url": APPLICANTS}
    assert (pubs["jobinja"]["status"], pubs["jobinja"]["error"]) == (
        "failed",
        "Sign in to Jobinja in this browser first",
    )
    async with tenant_session(stack.runtime.sessionmaker, biz) as session:
        told = (
            await session.scalars(
                select(OutboundMessage).where(OutboundMessage.kind == "publish_failed")
            )
        ).all()
    assert any("Jobinja" in m.text for m in told)

    shown = await stack.http.get(f"/v1/hires/{hire_id}/companion", headers=headers)
    assert shown.status_code == 200, shown.text
    assert shown.json()["available"] is True
    assert {(t["provider"], t["status"]) for t in shown.json()["tasks"]} >= {
        ("divar", "done"),
        ("jobinja", "failed"),
    }

    assert await run(stack, biz) == 1
    sync = core.only(divar["id"], "sync_applicants")
    assert sync["payload"] == {"url": APPLICANTS, "publication_id": divar["id"]}
    core.finish(sync, result={"applicants": PEOPLE})
    assert await run(stack, biz) == 1
    async with tenant_session(stack.runtime.sessionmaker, biz) as session:
        found = (await session.scalars(select(Candidate).where(Candidate.source == "divar"))).all()
    assert sorted(c.full_name for c in found) == ["Reza Ahmadi", "Sara Mohammadi"]
    assert all(c.status == "new" for c in found)
    assert all((c.channel_identity_ref or "").startswith("board:") for c in found)
    assert all("0912" not in (c.channel_identity_ref or "") for c in found)
    reza = next(c for c in found if c.cv_file_key)
    assert reza.cv_file_name == "reza.pdf"
    assert core.deleted == [CV]
    assert (await boards(stack, hire_id, headers))["divar"]["synced_at"] is not None

    again = await stack.http.post(f"/v1/publications/{divar['id']}/sync", headers=headers)
    assert again.status_code == 202, again.text
    second = core.tasks[again.json()["task_id"]]
    assert second["kind"] == "sync_applicants"
    core.finish(second, result={"applicants": PEOPLE})
    assert await run(stack, biz) == 1
    async with tenant_session(stack.runtime.sessionmaker, biz) as session:
        assert (
            len((await session.scalars(select(Candidate).where(Candidate.source == "divar"))).all())
            == 2
        )
    refused = await stack.http.post(f"/v1/publications/{jobinja['id']}/sync", headers=headers)
    assert refused.status_code == 409, refused.text

    cancelled = await stack.http.post(f"/v1/hires/{hire_id}/cancel", headers=headers)
    assert cancelled.status_code == 200, cancelled.text
    pubs = await boards(stack, hire_id, headers)
    assert pubs["divar"]["status"] == "removing"
    assert pubs["e-estekhdam"]["status"] == "removing"
    assert await run(stack, biz) >= 2
    pubs = await boards(stack, hire_id, headers)
    assert pubs["e-estekhdam"]["status"] == "removed"
    assert [t["status"] for t in core.of(pubs["e-estekhdam"]["id"], "publish_job")] == ["cancelled"]
    assert pubs["jobinja"]["status"] == "removed"
    removal = core.only(divar["id"], "remove_job")
    assert removal["payload"]["url"] == MANAGE
    assert pubs["divar"]["error"] == "Waiting for your connected browser to close the ad on Divar."
    core.finish(removal, result={"closed": True})
    assert await run(stack, biz) == 1
    closed = (await boards(stack, hire_id, headers))["divar"]
    assert (closed["status"], closed["error"]) == ("removed", None)

    swept = await stack.http.post("/internal/v1/sweeps/run", headers=service_headers("niroo-agent"))
    assert swept.status_code == 200, swept.text
    assert "companion" in swept.json()


async def test_publish_ad_asks_the_owner_and_a_removed_board_ad_is_closed_by_the_browser(
    stack: Flow, core: Companion
) -> None:
    from .test_mcp import call

    biz, headers = await paid_business(stack, "usr_boards_mcp")
    body = await stack.intake(headers)
    hire_id = body["hire_id"]
    answer = await call(
        stack,
        headers,
        "publish_ad",
        hire_id=hire_id,
        channels=[{"channel": "karboom", "mode": "companion"}],
    )
    assert answer["status"] == "pending_approval"
    assert answer["approval_id"] == body["pending_action_id"]
    assert answer["channels"] == [{"channel": "karboom", "mode": "companion"}]
    approved = await stack.decide(headers, body["pending_action_id"])
    assert approved.status_code == 200, approved.text
    karboom = (await boards(stack, hire_id, headers))["karboom"]
    assert karboom["mode"] == "companion"

    assert await run(stack, biz) >= 1
    task = core.only(karboom["id"], "publish_job")
    core.finish(
        task,
        result={"url": "https://karboom.io/jobs/77", "manage_url": "https://karboom.io/panel/77"},
    )
    assert await run(stack, biz) >= 1
    assert (await boards(stack, hire_id, headers))["karboom"]["status"] == "published"

    removed = await stack.http.delete(f"/v1/publications/{karboom['id']}", headers=headers)
    assert removed.status_code == 204, removed.text
    assert (await boards(stack, hire_id, headers))["karboom"]["status"] == "removing"
    await run(stack, biz)
    closing = core.only(karboom["id"], "remove_job")
    assert closing["payload"]["url"] == "https://karboom.io/panel/77"
    core.finish(closing, error="The board asked for a code sent by SMS")
    await run(stack, biz)
    left = (await boards(stack, hire_id, headers))["karboom"]
    assert (left["status"], left["error"]) == ("removing", "The board asked for a code sent by SMS")
    await run(stack, biz)
    assert len(core.of(karboom["id"], "remove_job")) == 2


async def test_without_resana_boards_stay_guided_and_no_task_is_queued(
    flow: Flow, siblings: Siblings
) -> None:
    del siblings
    biz, headers = await flow.business("usr_boards_alone")
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        for credit in (await session.scalars(select(ProjectCredit))).all():
            credit.kind = "purchase"
    body = await flow.intake(headers)
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        card = await session.get(PendingAction, body["pending_action_id"])
        assert card is not None
        assert {"divar", "boards"} <= set(card.payload["channels"])
        assert card.payload["modes"]["divar"] == "guided_manual"
    approved = await flow.decide(headers, body["pending_action_id"])
    assert approved.status_code == 200, approved.text
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        rows = (
            await session.scalars(select(Publication).where(Publication.hire_id == body["hire_id"]))
        ).all()
    assert {p.channel: p.mode for p in rows if p.channel in ("divar", "boards")} == {
        "divar": "guided_manual",
        "boards": "guided_manual",
    }
    divar = (await boards(flow, body["hire_id"], headers))["divar"]
    assert divar["status"] == "awaiting_manual"
    assert divar["guide"]["link"]
    path = f"/v1/publications/{divar['id']}/mark-posted"
    for bad in ("javascript:alert(1)", "https://user:pass@example.org/listing"):
        assert (await flow.http.post(path, json={"url": bad}, headers=headers)).status_code == 422
    data = {"url": "https://example.org/listing"}
    first = await flow.http.post(path, json=data, headers=headers)
    retry = await flow.http.post(path, json=data, headers=headers)
    assert first.status_code == retry.status_code == 200
    assert retry.json()["posted_at"] == first.json()["posted_at"]
    removed = await flow.http.delete(f"/v1/publications/{divar['id']}", headers=headers)
    assert removed.status_code == 204
    assert (await flow.http.post(path, json=data, headers=headers)).status_code == 409
    added = await flow.http.post(
        f"/v1/hires/{body['hire_id']}/publications", json={"channel": "divar"}, headers=headers
    )
    assert added.status_code == 201
    assert (await flow.decide(headers, added.json()["id"])).status_code == 200
    again = (await boards(flow, body["hire_id"], headers))["divar"]
    assert again["status"] == "awaiting_manual"
    assert again["url"] is None
    assert again["guide"]["link"] == divar["guide"]["link"]


async def test_a_result_on_cores_bus_is_applied_at_once(stack: Flow, core: Companion) -> None:
    from niroo_api.events import handler
    from niroo_common.events import CloudEvent

    biz, headers = await paid_business(stack, "usr_boards_bus")
    body = await stack.intake(headers)
    approved = await stack.decide(headers, body["pending_action_id"])
    assert approved.status_code == 200, approved.text
    divar = (await boards(stack, body["hire_id"], headers))["divar"]
    await run(stack, biz)
    task = core.only(divar["id"], "publish_job")
    core.finish(task, result={"url": AD, "manage_url": MANAGE})
    data = {
        "task_id": task["id"],
        "product": "niroo",
        "provider": "divar",
        "kind": "publish_job",
        "ref": divar["id"],
        "status": "done",
        "error_code": None,
    }
    await handler(stack.runtime)(
        CloudEvent("core.companion.task_done", "resana/core", task["id"], data, tenant_id=biz)
    )
    live = (await boards(stack, body["hire_id"], headers))["divar"]
    assert (live["status"], live["url"]) == ("published", AD)
    await handler(stack.runtime)(
        CloudEvent(
            "core.companion.task_done",
            "resana/core",
            task["id"],
            {**data, "product": "kadr"},
            tenant_id=biz,
        )
    )
