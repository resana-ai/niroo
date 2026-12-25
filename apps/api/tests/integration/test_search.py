"""Search, filters, order and count over every project and candidate, not over a loaded page."""

import asyncio
import time
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from niroo_api.db import tenant_session
from niroo_api.models import Candidate, HireProject, PendingAction
from niroo_api.runtime import Runtime
from niroo_common.ids import new_id

from ..conftest import Flow, owner_headers
from .test_mcp import call

pytestmark = pytest.mark.integration
START = datetime(2026, 1, 1, tzinfo=UTC)


async def stock(runtime: Runtime, biz: str, many: int, **more: dict[str, Any]) -> dict[str, str]:
    """``many`` plain projects and, before all of them, the special ones by name."""
    ids = {name: new_id("hire") for name in more}
    async with tenant_session(runtime.sessionmaker, biz) as session:

        def hire(number: int, **given: Any) -> HireProject:
            city = given.pop("city", "Tehran")
            base: dict[str, Any] = {
                "id": new_id("hire"),
                "role_title": f"Cashier {number}",
                "state": "collecting",
                "headcount": 1,
                "created_at": START + timedelta(minutes=number),
            }
            return HireProject(
                tenant_id=biz,
                business_id=biz,
                needs={"city": city},
                intake={},
                created_by="usr",
                **(base | given),
            )

        session.add_all(
            [hire(-1 - n, id=ids[name], **given) for n, (name, given) in enumerate(more.items())]
        )
        session.add_all([hire(n) for n in range(many)])
    return ids


async def test_the_whole_stock_is_searched(flow: Flow, runtime: Runtime) -> None:
    biz, headers = await flow.business("usr_search")
    other, _ = await flow.business("usr_search_other", name="Other", city="Tabriz")
    ids = await stock(
        runtime,
        biz,
        150,
        barista={"role_title": "باریستای نیمه‌وقت ۲ نفر", "city": "شیراز", "headcount": 3},
        cook={"role_title": "Head Cook", "city": "كرج", "state": "paused"},
        done={"role_title": "آشپز", "city": "شیراز", "state": "completed"},
    )
    await stock(runtime, other, 0, secret={"role_title": "باریستا", "city": "تبریز"})
    async with tenant_session(runtime.sessionmaker, biz) as session:
        session.add(
            PendingAction(
                id=new_id("pa"),
                tenant_id=biz,
                hire_id=ids["barista"],
                action="publish_ad",
            )
        )

    async def ask(**query: Any) -> dict[str, Any]:
        answer = await flow.http.get("/v1/hires", params=query, headers=headers)
        assert answer.status_code == 200, answer.text
        return dict(answer.json())

    first = await ask(state="open", limit=24)
    assert (first["total"], first["pages"], len(first["items"])) == (152, 7, 24)
    assert not first["cities_truncated"]
    assert first["cities"] == sorted(first["cities"])
    assert set(first["cities"]) == {"Tehran", "شیراز", "كرج"}
    last = await ask(state="open", limit=24, page=7)
    assert [h["id"] for h in last["items"]][-2:] == [ids["barista"], ids["cook"]]
    follow = await ask(state="open", limit=100)
    rest = await ask(state="open", limit=100, cursor=follow["next_cursor"])
    seen = [h["id"] for h in follow["items"] + rest["items"]]
    assert len(set(seen)) == len(seen) == 152
    assert rest["next_cursor"] is None

    for words in (
        "باريستاي",
        "نیمه وقت",
        "نیمه‌وقت",
        "نيمه وقت باریستا",
        "2 نفر",
        "۲ نفر",
        "ستای",
        "شیراز باریستا",
    ):
        found = await ask(state="open", q=words)
        assert [h["id"] for h in found["items"]] == [ids["barista"]], words
        assert found["total"] == 1
    assert [h["id"] for h in (await ask(state="closed", q="اشپز"))["items"]] == [ids["done"]]
    assert [h["id"] for h in (await ask(state="all", q="hEAD"))["items"]] == [ids["cook"]]
    assert (await ask(state="open", city="کرج"))["total"] == 1

    together = await ask(
        state="open", city="شیراز", capacity="multiple", pending=True, stage="collecting"
    )
    assert [h["id"] for h in together["items"]] == [ids["barista"]]
    assert (await ask(state="open", capacity="no_applicants"))["total"] == 152
    assert (await ask(state="open", sort="oldest", limit=1))["items"][0]["id"] == ids["cook"]
    for strange in ("%", "_", "\\", "'; --", "zzz", "تبریز"):
        assert (await ask(state="all", q=strange))["total"] == 0
    assert (await ask(state="all", q="  "))["total"] == 153
    assert (await ask(state="all", q="%zz%"))["total"] == 0
    bad = await flow.http.get("/v1/hires", params={"cursor": "x"}, headers=headers)
    assert bad.status_code == 422

    said = await call(flow, headers, "list_hires", state="open", q="نیمه وقت", city="شیراز")
    assert [h["hire_id"] for h in said["items"]] == [ids["barista"]]
    assert said["total"] == 1
    said = await call(flow, headers, "list_hires", state="open", rows_from=141)
    assert said["total"] == 152
    assert said["rows_shown"] == {"items": "141 to 152 of 152"}
    assert "more" not in said


async def test_ten_thousand_projects_answer_within_a_second(flow: Flow, runtime: Runtime) -> None:
    biz, headers = await flow.business("usr_search_many")
    ids = await stock(runtime, biz, 10_000, one={"role_title": "Night baker", "city": "Qom"})
    for query in ({"q": "baker qom"}, {"city": "Qom", "capacity": "no_applicants"}):
        started = time.monotonic()
        answer = await flow.http.get(
            "/v1/hires", params={"state": "open", **query}, headers=headers
        )
        took = time.monotonic() - started
        assert [h["id"] for h in answer.json()["items"]] == [ids["one"]]
        assert took < 1, f"{query}: {took:.2f} s"


async def test_candidates_are_found_on_every_page(flow: Flow, runtime: Runtime) -> None:
    biz, headers = await flow.business("usr_search_people")
    ids = await stock(runtime, biz, 0, one={})
    async with tenant_session(runtime.sessionmaker, biz) as session:
        for n in range(130):
            name = "آرش میرزایی" if n == 0 else f"Person {n}"
            session.add(
                Candidate(
                    id=new_id("cnd"),
                    tenant_id=biz,
                    hire_id=ids["one"],
                    display_name=name,
                    search_text=name.lower(),
                    source="ad",
                    created_at=START + timedelta(minutes=n),
                )
            )
    for words in ("ارش", "ميرزايي", "میرزایی آرش", "رزای"):
        found = await flow.http.get(
            f"/v1/hires/{ids['one']}/candidates", params={"q": words}, headers=headers
        )
        assert [c["display_name"] for c in found.json()["items"]] == ["آرش میرزایی"], words
    none = await flow.http.get(
        f"/v1/hires/{ids['one']}/candidates", params={"q": "%"}, headers=headers
    )
    assert none.status_code == 200


async def test_two_projects_at_the_same_moment_use_one_credit_once(flow: Flow) -> None:
    _, headers = await flow.business("usr_one_credit")
    both = await asyncio.gather(
        *(
            flow.http.post(
                "/v1/hires", json={"text": f"I need a {role} in Shiraz"}, headers=headers
            )
            for role in ("barista", "cashier")
        )
    )
    assert sorted(r.status_code for r in both) == [201, 402]
    refused = next(r for r in both if r.status_code == 402).json()
    assert refused["detail"] == "Buy a project credit to start a new project."
    listed = (await flow.http.get("/v1/hires", params={"state": "all"}, headers=headers)).json()
    assert listed["total"] == 1


async def test_candidate_filter_overlap_assistant_and_private_names(
    flow: Flow, runtime: Runtime
) -> None:
    actor = "usr_group_search"
    biz, headers = await flow.business(actor)
    _, other = await flow.business("usr_other_search")
    hires = await stock(runtime, biz, 0, barista={}, another={})
    target = hires["barista"]
    desired = set()
    async with tenant_session(runtime.sessionmaker, biz) as session:
        for n in range(172):
            name = "آرش میرزایی" if n <= 142 else f"Staff {n}"
            row = Candidate(
                id=new_id("cnd"),
                tenant_id=biz,
                hire_id=target if n != 139 else hires["another"],
                display_name=name,
                search_text=name + " +989113456790",
                source="ad" if n != 140 else "walk_in",
                status="screened" if n != 141 else "new",
                band="strong" if n != 142 else "possible",
                completed_at=START if n != 141 else None,
                created_at=START,
            )
            session.add(row)
            if n < 139:
                desired.add(row.id)
    path = f"/v1/hires/{target}/candidates"
    query = {
        "q": "ميرزايي ارش",
        "band": "strong",
        "status": "screened",
        "source": "ad",
        "completed": True,
        "limit": 23,
    }
    result = []
    assistant = []
    for method in ("rest", "mcp"):
        found = result if method == "rest" else assistant
        cursor = None
        for _ in range(7):
            requested = {**query, **({"cursor": cursor} if cursor else {})}
            started = time.monotonic()
            if method == "rest":
                response = await flow.http.get(path, params=requested, headers=headers)
                assert response.status_code == 200, response.text
                data = response.json()
                found.extend(item["id"] for item in data["items"])
            else:
                data = await call(flow, headers, "list_candidates", hire_id=target, **requested)
                assert "+989" not in str(data)
                found.extend(item["candidate_id"] for item in data["items"])
            assert time.monotonic() - started < 1
            cursor = data["next_cursor"]
            if not cursor:
                break
        assert cursor is None
        assert len(set(found)) == len(found) == 139
        assert set(found) == desired
    assert result == assistant
    for q in ("989113456790", "nobody", "%", "_"):
        safe = await call(flow, headers, "list_candidates", hire_id=target, q=q)
        assert safe["items"] == []
    assert (await call(flow, headers, "search_records", q="ميرزايي"))["total"] == 0
    assert (await call(flow, other, "list_candidates", hire_id=target, q="ميرزايي"))[
        "error"
    ] == "not-found"
    assert (await flow.http.get(path, headers=other, params=query)).status_code == 404
    for invalid in ({"limit": 0}, {"cursor": "unreadable"}, {"q": "x" * 81}):
        assert (await flow.http.get(path, headers=headers, params=invalid)).status_code == 422
    narrow = owner_headers(actor, biz, scope="niroo.hires:read")
    assert (await call(flow, narrow, "list_candidates", hire_id=target, q="ميرزايي"))[
        "error"
    ] == "insufficient-scope"
    assert (await flow.http.get(path, headers=narrow, params=query)).status_code == 403


async def test_city_suggestions_can_be_exceeded_without_disclosing_other_businesses(
    flow: Flow,
    runtime: Runtime,
) -> None:
    biz, headers = await flow.business("usr_city")
    other, theirs = await flow.business("usr_city_other", name="Other", city="Tabriz")
    await stock(runtime, other, 0, private={"city": "A hidden location"})
    ids = await stock(runtime, biz, 0, **{f"item{i}": {"city": f"City{i:03}"} for i in range(206)})
    first = await flow.http.get("/v1/hires", params={"limit": 1}, headers=headers)
    assert first.status_code == 200
    assert first.json()["cities_truncated"] is True
    assert first.json()["cities"] == [f"City{i:03}" for i in range(200)]
    selected = await flow.http.get("/v1/hires", params={"city": "City205"}, headers=headers)
    assert [r["id"] for r in selected.json()["items"]] == [ids["item205"]]
    private = await flow.http.get("/v1/hires", params={"city": "City205"}, headers=theirs)
    assert not private.json()["cities_truncated"]
    assert private.json()["total"] == 0
    assert private.json()["cities"] == ["A hidden location"]
