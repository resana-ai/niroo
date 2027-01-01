import pytest

from niroo_api.db import tenant_session
from niroo_api.models import HireProject

from ..conftest import INTAKE_ANSWERS, INTAKE_ANSWERS_FA, STORY, STORY_FA, Flow

pytestmark = [pytest.mark.anyio, pytest.mark.integration]


@pytest.mark.parametrize(
    ("story", "hours"),
    [(STORY, INTAKE_ANSWERS["hours"]), (STORY_FA, INTAKE_ANSWERS_FA["hours"])],
)
async def test_partial_edits_survive_the_next_answer(flow: Flow, story: str, hours: str) -> None:
    tenant, headers = await flow.business()
    created = await flow.http.post("/v1/hires", json={"text": story}, headers=headers)
    assert created.status_code == 201, created.text
    hire_id = created.json()["hire_id"]
    url = f"/v1/hires/{hire_id}"
    initial = await flow.http.get(url, headers=headers)
    history = initial.json()["intake"]["transcript"]
    assert initial.json()["intake"]["next_question"]["id"] == "hours"
    patch = {"headcount": 3, "area": "North Plaza", "must_have": ["Coffee preparation"]}
    version = {**headers, "If-Match": initial.headers["etag"]}
    edited = await flow.http.patch(url, json=patch, headers=version)
    assert edited.status_code == 200, edited.text
    stale = await flow.http.patch(url, json={"headcount": 2}, headers=version)
    assert stale.status_code == 412
    async with tenant_session(flow.runtime.sessionmaker, tenant) as session:
        hire = await session.get(HireProject, hire_id)
        assert hire is not None
        assert hire.intake["needs"] == hire.needs

    before = (await flow.http.get(url, headers=headers)).json()["intake"]
    assert before["transcript"] == history
    assert before["understood"]["area"] == patch["area"]
    assert before["understood"]["headcount"] == patch["headcount"]
    answer = await flow.http.post(f"{url}/intake", json={"answer": hours}, headers=headers)
    assert answer.status_code == 200, answer.text
    saved = (await flow.http.get(url, headers=headers)).json()
    assert {key: saved[key] for key in patch} == patch
    assert saved["intake"]["transcript"][: len(history)] == history
    assert saved["schedule"]["start"] == "16:00"


async def test_resume_uses_the_saved_facts_when_an_old_chat_snapshot_is_stale(flow: Flow) -> None:
    tenant, headers = await flow.business()
    created = await flow.http.post("/v1/hires", json={"text": STORY}, headers=headers)
    assert created.status_code == 201, created.text
    hire_id = created.json()["hire_id"]
    url = f"/v1/hires/{hire_id}"
    async with tenant_session(flow.runtime.sessionmaker, tenant) as session:
        hire = await session.get(HireProject, hire_id)
        assert hire is not None
        hire.headcount = 4
        hire.needs = {**hire.needs, "headcount": 4}

    current = (await flow.http.get(url, headers=headers)).json()
    assert current["intake"]["understood"]["headcount"] == 4
    response = await flow.http.post(
        f"{url}/intake", headers=headers, json={"answer": INTAKE_ANSWERS["hours"]}
    )
    assert response.status_code == 200, response.text
    assert (await flow.http.get(url, headers=headers)).json()["headcount"] == 4


@pytest.mark.parametrize(
    ("days", "times"),
    [("Monday and Tuesday", "14:00 to 19:00"), ("دوشنبه و سه‌شنبه", "۱۴:۰۰ تا ۱۹:۰۰")],
)
async def test_partial_schedule_edits_keep_unmentioned_parts(
    flow: Flow, days: str, times: str
) -> None:
    _, headers = await flow.business()
    created = await flow.http.post("/v1/hires", json={"text": STORY}, headers=headers)
    assert created.status_code == 201, created.text
    url = f"/v1/hires/{created.json()['hire_id']}"
    current = await flow.http.get(url, headers=headers)
    full = "Saturday to Thursday, 09:00 to 17:00, part-time"
    for hours, weekdays, start, end, shift in [
        (full, [0, 1, 2, 3, 4, 5], "09:00", "17:00", "morning"),
        (days, [2, 3], "09:00", "17:00", "morning"),
        (times, [2, 3], "14:00", "19:00", "evening"),
    ]:
        current = await flow.http.patch(
            url, headers={**headers, "If-Match": current.headers["etag"]}, json={"hours": hours}
        )
        assert current.status_code == 200, current.text
        schedule = current.json()["schedule"]
        assert schedule["days"] == weekdays
        assert schedule["start"] == start
        assert schedule["end"] == end
        assert schedule["shift"] == shift
        assert schedule["employment_type"] == "part_time"
    refreshed = (await flow.http.get(url, headers=headers)).json()
    assert refreshed["schedule"] == current.json()["schedule"]
    assert refreshed["intake"]["understood"]["schedule"] == refreshed["schedule"]["label"]


async def test_editing_the_upper_bound_to_zero_cannot_invert_the_pay_range(flow: Flow) -> None:
    _, headers = await flow.business()
    created = await flow.http.post("/v1/hires", json={"text": STORY}, headers=headers)
    assert created.status_code == 201, created.text
    url = f"/v1/hires/{created.json()['hire_id']}"
    current = await flow.http.get(url, headers=headers)
    saved = await flow.http.patch(
        url,
        headers={**headers, "If-Match": current.headers["etag"]},
        json={"salary_min": 120_000_000, "salary_max": 150_000_000},
    )
    assert saved.status_code == 200, saved.text
    invalid = await flow.http.patch(
        url, headers={**headers, "If-Match": saved.headers["etag"]}, json={"salary_max": 0}
    )
    assert invalid.status_code == 422
    refreshed = await flow.http.get(url, headers=headers)
    assert refreshed.headers["etag"] == saved.headers["etag"]
    assert refreshed.json()["salary"] == saved.json()["salary"]
