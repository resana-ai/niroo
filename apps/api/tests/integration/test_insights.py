import pytest

from ..conftest import Flow

pytestmark = pytest.mark.integration


async def test_insights_follow_candidates_from_application_to_shortlist(flow: Flow) -> None:
    _, headers = await flow.business("usr_insights")
    empty = await flow.http.get("/v1/insights", params={"days": 30}, headers=headers)
    assert empty.status_code == 200, empty.text
    assert empty.json()["funnel"]["applied"] == 0
    assert empty.json()["interviews"]["show_rate"] is None
    assert empty.json()["median_hours_to_shortlist"] is None
    assert len(empty.json()["series"]) == 30

    hire_id, code = await flow.published(headers)
    await flow.screen(code, "Sara Karimi")
    await flow.screen(code, "Ali Moradi")
    await flow.screen(code, "Reza Amini", strong=False)
    await flow.apply(code, "Mina Rahimi")
    refreshed = await flow.http.post(f"/v1/hires/{hire_id}/shortlist/refresh", headers=headers)
    assert refreshed.status_code in (200, 202), refreshed.text
    shortlist = (await flow.http.get(f"/v1/hires/{hire_id}/shortlist", headers=headers)).json()

    insights = await flow.http.get("/v1/insights", headers=headers)
    assert insights.status_code == 200, insights.text
    data = insights.json()
    assert data["days"] == 90
    assert data["bucket_days"] == 7
    assert len(data["series"]) == 13
    assert data["funnel"] == {
        "applied": 4,
        "screened": 3,
        "shortlisted": len(shortlist["items"]),
        "interviewed": 0,
        "hired": 0,
    }
    assert data["bands"]["strong"] + data["bands"]["possible"] + data["bands"]["weak"] == 3
    assert data["bands"]["strong"] >= 1
    assert sum(b["applied"] for b in data["series"]) == 4
    assert data["series"][-1]["applied"] == 4
    assert sum(b["screened"] for b in data["series"]) == 3
    assert [(s["applied"], s["screened"]) for s in data["sources"]] == [(4, 3)]
    assert data["sources"][0]["strong"] == data["bands"]["strong"]
    assert data["hires"]["active"] == 1
    assert data["hires"]["drafts"] == 0

    assert (
        await flow.http.get("/v1/insights", params={"days": 7}, headers=headers)
    ).status_code == 422
