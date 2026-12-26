import pytest

from niroo_common.problems import Problem
from niroo_common.security import principal_from_claims


def test_core_delegation_obeys_org_and_identifies_the_agent() -> None:
    claims = {
        "sub": "u",
        "org_id": "org_1",
        "act": {"sub": "resana-core", "agent": "copilot"},
    }
    principal = principal_from_claims(claims)
    assert principal.agent == "copilot"
    assert principal.org_id == "org_1"
    assert not principal.human
    with pytest.raises(Problem):
        principal_from_claims(claims, "org_2")
