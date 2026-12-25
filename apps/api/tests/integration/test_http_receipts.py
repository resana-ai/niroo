"""Concurrent submissions of a hiring project must spend a single project credit."""

import asyncio
import os
from uuid import uuid4

import pytest
from redis.asyncio import Redis

from ..conftest import Flow

pytestmark = pytest.mark.integration


async def test_retry_creates_only_one_project(flow: Flow) -> None:
    await check_project(flow)


async def test_retry_on_valkey(flow: Flow) -> None:
    port = os.environ.get("NIROO_TEST_VALKEY_PORT")
    if not port:
        pytest.skip("Requires disposable Valkey on loopback")
    async with Redis(host="127.0.0.1", port=int(port)) as redis:
        previous = flow.runtime.kv
        try:
            flow.runtime.kv = redis
            await check_project(flow)
        finally:
            flow.runtime.kv = previous


async def check_project(flow: Flow) -> None:
    _, headers = await flow.business("usr_receipt_" + uuid4().hex[:6])
    key = "project-" + "x" * 120 + uuid4().hex
    keyed = {**headers, "Idempotency-Key": key}
    path = "/v1/hires"
    body = {"text": "I need a barista"}
    assert (await flow.http.post(path, json={}, headers=keyed)).status_code == 422
    results = await asyncio.gather(
        *(flow.http.post(path, json=body, headers=keyed) for _ in range(6))
    )
    assert all(r.status_code in {201, 409} for r in results)
    [created] = [
        r for r in results if r.status_code == 201 and "idempotent-replayed" not in r.headers
    ]
    replay = await flow.http.post(path, json=body, headers=keyed)
    assert replay.headers["idempotent-replayed"] == "true"
    assert replay.json()["hire_id"] == created.json()["hire_id"]
    changed = await flow.http.post(path + "?different=1", json=body, headers=keyed)
    assert changed.status_code == 422
    other = {**headers, "Idempotency-Key": key + "b"}
    second = await flow.http.post(path, json=body, headers=other)
    assert "idempotent-replayed" not in second.headers
    assert second.status_code == 402 or second.json()["hire_id"] != created.json()["hire_id"]
