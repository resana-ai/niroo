"""Manager assignments, full-stock filtering and tenant boundaries."""

import asyncio

import pytest

from niroo_api.db import tenant_session
from niroo_api.mcp.tools import server
from niroo_api.models import BusinessMember, HireProject
from niroo_api.runtime import Runtime
from niroo_common.ids import new_id

from ..conftest import Flow, agent_headers, owner_headers
from .test_mcp import call
from .test_search import stock

pytestmark = pytest.mark.integration


async def test_project_manager(flow: Flow, runtime: Runtime) -> None:
    biz, headers = await flow.business("usr_supervisor")
    other, stranger = await flow.business("usr_outside")
    rows = await stock(runtime, biz, 148, last={"role_title": "Cashier 0", "city": "شیراز"})
    target = rows["last"]
    await stock(runtime, other, 1)
    member, viewer, outside = (new_id("mem") for _ in range(3))
    for tenant, key, role in (
        (biz, member, "delegate"),
        (biz, viewer, "viewer"),
        (other, outside, "delegate"),
    ):
        async with tenant_session(runtime.sessionmaker, tenant) as session:
            session.add(
                BusinessMember(
                    id=key,
                    tenant_id=tenant,
                    business_id=tenant,
                    role=role,
                    display_name="کیمیا مدیر",
                    resana_user_id=f"usr_{key}",
                    powers=["project"] if role == "delegate" else [],
                )
            )

    path = f"/v1/hires/{target}"
    details = await flow.http.get(path, headers=headers)
    version = details.headers["etag"]
    body = {"manager_member_id": member}
    edit = {**headers, "If-Match": version}
    assert (await flow.http.patch(path, headers=headers, json=body)).status_code == 428
    assert (
        await flow.http.patch(
            path, headers={**owner_headers(f"usr_{member}", biz), "If-Match": version}, json=body
        )
    ).status_code == 403
    assert (
        await flow.http.patch(path, headers=edit, json={**body, "role_title": "Other"})
    ).status_code == 422
    for ineligible in [viewer, outside]:
        assert (
            await flow.http.patch(path, headers=edit, json={"manager_member_id": ineligible})
        ).status_code == 404
    agent = {**agent_headers("usr_supervisor", biz), "If-Match": version}
    assert (await flow.http.patch(path, headers=agent, json=body)).status_code == 403
    update = next(t for t in server._tool_manager.list_tools() if t.name == "update_hire")
    assert "manager_member_id" not in update.parameters["properties"]
    assigned = await flow.http.patch(path, headers=edit, json=body)
    assert assigned.status_code == 200, assigned.text
    assert assigned.json()["manager"] == {"id": member, "name": "کیمیا مدیر"}
    assert assigned.json()["role_title"] == "Cashier 0"
    assert (await flow.http.patch(path, headers=edit, json=body)).status_code == 412
    assert (await flow.http.get(path, headers=stranger)).status_code == 404
    found = await flow.http.get(
        "/v1/hires", headers=headers, params={"limit": 100, "page": 2, "state": "open"}
    )
    assert len(found.json()["items"]) == 49
    assert found.json()["items"][-1]["manager"] == assigned.json()["manager"]
    for term in ("شيراز", "كيميا", "مدیر cashier"):
        result = await flow.http.get("/v1/hires", headers=headers, params={"q": term})
        assert [item["id"] for item in result.json()["items"]] == [target]
    assert (await flow.http.get("/v1/hires?q=کیمیا", headers=stranger)).json()["total"] == 0

    selected = await call(flow, headers, "list_hires", q="مدیر cashier")
    assert [row["hire_id"] for row in selected["items"]] == [target]
    assert selected["items"][0]["city"] == "شیراز"
    assert "کیمیا" not in str(selected)
    linked = await call(flow, headers, "search_records", q="كيميا")
    assert [row["id"] for row in linked["items"]] == [target]
    assert "کیمیا" not in str(linked)
    assert (await call(flow, stranger, "search_records", q="كيميا"))["total"] == 0
    edit["If-Match"] = assigned.headers["etag"]
    cleared = await flow.http.patch(path, headers=edit, json={"manager_member_id": None})
    assert cleared.status_code == 200
    assert cleared.json()["manager"] is None
    edit["If-Match"] = cleared.headers["etag"]
    assert (await flow.http.patch(path, headers=edit, json=body)).status_code == 200
    member_path = f"/v1/business/members/{member}"
    for powers in ([], ["project"]):
        result = await flow.http.patch(member_path, headers=headers, json={"powers": powers})
        assert result.status_code == 200, result.text
    assert (await flow.http.get(path, headers=headers)).json()["manager"] is None
    assert (await flow.http.get("/v1/hires?q=کیمیا", headers=headers)).json()["total"] == 0
    async with tenant_session(runtime.sessionmaker, biz) as session:
        record = await session.get(HireProject, target)
        assert record
        assert record.role_title == "Cashier 0"
        assert record.manager_member_id is None
    edit["If-Match"] = (await flow.http.get(path, headers=headers)).headers["etag"]
    assert (await flow.http.patch(path, headers=edit, json=body)).status_code == 200
    assert (await flow.http.delete(member_path, headers=headers)).status_code == 204
    assert (await flow.http.get(path, headers=headers)).json()["manager"] is None


async def test_manager_race(flow: Flow, runtime: Runtime) -> None:
    biz, headers = await flow.business("usr_assignment_race")
    project = (await stock(runtime, biz, 0, target={}))["target"]
    choices = [new_id("mem"), new_id("mem")]
    async with tenant_session(runtime.sessionmaker, biz) as session:
        for key in choices:
            session.add(
                BusinessMember(
                    id=key,
                    tenant_id=biz,
                    business_id=biz,
                    role="delegate",
                    display_name="Manager",
                    resana_user_id=f"usr_{key}",
                    powers=["project"],
                )
            )
    path = f"/v1/hires/{project}"
    initial = await flow.http.get(path, headers=headers)
    edit = {**headers, "If-Match": initial.headers["etag"]}
    results = await asyncio.gather(
        *(flow.http.patch(path, headers=edit, json={"manager_member_id": key}) for key in choices)
    )
    assert sorted(r.status_code for r in results) == [200, 412]
    winner = next(r.json()["manager"] for r in results if r.status_code == 200)
    confirmed = await flow.http.get(path, headers=headers)
    assert confirmed.json()["manager"] == winner
    assert confirmed.json()["version"] == initial.json()["version"] + 1
