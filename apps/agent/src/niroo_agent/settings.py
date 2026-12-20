from functools import lru_cache

from pydantic_settings import SettingsConfigDict

from niroo_common.settings import ServiceSettings


class Settings(ServiceSettings):
    model_config = SettingsConfigDict(
        env_prefix="NIROO_AGENT_", env_file=".env", extra="ignore", hide_input_in_errors=True
    )

    service_name: str = "niroo-agent"
    client_id: str = "niroo-agent"
    web_url: str = "http://localhost:8080"
    run_consumers: bool = True
    run_scheduler: bool = True
    sweep_interval_seconds: int = 60
    flush_interval_seconds: int = 30
    respect_quiet_hours: bool = True
    candidate_quiet_start: str = "21:00"
    candidate_quiet_end: str = "08:00"
    turn_ttl_seconds: int = 86_400


@lru_cache
def get_settings() -> Settings:
    return Settings()
