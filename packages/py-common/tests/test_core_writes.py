import json
from typing import Any

import httpx
import pytest

from niroo_common.platform import PlatformClient

pytestmark = pytest.mark.anyio


class Tokens:
    async def token(self, audience: str, scope: str = "") -> str:
        return "t"


async def test_reports_and_consents_carry_the_key_core_requires() -> None:
    sent: list[dict[str, Any]] = []

    def answer(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        if not request.headers.get("idempotency-key"):
            return httpx.Response(422, json={"detail": "Idempotency-Key: field required"})
        return httpx.Response(200, json={"id": "grt_1"})

    tokens: Any = Tokens()
    async with httpx.AsyncClient(transport=httpx.MockTransport(answer)) as http:
        core = PlatformClient(
            base_url="http://core/platform/v1", tokens=tokens, audience="platform", http=http
        )
        assert await core.render(template="niroo/report", html="<p>x</p>", file_name="r.pdf")
        grant = await core.grant(
            candidate_id="cnd_1", phone="+989120000000", purpose="niroo.screening", tenant="org_1"
        )
    assert grant["id"] == "grt_1"
    # a subject without a kind would be read as a Resana user, who does not exist
    assert sent[1]["subject"] == "candidate:niroo:cnd_1"
    assert sent[1]["contact"] == "+989120000000"
