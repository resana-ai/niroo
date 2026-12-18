"""The registry behind the tools that mirror a page's action one to one.

An action names a REST route; its input schema is the route's own model and its handler calls the
same route inside this process with the caller's own principal. A ``critical`` action changes
nothing: it is kept as an ``agent_request`` card that only the person it was prepared for can see
and confirm, with that person's own token.
"""

import inspect
import re
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import timedelta
from functools import cache
from typing import Annotated, Any, get_args, get_origin
from urllib.parse import quote

import httpx
from fastapi.routing import APIRoute
from mcp.server.mcpserver import Context
from pydantic import BaseModel, BeforeValidator, Field, TypeAdapter, ValidationError
from pydantic.fields import FieldInfo
from pydantic.json_schema import SkipJsonSchema
from starlette.types import Receive, Scope, Send

from niroo_api import money, schemas
from niroo_api.api.v1 import approvals as approval_routes
from niroo_api.api.v1 import business, candidates, decisions, hires, insights, talent
from niroo_api.mcp.needed import decides, left_out
from niroo_api.mcp.rows import Rows, RowsFrom
from niroo_api.mcp.tools import CLASSES, SCOPES, problem, server, tool_call
from niroo_api.models import PendingAction
from niroo_api.services import config
from niroo_api.services.approvals import AGENT_REQUEST, REQUEST_DAYS
from niroo_api.services.context import Ctx
from niroo_common.ids import new_id
from niroo_common.problems import Problem
from niroo_common.security import CARRIED, Principal

ROUTERS = (approval_routes, business, candidates, decisions, hires, insights, talent)
IDENTIFIER = r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$"
PATH_PART = re.compile(r"{(\w+)}")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
MOBILE = re.compile(r"(?<!\d)(?:\+98|0098|0)9\d{9}(?!\d)")
HIDDEN = frozenset(
    {
        "checkout_url",
        "cv",
        "email",
        "file_key",
        "full_name",
        "handoffs",
        "invite_url",
        "manager",
        "phone",
        "secret",
        "token",
        "tracking_code",
        "transcript",
    }
)
MonthlyToman = Annotated[
    money.Toman | None,
    Field(description="Pay a month in whole toman: 25 million toman is 25000000."),
]
MOST_ROWS = 20
MOST_ASKED = 100
MOST_TEXT = 4000


@dataclass(frozen=True, slots=True)
class Action:
    name: str
    route: str | dict[str, str]
    kind: str
    scope: str
    description: str
    page: str = ""
    undo: str = ""
    choice: str = "part"
    query: tuple[str, ...] = ()
    check: str = ""
    fixed: Mapping[str, Any] = field(default_factory=dict)
    pay: tuple[str, str] | None = None
    pay_in: str = ""

    @property
    def routes(self) -> list[str]:
        return list(self.route.values()) if isinstance(self.route, dict) else [self.route]


@dataclass(frozen=True, slots=True)
class Call:
    method: str
    path: str
    query: dict[str, Any]
    body: Any
    tagged: bool


@cache
def api_routes() -> dict[str, APIRoute]:
    return {
        f"{method} {route.path}": route
        for module in ROUTERS
        for route in module.router.routes
        if isinstance(route, APIRoute)
        for method in route.methods or ()
    }


def body_type(route: APIRoute) -> Any:
    found = inspect.signature(route.endpoint, eval_str=True).parameters.get("body")
    return found.annotation if found else None


def _optional(annotation: Any) -> Any:
    return annotation if type(None) in get_args(annotation) else annotation | None


def _field_type(info: FieldInfo, needed: bool) -> tuple[Any, Any]:
    kind = Annotated[(info.annotation, *info.metadata)] if info.metadata else info.annotation
    if needed:
        return kind, inspect.Parameter.empty
    default = info.get_default(call_default_factory=True)
    note = None if default in (None, [], {}) else f"default: {default}"
    return Annotated[_optional(kind), Field(description=note)], None


def _id_text(value: Any) -> Any:
    return str(value) if isinstance(value, int) else value


def reached(action: Action, route: APIRoute, known: Mapping[str, Any]) -> dict[str, Any]:
    """How a read tool gets at the rows that did not fit into its first answer."""
    if action.kind != "read":
        return {}
    found: dict[str, Any] = {"rows_from": (RowsFrom | None, None)}
    if "cursor" in inspect.signature(route.endpoint).parameters and "cursor" not in known:
        found["cursor"] = (str | None, None)
    return found


def answered(res: httpx.Response, call: Call, first: int | None, show: Any) -> dict[str, Any]:
    """What the assistant sees of an answer, with a word about every list that was cut."""
    if not res.content:
        return {}
    raw = res.json()
    rows = Rows(first, MOST_ROWS, int(call.query.get("limit") or 0))
    data = show(raw, rows)
    out = data if isinstance(data, dict) else {"items": data}
    out |= rows.told()
    if isinstance(raw, dict) and raw.get("next_cursor"):
        out["next_cursor"] = raw["next_cursor"]
        out["more"] = "There are more rows: call again with cursor set to next_cursor."
    return out


def parameters(action: Action) -> dict[str, tuple[Any, Any]]:
    known, empty = api_routes(), inspect.Parameter.empty
    ids = Annotated[str, BeforeValidator(_id_text), Field(pattern=IDENTIFIER)]
    found: dict[str, tuple[Any, Any]] = {}
    if isinstance(action.route, dict):
        note = Field(description="one of: " + ", ".join(action.route), max_length=60)
        found[action.choice] = (Annotated[str, note], empty)
    parts = [PATH_PART.findall(route) for route in action.routes]
    for name in dict.fromkeys(n for part in parts for n in part):
        needed = all(name in part for part in parts)
        found[name] = (ids, empty) if needed else (ids | None, None)
    first = known[action.routes[0]]
    for name in action.query:
        spec = inspect.signature(first.endpoint, eval_str=True).parameters[name]
        kind = spec.annotation
        kind = get_args(kind)[0] if get_origin(kind) is Annotated else kind
        found[name] = (kind, empty) if spec.default is empty else (_optional(kind), None)
    bodies = {repr(body_type(known[r])) for r in action.routes if body_type(known[r]) is not None}
    if isinstance(action.route, dict) and bodies:
        found["values"] = (dict[str, Any] | None, None)
        found |= reached(action, first, found)
        return found
    hidden: Any = SkipJsonSchema
    body = body_type(first)
    method = action.routes[0].split(" ", 1)[0]
    if body is not None:
        for name, info in body.model_fields.items():
            if action.name == "update_hire" and name == "manager_member_id":
                continue
            if name not in found and name not in action.fixed:
                kind, default = _field_type(info, decides(info, method, action.kind))
                if action.pay and not action.pay_in and name in action.pay:
                    found[f"{name}_toman"] = (MonthlyToman, None)
                    kind = hidden[kind]
                found[name] = (kind, default)
    found |= reached(action, first, found)
    return dict(sorted(found.items(), key=lambda item: item[1][1] is not empty))


def shown(value: Any, rows: Rows, name: str = "") -> Any:
    if isinstance(value, dict):
        return {
            k: shown(v, rows, f"{name}.{k}".strip(".")) for k, v in value.items() if k not in HIDDEN
        }
    if isinstance(value, list):
        return [shown(v, rows, name) for v in rows.cut(name or "items", value)]
    if isinstance(value, str):
        text = MOBILE.sub("[phone]", EMAIL.sub("[email]", value))
        return text if len(text) <= MOST_TEXT else text[:MOST_TEXT] + "…"
    return value


def fill(path: str, values: Mapping[str, Any]) -> str:
    def one(match: re.Match[str]) -> str:
        value = values.get(match[1])
        if not isinstance(value, str) or not re.fullmatch(IDENTIFIER, value):
            raise Problem(422, "validation-error", f"{match[1]} is needed")
        return quote(value, safe="")

    return PATH_PART.sub(one, path)


def page_of(action: Action, values: Mapping[str, Any]) -> str:
    if not all(values.get(name) for name in PATH_PART.findall(action.page)):
        return ""
    return fill(action.page, values)


async def request(
    app: Any, principal: Principal, headers: Mapping[str, str], call: Call, tag: str | None = None
) -> httpx.Response:
    """The route itself, inside this process, as the principal this process already verified."""

    async def carried(scope: Scope, receive: Receive, send: Send) -> None:
        await app({**scope, CARRIED: principal}, receive, send)

    sent = {k: v for k, v in headers.items() if v}
    if tag:
        sent["If-Match"] = tag
    transport = httpx.ASGITransport(app=carried, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://niroo") as client:
        return await client.request(
            call.method,
            f"/v1{call.path}",
            params=call.query,
            json=call.body,
            headers=sent,
            timeout=60,
        )


def refusal(res: httpx.Response) -> dict[str, Any]:
    try:
        data = res.json()
    except ValueError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    slug = str(data.get("type") or "error").rsplit("/", 1)[-1]
    detail = data.get("detail") or data.get("title") or "Niroo could not do this; nothing changed"
    more = {k: data[k] for k in ("errors", "state", "current_status", "field") if data.get(k)}
    return {"error": slug, "status": res.status_code, "detail": detail, **more}


def prepare(action: Action, values: dict[str, Any]) -> Call:
    key = action.routes[0]
    if action.name == "update_hire" and "manager_member_id" in values:
        raise Problem(403, "forbidden", "Assign the manager on the project page")
    if isinstance(action.route, dict):
        chosen = action.route.get(str(values.get(action.choice)))
        if chosen is None:
            choices = ", ".join(action.route)
            raise Problem(422, "validation-error", f"{action.choice} is one of: {choices}")
        key = chosen
    method, path = key.split(" ", 1)
    target = fill(path, values)
    # Optional review and current-record links can use different fields. Refuse
    # malformed references before fetching a version, asking for approval or writing.
    for name in PATH_PART.findall(action.page + action.check):
        if name in values:
            fill("{" + name + "}", values)
    route = api_routes()[key]
    plain = TypeAdapter(Any)
    query = {n: plain.dump_python(values[n], mode="json") for n in action.query if n in values}
    names = inspect.signature(route.endpoint).parameters
    if "limit" in names:
        query["limit"] = MOST_ROWS if "cursor" in names else MOST_ASKED
    if "cursor" in names and values.get("cursor"):
        query["cursor"] = values["cursor"]
    model: type[BaseModel] | None = body_type(route)
    body: Any = None
    if model is not None:
        given = values.get("values") if isinstance(action.route, dict) else None
        if given is None:
            given = {k: v for k, v in values.items() if k in model.model_fields}
        body = {**plain.dump_python(given, mode="json"), **action.fixed}
        if missing := left_out(model, body, method, action.kind, action.pay or ()):
            raise Problem(422, "validation-error", missing)
        model.model_validate(body)
    return Call(method, target, query, body, "if_match" in names)


async def _tag(
    app: Any, principal: Principal, headers: Mapping[str, str], call: Call
) -> str | None:
    """The version the change is made on, so a later edit by someone else is not overwritten."""
    if not call.tagged:
        return None
    res = await request(app, principal, headers, Call("GET", call.path, {}, None, False))
    return res.headers.get("etag") if res.is_success else None


def _hold(c: Ctx, action: Action, call: Call, tag: str | None, values: dict[str, Any]) -> str:
    card = PendingAction(
        id=new_id("pa"),
        tenant_id=c.tenant,
        hire_id=None,
        action=AGENT_REQUEST,
        summary=action.name,
        payload={
            "name": action.name,
            "for_user": c.actor.id,
            "method": call.method,
            "path": call.path,
            "query": call.query,
            "body": call.body,
            "tag": tag,
            "page": page_of(action, values),
            "values": TypeAdapter(Any).dump_python(values, mode="json"),
        },
        created_by=c.actor.kind,
        created_at=c.now,
        status="pending",
    )
    c.session.add(card)
    return card.id


def in_rials(action: Action, given: dict[str, Any], limits: money.Limits) -> dict[str, Any]:
    if action.pay is None:
        return given
    inner = given.get(action.pay_in) if action.pay_in else given
    if not isinstance(inner, dict):
        return given
    try:
        read = money.read_pay(inner, limits, *action.pay)
    except money.ImplausiblePayError as exc:
        raise Problem(422, "validation-error", str(exc)) from exc
    return {**given, action.pay_in: read} if action.pay_in else read


def may_act(action: Action, c: Ctx) -> None:
    if c.biz.status == "suspended" and action.kind != "read":
        raise Problem(403, "business-suspended")


async def _preview_hours(
    ctx: Ctx, principal: Principal, body: schemas.AvailabilityIn
) -> schemas.AvailabilityOut:
    if not principal.has("niroo.interviews:read"):
        raise Problem(403, "insufficient-scope", required_scope="niroo.interviews:read")
    return await config.put_availability(ctx, body.model_copy(update={"confirm": False}))


async def run_action(action: Action, ctx: Context, values: dict[str, Any]) -> dict[str, Any]:
    given = {k: v for k, v in values.items() if v is not None}
    try:
        async with tool_call(ctx.headers, action.name) as (c, principal, app):
            web = c.rt.settings.web_url
            may_act(action, c)
            limits = {"monthly": c.rt.settings.pay_limits_toman}
        given = in_rials(action, given, limits)
        call = prepare(action, given)
        headers = {
            "Authorization": (ctx.headers or {}).get("authorization", ""),
            "Accept-Language": (ctx.headers or {}).get("accept-language", ""),
            "X-Resana-Org": principal.org_id or "",
        }
        tag = await _tag(app, principal, headers, call)
        if action.kind == "critical":
            if action.check and all(given.get(n) for n in PATH_PART.findall(action.check)):
                look = Call("GET", fill(action.check, given), {}, None, False)
                seen = await request(app, principal, headers, look)
                if not seen.is_success:
                    return refusal(seen)
            async with tool_call(ctx.headers, action.name) as (c, verified, _):
                if call.path == "/settings/availability":
                    # Freeze the human-readable proposal, including any retained days off.
                    # The owner's confirmation still goes through the normal write route.
                    request_body = schemas.AvailabilityIn.model_validate(call.body)
                    preview = await _preview_hours(c, verified, request_body)
                    if not request_body.confirm:
                        return {"status": "preview", "result": preview.model_dump(mode="json")}
                    exact = preview.model_dump(
                        mode="json",
                        include={"weekly_slots", "exceptions", "session_minutes", "gap_minutes"},
                    )
                    exact.update(expected_version=preview.version, confirm=True)
                    given = {**given, "values": exact}
                    call = replace(call, body=exact)
                draft_id = _hold(c, action, call, tag, given)
            return {
                "status": "requires_human",
                "draft_id": draft_id,
                "confirm_url": f"{web}/approvals#{draft_id}",
                "what_happens": "Nothing changed yet. The page shows every value; the person "
                f"presses Confirm there within {REQUEST_DAYS} days, or removes it.",
            }
        res = await request(app, principal, headers, call, tag)
    except Problem as exc:
        return problem(exc)
    except ValidationError as exc:
        errors = [
            {"field": ".".join(map(str, e["loc"])), "message": e["msg"]} for e in exc.errors()
        ]
        return {
            "error": "validation-error",
            "status": 422,
            "detail": "Check these values",
            "errors": errors,
        }
    page = page_of(action, given)
    link = {"page": f"{web}{page}"} if page else {}
    if not res.is_success:
        return {**refusal(res), **link}
    out = answered(res, call, given.get("rows_from"), shown)
    data = out
    if action.kind != "read":
        out = {"status": "done", "action": action.name, "result": out}
        salary = out["result"].get("salary")
        if action.pay and isinstance(salary, dict):
            out["salary_in_words"] = salary.get("in_words")
        if isinstance(data, dict) and data.get("pending_action_id"):
            out |= {"status": "pending_approval", "approval_id": data["pending_action_id"]}
        if action.undo:
            out["undo"] = action.undo
    return {**out, **link}


async def confirm(
    app: Any, principal: Principal, headers: Mapping[str, str], kept: Mapping[str, Any]
) -> httpx.Response:
    call = Call(kept["method"], kept["path"], kept.get("query") or {}, kept.get("body"), False)
    if call.path == "/settings/availability" and (call.body or {}).get("expected_version") is None:
        # A legacy free-text proposal must be reviewed again before it can be saved.
        raise Problem(409, "invalid-state-transition", "Review the current interview hours again.")
    return await request(app, principal, headers, call, kept.get("tag"))


def too_old(card: PendingAction, now: Any) -> bool:
    return bool(now - card.created_at > timedelta(days=REQUEST_DAYS))


def register(action: Action) -> None:
    if action.name in CLASSES:
        raise ValueError(f"{action.name} is already a tool")

    async def handler(ctx: Context, **values: Any) -> dict[str, Any]:
        return await run_action(action, ctx, values)

    signature = inspect.Signature(
        [
            inspect.Parameter("ctx", inspect.Parameter.POSITIONAL_OR_KEYWORD, annotation=Context),
            *(
                inspect.Parameter(
                    name, inspect.Parameter.KEYWORD_ONLY, annotation=kind, default=default
                )
                for name, (kind, default) in parameters(action).items()
            ),
        ],
        return_annotation=dict[str, Any],
    )
    handler.__name__ = action.name
    handler.__annotations__ = {
        **{p.name: p.annotation for p in signature.parameters.values()},
        "return": dict[str, Any],
    }
    handler.__dict__["__signature__"] = signature
    CLASSES[action.name] = action.kind  # type: ignore[assignment]
    SCOPES[action.name] = action.scope
    tail = (
        " A person confirms it on the page this returns; nothing changes before that."
        if action.kind == "critical"
        else ""
    )
    server.add_tool(handler, name=action.name, description=action.description + tail)
