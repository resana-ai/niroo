from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import SettingsConfigDict

from niroo_common.settings import ServiceSettings

OWNER_SCOPES = (
    "niroo.hires:read niroo.hires:write niroo.candidates:read niroo.candidates:write "
    "niroo.decisions:write niroo.interviews:read niroo.interviews:write niroo.approvals:write "
    "niroo.settings:read niroo.settings:write niroo.billing:write niroo.exports:write"
)
SERVICES = ("niroo-api", "niroo-agent", "niroo-chat", "niroo-sourcing")


class Settings(ServiceSettings):
    model_config = SettingsConfigDict(
        env_prefix="NIROO_IDENTITY_", env_file=".env", extra="ignore", hide_input_in_errors=True
    )

    service_name: str = "niroo-identity"
    client_id: str = "niroo-identity"
    database_url: str = "postgresql+asyncpg://niroo:niroo@localhost:5432/niroo"
    issuer: str = "http://localhost:8080/identity"
    audience: str = "niroo"
    internal_audience: str = "niroo-internal"
    signing_key_pem: SecretStr | None = None
    access_ttl: int = 900
    refresh_ttl: int = 30 * 86_400
    code_ttl: int = 120
    flow_ttl: int = 900
    otp_ttl: int = 300
    otp_attempts: int = 5
    web_client_id: str = "niroo-web"
    web_client_secret: SecretStr = SecretStr("dev-web-secret")
    web_redirect_uris: list[str] = ["http://localhost:8080/auth/callback"]
    login_url: str = "http://localhost:8080/login"
    service_secrets: dict[str, SecretStr] = {name: SecretStr("dev-secret") for name in SERVICES}
    kavenegar_api_key: SecretStr | None = None
    kavenegar_sender: str | None = None
    kavenegar_otp_template: str | None = None
    telegram_bot: str | None = None
    bale_bot: str | None = None
    telegram_bot_token: SecretStr | None = None
    bale_bot_token: SecretStr | None = None
    mini_app_max_age: int = 3600
    dev_codes: bool = False
    phone_pepper: SecretStr = SecretStr("dev-pepper")


@lru_cache
def get_settings() -> Settings:
    return Settings()
