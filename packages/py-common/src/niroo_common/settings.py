from typing import Any, Literal, Self

from pydantic import AliasChoices, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings

from niroo_common.integrations.llm import OPENROUTER_URL, Effort, LanguageModel, Mode, build
from niroo_common.secrets import in_production, weak_database, weak_secret


class ServiceSettings(BaseSettings):
    env: str = "dev"
    service_name: str = "niroo"
    public_url: str = "http://localhost:8080"
    oidc_issuer: str = "http://localhost:8091"
    oidc_jwks_url: str = "http://localhost:8091/.well-known/jwks.json"
    oidc_audience: str = "niroo"
    platform_api_url: str = "http://localhost:8090/platform/v1"
    oauth_endpoint: str = "http://localhost:8091/oauth/token"
    client_id: str = "niroo"
    client_secret: SecretStr = SecretStr("dev-secret")
    # on the Resana stack: Core's token endpoint and the client Core knows this service as,
    # for calls to Core; Niroo's own services keep using oauth_endpoint between themselves
    platform_token_url: str | None = None
    platform_client_id: str | None = None
    platform_client_secret: SecretStr | None = None
    kafka_bootstrap: str = ""
    redis_url: str = "redis://localhost:6379/0"
    otel_endpoint: str | None = None
    log_level: str = "INFO"
    internal_audience: str = "niroo-internal"
    api_internal_url: str = "http://localhost:8001"
    agent_internal_url: str = "http://localhost:8003"
    chat_internal_url: str = "http://localhost:8002"
    sourcing_internal_url: str = "http://localhost:8004"
    platform: Literal["standalone", "resana"] = "standalone"
    ai_mode: Mode = "auto"
    ai_model: str = ""
    ai_effort: Effort = "low"
    anthropic_api_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("anthropic_api_key", "ANTHROPIC_API_KEY")
    )
    openrouter_api_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("openrouter_api_key", "OPENROUTER_API_KEY")
    )
    openrouter_models: list[str] = Field(
        default=[], validation_alias=AliasChoices("openrouter_models", "OPENROUTER_MODELS")
    )
    openrouter_url: str = Field(
        default=OPENROUTER_URL, validation_alias=AliasChoices("openrouter_url", "OPENROUTER_URL")
    )
    ai_deadline_seconds: float = 12.0

    @model_validator(mode="after")
    def refuse_development_secrets(self) -> Self:
        if not in_production(self.env):
            return self
        weak = sorted(
            name
            for name, field in type(self).model_fields.items()
            if _secret(field.default)
            and (getattr(self, name) == field.default or _weak(name, getattr(self, name)))
        )
        if weak_database(str(getattr(self, "database_url", ""))):
            weak.append("database_url")
        if weak:
            raise ValueError(f"production needs real values for: {', '.join(weak)}")
        return self

    @property
    def kafka_enabled(self) -> bool:
        return bool(self.kafka_bootstrap)

    @property
    def resana(self) -> bool:
        return self.platform == "resana"

    def language_model(self) -> LanguageModel:
        key = self.anthropic_api_key.get_secret_value() if self.anthropic_api_key else None
        router = self.openrouter_api_key.get_secret_value() if self.openrouter_api_key else None
        return build(
            self.ai_mode,
            model=self.ai_model,
            effort=self.ai_effort,
            api_key=key,
            openrouter_key=router,
            openrouter_models=self.openrouter_models,
            openrouter_url=self.openrouter_url,
            deadline=self.ai_deadline_seconds,
        )


def _weak(name: str, value: Any) -> bool:
    if isinstance(value, dict):
        return any(_weak(name, item) for item in value.values())
    if not isinstance(value, SecretStr) or not name.endswith(("secret", "secrets", "pepper")):
        return False
    return weak_secret(value.get_secret_value())


def _secret(value: Any) -> bool:
    if isinstance(value, SecretStr):
        return True
    return (
        isinstance(value, dict)
        and bool(value)
        and all(isinstance(v, SecretStr) for v in value.values())
    )
