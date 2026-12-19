from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import SettingsConfigDict

from niroo_common.settings import ServiceSettings


class Settings(ServiceSettings):
    model_config = SettingsConfigDict(
        env_prefix="NIROO_SOURCING_", env_file=".env", extra="ignore", hide_input_in_errors=True
    )

    service_name: str = "niroo-sourcing"
    client_id: str = "niroo-sourcing"
    web_url: str = "http://localhost:8080"
    storage: Literal["s3", "memory"] = "s3"
    s3_endpoint: str = "http://localhost:9000"
    s3_public_endpoint: str | None = None
    s3_region: str = "us-east-1"
    s3_bucket: str = "niroo-files"
    s3_access_key: SecretStr = SecretStr("niroo")
    s3_secret_key: SecretStr = SecretStr("niroo-dev-secret")
    max_file_bytes: int = 10 * 1024 * 1024
    file_url_ttl: int = 300
    run_consumers: bool = True
    parse_documents: bool = True
    ai_deadline_seconds: float = 60.0


@lru_cache
def get_settings() -> Settings:
    return Settings()
