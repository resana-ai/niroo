from typing import Any

import httpx
import pytest

from niroo_api.db import tenant_session
from niroo_api.models import Business, BusinessMember, PendingAction
from niroo_common.testing import OWNER_SCOPES

from ..conftest import KEYS, Flow

pytestmark = pytest.mark.integration


def signed_in(
    user: str,
    business: str,
    verified: bool | None,
    *,
    phone_scope: bool = True,
    actor: str = "user",
) -> dict[str, str]:
    extra: dict[str, Any] = {"phone_number_verified": verified} if verified is not None else {}
    token = KEYS.token(
        user,
        azp="niroo-web",
        actor=actor,
        resana_actor=actor,
        scope=OWNER_SCOPES + (" phone" if phone_scope else ""),
        **extra,
    )
    return {"Authorization": f"Bearer {token}", "X-Resana-Org": business}


async def test_owner_refresh_updates_only_the_owner_phone_assertion(flow: Flow) -> None:
    owner = "usr_phone_refresh"
    biz, _ = await flow.business(owner, phone_number_verified=False)
    helper = "usr_phone_helper"
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        session.add(
            BusinessMember(
                id="mem_phone_helper",
                tenant_id=biz,
                business_id=biz,
                resana_user_id=helper,
                display_name="Helper",
                role="delegate",
                powers=["publish"],
            )
        )

    for headers in (
        signed_in(helper, biz, True),
        signed_in(owner, biz, True, actor="agent"),
        signed_in(owner, biz, True, phone_scope=False),
    ):
        response = await flow.http.get("/v1/business", headers=headers)
        assert response.status_code == 200
        assert response.json()["verified_phone"] is False

    current = signed_in(owner, biz, True)
    profile = await flow.http.get("/v1/business", headers=current)
    assert profile.json()["verified_phone"] is True
    for headers in (
        current,
        signed_in(helper, biz, False),
        signed_in(owner, biz, None),
        signed_in(owner, biz, False, phone_scope=False),
    ):
        retained = await flow.http.get("/v1/business", headers=headers)
        assert retained.json()["verified_phone"] is True
        assert retained.headers["etag"] == profile.headers["etag"]

    cleared = await flow.http.get("/v1/business", headers=signed_in(owner, biz, False))
    assert cleared.json()["verified_phone"] is False
    assert cleared.headers["etag"] != profile.headers["etag"]
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        assert (await session.get_one(Business, biz)).verified_phone is False


async def test_core_business_creation_needs_the_phone_scope_and_a_boolean(flow: Flow) -> None:
    for user, scope, assertion, expected in (
        ("usr_phone_new", "phone", True, True),
        ("usr_phone_unscope", "profile", True, False),
        ("usr_phone_unknown", "phone", "false", False),
    ):
        _, headers = await flow.business(
            user,
            scope=f"{OWNER_SCOPES} {scope}",
            azp="niroo-web",
            resana_actor="user",
            phone_number=None,
            phone_number_verified=assertion,
        )
        profile = await flow.http.get("/v1/business", headers=headers)
        assert profile.json()["verified_phone"] is expected
        me = await flow.http.get("/v1/me", headers=headers)
        assert me.json()["user"]["phone_verified"] is expected


async def test_publish_retries_after_first_verification(flow: Flow) -> None:
    await _publish_after_verification(flow, previously_verified=False)


async def test_publish_rechecks_a_previously_verified_phone(flow: Flow) -> None:
    await _publish_after_verification(flow, previously_verified=True)


async def _publish_after_verification(flow: Flow, *, previously_verified: bool) -> None:
    owner = "usr_phone_publish"
    biz, headers = await flow.business(owner, phone_number_verified=previously_verified)
    intake = await flow.intake(headers)
    action = intake["pending_action_id"]
    reference = f"apr_{biz}"
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        card = await session.get_one(PendingAction, action)
        card.approval_request_id = reference

    flow.runtime.settings.platform = "resana"
    assert flow.siblings.router is not None
    decision = flow.siblings.router.post(
        f"{flow.runtime.platform.base_url}/approvals/{reference}/decision"
    ).mock(return_value=httpx.Response(200, json={"status": "decided"}))
    blocked = await flow.decide(signed_in(owner, biz, False), action)
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "NIROO_PHONE_NOT_VERIFIED"
    assert not decision.called
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        card = await session.get_one(PendingAction, action)
        assert card.status == "pending"
        assert card.decided_by is None
        assert card.executed_at is None

    refreshed = signed_in(owner, biz, True)
    approved = await flow.decide(refreshed, action)
    assert approved.status_code == 200
    assert approved.json()["executed"] is True
    assert (await flow.decide(refreshed, action)).status_code == 200
    assert decision.call_count == 1
    async with tenant_session(flow.runtime.sessionmaker, biz) as session:
        assert (await session.get_one(Business, biz)).verified_phone is True
        assert (await session.get_one(PendingAction, action)).decided_by == owner
