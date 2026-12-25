from pathlib import Path
from typing import Any

import pytest
from pydantic import SecretStr, ValidationError
from pydantic_settings import BaseSettings

from niroo_agent.settings import Settings as AgentSettings
from niroo_api.settings import Settings as ApiSettings
from niroo_chat.settings import Settings as ChatSettings
from niroo_identity.settings import Settings as IdentitySettings
from niroo_sourcing.settings import Settings as SourcingSettings

ROOT = Path(__file__).parents[2]
SERVICES: list[type[BaseSettings]] = [
    ApiSettings,
    AgentSettings,
    ChatSettings,
    SourcingSettings,
    IdentitySettings,
]


def real_values(settings: type[BaseSettings]) -> dict[str, Any]:
    values: dict[str, Any] = {}
    for name, field in settings.model_fields.items():
        if isinstance(field.default, SecretStr):
            values[name] = SecretStr(f"prod-{name}-value")
        elif isinstance(field.default, dict) and field.default:
            values[name] = {key: SecretStr(f"prod-{key}-service-value") for key in field.default}
    if "database_url" in settings.model_fields:
        values["database_url"] = "postgresql+asyncpg://niroo:a-long-synthetic-word@db:5432/niroo"
    return values


@pytest.mark.parametrize("settings", SERVICES, ids=lambda s: s.__module__.split(".")[0])
def test_production_refuses_development_secrets(settings: type[BaseSettings]) -> None:
    with pytest.raises(ValidationError, match="production needs real values for"):
        settings(_env_file=None, env="production")


@pytest.mark.parametrize("settings", SERVICES, ids=lambda s: s.__module__.split(".")[0])
def test_production_starts_with_real_secrets(settings: type[BaseSettings]) -> None:
    configured = settings(_env_file=None, env="production", **real_values(settings))
    assert configured.model_dump()["env"] == "production"


@pytest.mark.parametrize("settings", SERVICES, ids=lambda s: s.__module__.split(".")[0])
@pytest.mark.parametrize("value", ["", "short", "niroo-api-dev-secret"])
def test_production_refuses_short_and_guessable_secrets(
    settings: type[BaseSettings], value: str
) -> None:
    values = {**real_values(settings), "client_secret": SecretStr(value)}
    with pytest.raises(ValidationError, match="client_secret"):
        settings(_env_file=None, env="production", **values)


@pytest.mark.parametrize("settings", SERVICES, ids=lambda s: s.__module__.split(".")[0])
def test_the_shared_environment_name_switches_the_guard_on(
    settings: type[BaseSettings], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")
    with pytest.raises(ValidationError, match="production needs real values for"):
        settings(_env_file=None)


@pytest.mark.parametrize("settings", SERVICES, ids=lambda s: s.__module__.split(".")[0])
def test_development_keeps_working_defaults(settings: type[BaseSettings]) -> None:
    assert settings(_env_file=None).model_dump()["env"] == "dev"


def test_development_configuration_matches_the_settings() -> None:
    import runpy

    render = runpy.run_path(str(ROOT / "docs/settings_table.py"))["render"]
    guide = (ROOT / "DEVELOPMENT.md").read_text()
    assert render() in guide, "run `make readme` and commit DEVELOPMENT.md"


def test_every_compose_variable_is_documented() -> None:
    guide = (ROOT / "DEVELOPMENT.md").read_text()
    keys = [
        line.split("=", 1)[0]
        for line in (ROOT / ".env.example").read_text().splitlines()
        if "=" in line
    ]
    missing = [key for key in keys if f"`{key}`" not in guide]
    assert not missing, missing
