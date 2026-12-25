import json
import typing
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from niroo_common import contracts
from niroo_common.events import CloudEvent
from niroo_domain.states import CORE_STATUS, CandidateStatus

pytestmark = pytest.mark.contract

FOLDER = Path(__file__).parents[4] / "contracts/events"


@pytest.mark.parametrize("event_type", sorted(contracts.PUBLIC))
def test_published_schemas_match_the_code(event_type: str) -> None:
    committed = json.loads((FOLDER / f"{event_type}.json").read_text())
    assert committed == json.loads(json.dumps(contracts.schema(event_type))), (
        "run `make contracts` and commit contracts/events"
    )
    Draft202012Validator.check_schema(committed)


def test_no_stale_schema_files() -> None:
    assert {p.stem for p in FOLDER.glob("*.json")} == set(contracts.PUBLIC)


def test_candidate_states_follow_the_domain() -> None:
    assert set(typing.get_args(contracts.CandidateState)) == {s.value for s in CandidateStatus}
    core = typing.get_args(contracts.CandidateStatusChanged.model_fields["core_status"].annotation)
    assert set(core) == set(CORE_STATUS.values())


def test_a_real_envelope_validates_against_the_file() -> None:
    data = {
        "hire_id": "hire_1",
        "shortlist_id": "sl_1",
        "screened_count": 4,
        "items_count": 3,
        "approval_request_id": None,
        "incremental": False,
    }
    contracts.validate("niroo.shortlist.ready", data)
    event = CloudEvent("niroo.shortlist.ready", "niroo-api", "hire_1", data, tenant_id="biz_1")
    validator = Draft202012Validator(
        json.loads((FOLDER / "niroo.shortlist.ready.json").read_text()),
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )
    validator.validate(json.loads(event.to_bytes()))


@pytest.mark.parametrize(
    ("event_type", "data"),
    [
        ("niroo.hire.completed", {"hire_id": "hire_1", "outcome": "hired"}),
        (
            "niroo.candidate.status_changed",
            {
                "hire_id": "hire_1",
                "candidate_id": "cand_1",
                "from": "new",
                "to": "promoted",
                "core_status": "in_review",
                "resana_application_id": None,
                "actor": {"type": "owner", "id": "usr_1"},
            },
        ),
        (
            "niroo.shortlist.ready",
            {
                "hire_id": "hire_1",
                "shortlist_id": "sl_1",
                "screened_count": 4,
                "items_count": 3,
                "approval_request_id": None,
                "incremental": False,
                "phone": "+989121234567",
            },
        ),
    ],
)
def test_payloads_that_break_the_contract_are_refused(event_type: str, data: dict) -> None:
    with pytest.raises(ValidationError):
        contracts.validate(event_type, data)


def test_internal_events_are_not_constrained() -> None:
    contracts.validate("niroo.int.outbound.queued", {"anything": True})
