import pytest

from niroo_testkit import owner_headers

from ..conftest import Flow

pytestmark = pytest.mark.integration


async def test_autonomy_notifications_and_calendar_round_trip(flow: Flow) -> None:
    _, headers = await flow.business()
    autonomy = (await flow.http.get("/v1/settings/autonomy", headers=headers)).json()
    assert autonomy["profile"] == "act_with_approval"
    changed = await flow.http.put(
        "/v1/settings/autonomy",
        json={**autonomy, "profile": "suggest", "quiet_hours": {"start": "22:00", "end": "07:30"}},
        headers=headers,
    )
    assert changed.status_code == 200, changed.text
    again = (await flow.http.get("/v1/settings/autonomy", headers=headers)).json()
    assert again["profile"] == "suggest"
    assert again["quiet_hours"] == {"start": "22:00", "end": "07:30"}

    patched = await flow.http.patch(
        "/v1/settings/notifications",
        json={"digest_at": "08:30", "digest_enabled": False, "quiet_start": "23:00"},
        headers=headers,
    )
    assert patched.status_code == 200, patched.text
    notifications = (await flow.http.get("/v1/settings/notifications", headers=headers)).json()
    assert notifications["digest_at"] == "08:30"
    assert notifications["digest_enabled"] is False
    assert notifications["quiet_start"] == "23:00"

    calendar = await flow.http.put(
        "/v1/settings/calendar", json={"connection_id": "cal_google_1"}, headers=headers
    )
    assert calendar.status_code == 200, calendar.text
    assert (await flow.http.get("/v1/settings/calendar", headers=headers)).json() == {
        "connection_id": "cal_google_1"
    }


async def test_free_hours_from_text_slots_and_days_off(flow: Flow) -> None:
    _, headers = await flow.business()
    empty = (await flow.http.get("/v1/settings/availability", headers=headers)).json()
    assert empty["weekly_slots"] == []
    unclear = await flow.http.put(
        "/v1/settings/availability", json={"text": "whenever really"}, headers=headers
    )
    assert unclear.status_code == 422
    explicit = await flow.http.put(
        "/v1/settings/availability",
        json={
            "weekly_slots": [{"weekday": 0, "start": "10:00", "end": "13:00"}],
            "exceptions": ["2026-12-01"],
            "session_minutes": 45,
            "gap_minutes": 15,
        },
        headers=headers,
    )
    assert explicit.status_code == 200, explicit.text
    body = explicit.json()
    assert body["weekly_slots"] == [{"weekday": 0, "start": "10:00", "end": "13:00"}]
    assert body["session_minutes"] == 45
    assert "2026-12-01" in body["exceptions"]
    spoken = await flow.http.put(
        "/v1/settings/availability",
        json={"text": "Saturdays and Mondays 4 to 7 pm, but not Monday the 12th"},
        headers=headers,
    )
    assert spoken.status_code == 200, spoken.text
    assert {s["weekday"] for s in spoken.json()["weekly_slots"]} == {0, 2}
    memory = (await flow.http.get("/v1/memory", headers=headers)).json()
    assert memory
    forgotten = await flow.http.delete(f"/v1/memory/{memory[0]['id']}", headers=headers)
    assert forgotten.status_code == 204
    assert len((await flow.http.get("/v1/memory", headers=headers)).json()) == len(memory) - 1


async def test_message_templates_are_validated(flow: Flow) -> None:
    _, headers = await flow.business()
    current = (await flow.http.get("/v1/settings/templates", headers=headers)).json()
    kinds = {t["kind"] for t in current["items"]}
    assert {"ack", "reviewing", "reject"} <= kinds
    broken = [
        {**t, "body": "Hello {nickname}, thanks!"} if t["kind"] == "ack" else t
        for t in current["items"]
    ]
    refused = await flow.http.put(
        "/v1/settings/templates", json={"tone": "formal", "items": broken}, headers=headers
    )
    assert refused.status_code == 422
    assert "ack" in refused.json()["problems"]
    edited = [
        {**t, "body": t["body"] + " Have a lovely day.", "approved_for_auto": True}
        for t in current["items"]
    ]
    saved = await flow.http.put(
        "/v1/settings/templates", json={"tone": "formal", "items": edited}, headers=headers
    )
    assert saved.status_code == 200, saved.text
    result = saved.json()
    assert result["tone"] == "formal"
    auto = {t["kind"] for t in result["items"] if t["approved_for_auto"]}
    assert auto <= {"ack", "reviewing"}
    assert all(t["body"].endswith("Have a lovely day.") for t in result["items"])


async def test_business_details_need_if_match(flow: Flow) -> None:
    _, headers = await flow.business()
    current = await flow.http.get("/v1/business", headers=headers)
    missing = await flow.http.patch("/v1/business", json={"size": "6-10"}, headers=headers)
    assert missing.status_code == 428
    changed = await flow.http.patch(
        "/v1/business",
        json={"size": "6-10", "address": "12 Zand Street, Shiraz"},
        headers={**headers, "If-Match": current.headers["etag"]},
    )
    assert changed.status_code == 200, changed.text
    assert changed.json()["address"] == "12 Zand Street, Shiraz"
    me = (await flow.http.get("/v1/me", headers=headers)).json()
    assert me["businesses"]


async def test_plus_owners_invite_limit_and_remove_delegates(flow: Flow) -> None:
    biz, headers = await flow.business()
    free = await flow.http.post(
        "/v1/business/members",
        json={"display_name": "Maryam", "powers": ["publish"]},
        headers=headers,
    )
    assert free.status_code == 402
    await flow.pay(headers, "plus")
    invited = await flow.http.post(
        "/v1/business/members",
        json={"display_name": "Maryam", "powers": ["publish", "message"]},
        headers=headers,
    )
    assert invited.status_code == 201, invited.text
    token = invited.json()["invite_url"].rsplit("/", 1)[1]
    helper = owner_headers("usr_maryam")
    accepted = await flow.http.post(
        "/v1/business/members/accept", json={"token": token}, headers=helper
    )
    assert accepted.status_code == 200, accepted.text
    reused = await flow.http.post(
        "/v1/business/members/accept", json={"token": token}, headers=helper
    )
    assert reused.status_code == 410
    member_id = invited.json()["member"]["id"]
    delegate = owner_headers("usr_maryam", biz)
    blocked = await flow.http.post(
        "/v1/business/members", json={"display_name": "Someone"}, headers=delegate
    )
    assert blocked.status_code == 403
    limited = await flow.http.patch(
        f"/v1/business/members/{member_id}", json={"powers": ["message"]}, headers=headers
    )
    assert limited.status_code == 200, limited.text
    assert limited.json()["powers"] == ["message"]
    members = (await flow.http.get("/v1/business/members", headers=headers)).json()
    owner = next(m for m in members if m["role"] == "owner")
    untouchable = await flow.http.delete(f"/v1/business/members/{owner['id']}", headers=headers)
    assert untouchable.status_code == 409
    removed = await flow.http.delete(f"/v1/business/members/{member_id}", headers=headers)
    assert removed.status_code == 204
    gone = await flow.http.get("/v1/hires", headers=delegate)
    assert gone.status_code == 403


async def test_owners_connect_their_own_channel_once_the_bot_is_admin(flow: Flow) -> None:
    _, headers = await flow.business("usr_channel")
    connected = await flow.http.post(
        "/v1/channels",
        json={"platform": "telegram", "handle": "@narenj_jobs", "title": "Narenj jobs"},
        headers=headers,
    )
    assert connected.status_code == 201, connected.text
    channel = connected.json()
    assert (channel["platform"], channel["handle"], channel["title"]) == (
        "telegram",
        "narenj_jobs",
        "Narenj jobs",
    )
    assert channel["bot_is_admin"] is True
    again = await flow.http.post(
        "/v1/channels", json={"platform": "telegram", "handle": "narenj_jobs"}, headers=headers
    )
    assert again.json()["id"] == channel["id"]
    listed = (await flow.http.get("/v1/channels", headers=headers)).json()
    assert [c["id"] for c in listed] == [channel["id"]]
    removed = await flow.http.delete(f"/v1/channels/{channel['id']}", headers=headers)
    assert removed.status_code == 204
    assert (await flow.http.get("/v1/channels", headers=headers)).json() == []


async def test_availability_preview_is_read_only_and_round_trips_exactly(flow: Flow) -> None:
    _, headers = await flow.business()
    url = "/v1/settings/availability"
    first = await flow.http.put(
        url,
        json={
            "weekly_slots": [{"weekday": 1, "start": "11:00", "end": "11:45"}],
            "exceptions": ["2031-09-03"],
        },
        headers=headers,
    )
    assert first.status_code == 200
    original = first.json()
    proposal = {
        "weekly_slots": [{"weekday": 2, "start": "09:00", "end": "17:00"}],
        "session_minutes": 45,
        "gap_minutes": 0,
    }
    preview = await flow.http.put(url, json={**proposal, "confirm": False}, headers=headers)
    assert preview.status_code == 200
    body = preview.json()
    assert not body["confirmed"]
    assert body["version"] == original["version"]
    assert body["exceptions"] == original["exceptions"]
    assert {k: body[k] for k in proposal} == proposal
    assert (await flow.http.get(url, headers=headers)).json() == original

    spoken = await flow.http.put(
        url, json={"text": "Saturday 4 to 7 pm", "confirm": False}, headers=headers
    )
    assert spoken.status_code == 200
    assert (await flow.http.get(url, headers=headers)).json() == original
    seen = spoken.json()
    assert seen["weekly_slots"]
    assert seen["exceptions"] == original["exceptions"]
    selected = {
        k: seen[k] for k in ("weekly_slots", "exceptions", "session_minutes", "gap_minutes")
    }
    saved = await flow.http.put(url, json={**selected, "confirm": True}, headers=headers)
    assert saved.status_code == 200
    updated = (await flow.http.get(url, headers=headers)).json()
    assert updated == saved.json()
    assert updated["version"] == original["version"] + 1
    assert {k: updated[k] for k in selected} == selected


async def test_invalid_availability_never_changes_saved_hours(flow: Flow) -> None:
    _, headers = await flow.business()
    url = "/v1/settings/availability"
    original = (await flow.http.get(url, headers=headers)).json()
    slot = {"weekday": 0, "start": "09:00", "end": "11:00"}
    for slots in (
        [{**slot, "end": "25:00"}],
        [{**slot, "start": "09:61"}],
        [{**slot, "end": "09:00"}],
        [slot, {**slot, "start": "10:00", "end": "11:30"}],
    ):
        for confirm in (False, True):
            response = await flow.http.put(
                url, json={"weekly_slots": slots, "confirm": confirm}, headers=headers
            )
            assert response.status_code == 422
        assert (await flow.http.get(url, headers=headers)).json() == original

    # Back-to-back slots are valid.
    saved = await flow.http.put(
        url,
        json={"weekly_slots": [slot, {**slot, "start": "11:00", "end": "13:00"}]},
        headers=headers,
    )
    assert saved.status_code == 200


async def test_stale_and_concurrent_hours_need_new_review(flow: Flow) -> None:
    import asyncio

    _, headers = await flow.business()
    url = "/v1/settings/availability"
    proposal = {
        "weekly_slots": [{"weekday": 1, "start": "09:00", "end": "11:00"}],
        "confirm": False,
    }
    before = (await flow.http.put(url, headers=headers, json=proposal)).json()
    commits = [
        {
            **proposal,
            "session_minutes": minutes,
            "expected_version": before["version"],
            "confirm": True,
        }
        for minutes in (20, 30)
    ]
    first, second = await asyncio.gather(
        *(flow.http.put(url, headers=headers, json=body) for body in commits)
    )
    assert sorted([first.status_code, second.status_code]) == [200, 412]
    saved = (await flow.http.get(url, headers=headers)).json()
    assert saved["version"] == before["version"] + 1
    stale = await flow.http.put(url, headers=headers, json=commits[0])
    assert stale.status_code == 412
    assert (await flow.http.get(url, headers=headers)).json() == saved
