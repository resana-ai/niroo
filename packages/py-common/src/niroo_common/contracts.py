from typing import Any, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

CandidateState = Literal[
    "new",
    "screening",
    "screened",
    "shortlisted",
    "interview_scheduled",
    "interviewed",
    "hired",
    "rejected",
    "withdrawn",
]
REPOSITORY = "https://github.com/dwin-gharibi/niroo-temp/blob/main/contracts/events"


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class HireStarted(Contract):
    hire_id: str
    business_id: str
    role_title: str
    city: str | None
    channel_origin: Literal["web", "bale", "telegram", "mcp"]
    autonomy_profile: Literal["act_with_approval"]
    started_at: AwareDatetime | None


class Location(Contract):
    city: str | None
    area: str | None


class Salary(Contract):
    min: int | None = Field(ge=0)
    max: int | None = Field(ge=0)
    currency: Literal["IRR"]
    period: Literal["monthly"]


class Placement(Contract):
    channel: str
    mode: str
    url: str | None
    publication_id: str


class Variant(Contract):
    channel: str
    title: str
    body: str


class JobPublished(Contract):
    hire_id: str
    business_id: str
    title: str
    body: str
    location: Location
    salary: Salary | None
    employment_type: str
    channels: list[Placement]
    apply_link: str
    variants: dict[str, Variant]
    published_at: AwareDatetime


class ShortlistReady(Contract):
    hire_id: str
    shortlist_id: str
    screened_count: int = Field(ge=0)
    items_count: int = Field(ge=0)
    approval_request_id: str | None
    incremental: bool


class Actor(Contract):
    type: str
    id: str


class CandidateStatusChanged(Contract):
    hire_id: str
    candidate_id: str
    from_: CandidateState = Field(alias="from")
    to: CandidateState
    core_status: Literal["submitted", "in_review", "interview", "hired", "rejected", "withdrawn"]
    resana_application_id: str | None
    actor: Actor


class HireCompleted(Contract):
    hire_id: str
    business_id: str
    outcome: Literal["hired", "closed_unfilled", "cancelled"]
    hired_count: int = Field(ge=0)
    time_to_shortlist_h: float | None
    time_to_hire_d: float | None


PUBLIC: dict[str, type[Contract]] = {
    "niroo.hire.started": HireStarted,
    "niroo.job.published": JobPublished,
    "niroo.shortlist.ready": ShortlistReady,
    "niroo.candidate.status_changed": CandidateStatusChanged,
    "niroo.hire.completed": HireCompleted,
}


def validate(event_type: str, data: dict[str, Any]) -> None:
    contract = PUBLIC.get(event_type)
    if contract is not None:
        contract.model_validate(data)


def schema(event_type: str) -> dict[str, Any]:
    data = PUBLIC[event_type].model_json_schema(by_alias=True)
    definitions = data.pop("$defs", {})
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"{REPOSITORY}/{event_type}.json",
        "title": event_type,
        "description": f"CloudEvents 1.0 envelope for {event_type}",
        "type": "object",
        "required": ["specversion", "id", "source", "type", "subject", "time", "data"],
        "properties": {
            "specversion": {"const": "1.0"},
            "id": {"type": "string", "pattern": "^evt_"},
            "source": {"type": "string"},
            "type": {"const": event_type},
            "subject": {"type": "string"},
            "time": {"type": "string", "format": "date-time"},
            "datacontenttype": {"const": "application/json"},
            "tenantid": {"type": "string"},
            "data": data,
        },
        "additionalProperties": False,
        "$defs": definitions,
    }


WEBHOOK_FIELDS: dict[str, tuple[str, ...]] = {
    "niroo.hire.started": ("hire_id", "business_id", "channel_origin", "started_at"),
    "niroo.job.published": ("hire_id", "business_id", "employment_type", "published_at"),
    "niroo.shortlist.ready": (
        "hire_id",
        "shortlist_id",
        "screened_count",
        "items_count",
        "incremental",
    ),
    "niroo.candidate.status_changed": ("hire_id", "candidate_id", "from", "to", "core_status"),
    "niroo.hire.completed": (
        "hire_id",
        "business_id",
        "outcome",
        "hired_count",
        "time_to_shortlist_h",
        "time_to_hire_d",
    ),
}
WEBHOOK_TEST = "niroo.webhook.test"


def webhook_data(event_type: str, data: dict[str, Any]) -> dict[str, Any]:
    fields = WEBHOOK_FIELDS.get(event_type, ())
    minimal = {key: data.get(key) for key in fields}
    if event_type == "niroo.job.published":
        minimal["channels"] = sorted({str(c.get("channel")) for c in data.get("channels") or []})
    return minimal
