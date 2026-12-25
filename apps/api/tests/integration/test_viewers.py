import pytest
from sqlalchemy import select

from niroo_api.db import tenant_session
from niroo_api.models import OutboundMessage

from ..conftest import Flow, owner_headers, service_headers

pytestmark = pytest.mark.integration


async def invite_viewer(flow: Flow, headers: dict[str, str], name: str, sub: str) -> str:
    invited = await flow.http.post(
        "/v1/business/members", json={"display_name": name, "role": "viewer"}, headers=headers
    )
    assert invited.status_code == 201, invited.text
    assert invited.json()["member"]["role"] == "viewer"
    token = invited.json()["invite_url"].rsplit("/", 1)[1]
    preview = await flow.http.post(
        "/v1/business/members/invitation", json={"token": token}, headers=owner_headers(sub)
    )
    assert preview.status_code == 200, preview.text
    assert preview.json()["display_name"] == name
    assert preview.json()["role"] == "viewer"
    assert preview.json()["already_member"] is False
    accepted = await flow.http.post(
        "/v1/business/members/accept", json={"token": token}, headers=owner_headers(sub)
    )
    assert accepted.status_code == 200, accepted.text
    member_id: str = invited.json()["member"]["id"]
    return member_id


async def test_read_only_colleagues_see_everything_but_change_nothing(flow: Flow) -> None:
    biz, headers = await flow.business("usr_viewer_owner")
    hire_id, code = await flow.published(headers)
    applied = await flow.apply(code, "Hamid Rostami", phone="0912 555 0101")
    candidate_id = applied["conversation"].split(":", 1)[1]
    powered = await flow.http.post(
        "/v1/business/members",
        json={"display_name": "Nasrin", "role": "viewer", "powers": ["publish"]},
        headers=headers,
    )
    assert powered.status_code == 422
    member_id = await invite_viewer(flow, headers, "Nasrin", "usr_viewer")
    viewer = owner_headers("usr_viewer", biz)

    me = (await flow.http.get("/v1/me", headers=owner_headers("usr_viewer"))).json()
    assert [(b["business_id"], b["role"], b["powers"]) for b in me["businesses"]] == [
        (biz, "viewer", [])
    ]
    assert (await flow.http.get("/v1/hires", headers=viewer)).status_code == 200
    seen = await flow.http.get(f"/v1/candidates/{candidate_id}", headers=viewer)
    assert seen.status_code == 200, seen.text
    assert seen.json()["display_name"] == "Hamid R."
    assert seen.json()["phone"] is None
    owner_view = (await flow.http.get(f"/v1/candidates/{candidate_id}", headers=headers)).json()
    assert owner_view["phone"] == "+989125550101"

    current = await flow.http.get(f"/v1/hires/{hire_id}", headers=viewer)
    for method, path, body in (
        ("POST", "/v1/hires", {"text": "I need a cashier"}),
        ("POST", f"/v1/candidates/{candidate_id}/decisions", {"type": "reject"}),
        ("POST", f"/v1/hires/{hire_id}/pause", None),
        ("PATCH", f"/v1/hires/{hire_id}", {"show_salary": False}),
        ("POST", "/v1/exports", {"kind": "candidates", "hire_id": hire_id, "format": "csv"}),
        ("POST", "/v1/business/members", {"display_name": "Someone", "role": "viewer"}),
    ):
        refused = await flow.http.request(
            method,
            path,
            json=body,
            headers={**viewer, "If-Match": current.headers.get("etag", '"1"')},
        )
        assert refused.status_code == 403, (path, refused.text)
        assert refused.json()["detail"] == (
            "Read-only colleagues can look but not change anything."
        )
    quiet = await flow.http.patch(
        "/v1/settings/notifications", json={"digest_enabled": False}, headers=viewer
    )
    assert quiet.status_code == 200, quiet.text
    assert quiet.json()["digest_enabled"] is False

    granted = await flow.http.patch(
        f"/v1/business/members/{member_id}", json={"powers": ["message"]}, headers=headers
    )
    assert granted.status_code == 409
    removed = await flow.http.delete(f"/v1/business/members/{member_id}", headers=headers)
    assert removed.status_code == 204
    assert (await flow.http.get("/v1/hires", headers=viewer)).status_code == 403


async def test_viewers_are_free_but_limited_and_only_get_informational_messages(
    flow: Flow,
) -> None:
    biz, headers = await flow.business("usr_viewer_many")
    for index in range(5):
        await invite_viewer(flow, headers, f"Colleague {index}", f"usr_viewer_{index}")
    sixth = await flow.http.post(
        "/v1/business/members", json={"display_name": "One more", "role": "viewer"}, headers=headers
    )
    assert sixth.status_code == 409
    delegate = await flow.http.post(
        "/v1/business/members", json={"display_name": "Approver"}, headers=headers
    )
    assert delegate.status_code == 402

    await flow.intake(headers)
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        approval = await session.scalar(
            select(OutboundMessage.id).where(OutboundMessage.kind == "approval")
        )
    assert approval is not None
    agent = service_headers("niroo-chat", biz)
    card = (await flow.http.get(f"/internal/v1/outbound/{approval}", headers=agent)).json()
    roles = [r["role"] for r in card["target"]["recipients"]]
    assert roles == ["owner"]


async def test_invite_links_are_previewed_used_once_and_never_join_twice(flow: Flow) -> None:
    biz, headers = await flow.business("usr_invite_owner")
    invited = await flow.http.post(
        "/v1/business/members", json={"display_name": "Parisa", "role": "viewer"}, headers=headers
    )
    token = invited.json()["invite_url"].rsplit("/", 1)[1]
    assert invited.json()["member"]["business_id"] == biz

    own = await flow.http.post(
        "/v1/business/members/invitation",
        json={"token": token},
        headers=owner_headers("usr_invite_owner"),
    )
    assert own.status_code == 200, own.text
    assert own.json()["business_id"] == biz
    assert own.json()["already_member"] is True
    refused = await flow.http.post(
        "/v1/business/members/accept",
        json={"token": token},
        headers=owner_headers("usr_invite_owner"),
    )
    assert refused.status_code == 409
    assert refused.json()["detail"] == "You're already part of this business on Niroo."

    joined = await flow.http.post(
        "/v1/business/members/accept", json={"token": token}, headers=owner_headers("usr_parisa")
    )
    assert joined.status_code == 200, joined.text
    assert joined.json()["business_id"] == biz
    for path in ("/v1/business/members/invitation", "/v1/business/members/accept"):
        reused = await flow.http.post(
            path, json={"token": token}, headers=owner_headers("usr_someone_else")
        )
        assert reused.status_code == 410, (path, reused.text)
    members = (await flow.http.get("/v1/business/members", headers=headers)).json()
    assert ("Parisa", "viewer", "active") in [
        (m["display_name"], m["role"], m["status"]) for m in members
    ]
