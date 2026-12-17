from functools import lru_cache

from pydantic import AnyHttpUrl, Field, SecretStr, field_validator
from pydantic_settings import SettingsConfigDict

from niroo_api.money import LIMITS
from niroo_common.settings import ServiceSettings


class Settings(ServiceSettings):
    model_config = SettingsConfigDict(
        env_prefix="NIROO_API_", env_file=".env", extra="ignore", hide_input_in_errors=True
    )

    service_name: str = "niroo-api"
    client_id: str = "niroo-api"
    root_path: str = ""
    database_url: str = "postgresql+asyncpg://niroo:niroo@localhost:5432/niroo"
    db_pool_size: int = Field(default=10, ge=1, le=100)
    db_max_overflow: int = Field(default=5, ge=0, le=100)
    cors_origins: list[str] = []
    phone_pepper: SecretStr = SecretStr("dev-pepper")
    link_secret: SecretStr = SecretStr("dev-link-secret")
    captcha_secret: SecretStr = SecretStr("dev-captcha-secret")
    captcha_difficulty: int = 14
    # least and most toman a month an assistant may set; on the page a person only gets a warning
    pay_limits_toman: tuple[int, int] = LIMITS["monthly"]
    run_relay: bool = True
    run_consumers: bool = True
    inline_execution: bool = False
    bale_bot: str = "niroo_bot"
    telegram_bot: str = "niroo_bot"
    kadr_api_url: str = ""
    web_url: str = "http://localhost:8080"
    ops_scope: str = "niroo.ops"
    chat_ticket_secret: SecretStr = SecretStr("dev-chat-ticket-secret")
    chat_public_url: str = "http://localhost:8080/chat"
    api_public_url: str = "http://localhost:8080/api"
    zarinpal_merchant_id: SecretStr | None = None
    zarinpal_sandbox: bool = True
    otp_ttl_seconds: int = 300
    webhooks_allow_private: bool = False
    webhook_timeout_seconds: float = 10.0
    # on the Resana stack (platform=resana): Niroo registers itself with the shared Core at
    # startup and serves Core's MCP gateway, which calls gateway_base_url + "/mcp/" with an
    # agent token Core signs (verified against core_jwks_url, issued by core_issuer)
    core_register: bool = True
    # only the previous Core has the browser companion; without it boards use the posting kit
    legacy_companion: bool = False
    gateway_base_url: str | None = None
    core_issuer: str | None = None
    core_jwks_url: str | None = None

    @field_validator("kadr_api_url")
    @classmethod
    def kadr_endpoint(cls, value: str) -> str:
        if not value:
            return ""
        url = AnyHttpUrl(value)
        if url.username or url.password or url.query or url.fragment:
            raise ValueError("Kadr API URL cannot contain credentials, query or fragment")
        if (
            url.scheme == "http"
            and url.host not in {"localhost", "127.0.0.1", "[::1]"}
            and any(ch in (url.host or "") for ch in (".", ":"))
        ):
            raise ValueError("Use HTTPS for a public Kadr API endpoint")
        return str(url).rstrip("/")

    @property
    def core_url(self) -> str:
        return self.platform_api_url.split("/platform/", 1)[0].rstrip("/")

    @property
    def core_token_issuer(self) -> str:
        return (self.core_issuer or self.core_url).rstrip("/")

    @property
    def core_token_keys(self) -> str:
        return self.core_jwks_url or f"{self.core_url}/.well-known/jwks.json"

    @property
    def mcp_base_url(self) -> str:
        return (self.gateway_base_url or self.api_public_url).rstrip("/")


@lru_cache
def get_settings() -> Settings:
    return Settings()
