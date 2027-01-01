from datetime import UTC, datetime, tzinfo

import pytest

from niroo_api.services import context

from ..conftest import Flow

pytestmark = [pytest.mark.anyio, pytest.mark.integration]


@pytest.mark.parametrize("hours", ["Saturday 4 to 7 pm, tomorrow off", "شنبه ۴ تا ۶، فردا نیستم"])
@pytest.mark.parametrize(("minute", "day_off"), [(29, "2029-01-01"), (30, "2029-01-02")])
async def test_tomorrow_follows_the_local_interview_day(
    flow: Flow, monkeypatch: pytest.MonkeyPatch, hours: str, minute: int, day_off: str
) -> None:
    _, headers = await flow.business()
    url = "/v1/settings/availability"
    saved = await flow.http.put(url, headers=headers, json={"exceptions": ["2029-01-12"]})
    assert saved.status_code == 200, saved.text

    class Clock:
        @staticmethod
        def now(tz: tzinfo) -> datetime:
            return datetime(2028, 12, 31, 20, minute, tzinfo=UTC).astimezone(tz)

    monkeypatch.setattr(context, "datetime", Clock)
    body = {"text": hours, "expected_version": saved.json()["version"]}
    preview = await flow.http.put(url, headers=headers, json={**body, "confirm": False})
    assert preview.status_code == 200, preview.text
    assert preview.json()["timezone"] == "Asia/Tehran"
    assert preview.json()["exceptions"] == [day_off, "2029-01-12"]
    assert (await flow.http.get(url, headers=headers)).json() == saved.json()

    confirmed = await flow.http.put(url, headers=headers, json={**body, "confirm": True})
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["weekly_slots"] == preview.json()["weekly_slots"]
    assert confirmed.json()["exceptions"] == preview.json()["exceptions"]
    assert (await flow.http.get(url, headers=headers)).json() == confirmed.json()
