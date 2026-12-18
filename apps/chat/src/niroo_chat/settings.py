from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import SettingsConfigDict

from niroo_common.settings import ServiceSettings


class Settings(ServiceSettings):
    model_config = SettingsConfigDict(
        env_prefix="NIROO_CHAT_", env_file=".env", extra="ignore", hide_input_in_errors=True
    )

    service_name: str = "niroo-chat"
    client_id: str = "niroo-chat"
    web_url: str = "http://localhost:8080"
    comms_webhook_secret: SecretStr = SecretStr("dev-comms-secret")
    chat_ticket_secret: SecretStr = SecretStr("dev-chat-ticket-secret")
    max_voice_seconds: int = 180
    max_file_bytes: int = 10 * 1024 * 1024
    rate_limit_per_minute: int = 30
    conversation_ttl_days: int = 30
    process_inline: bool = False
    poll_timeout_seconds: float = 25.0
    agent_turn_timeout_seconds: float = 45.0
    stream_length: int = 300
    chat_public_url: str = "http://localhost:8080/chat"
    identity_internal_url: str = "http://localhost:8091"
    bot_mode: Literal["polling", "webhook", "off"] = "polling"
    webhook_secret: SecretStr = SecretStr("dev-webhook-secret")
    telegram_token: SecretStr | None = None
    telegram_api_url: str = "https://api.telegram.org"
    telegram_username: str | None = None
    bale_token: SecretStr | None = None
    bale_api_url: str = "https://tapi.bale.ai"
    bale_username: str | None = None
    kavenegar_api_key: SecretStr | None = None
    kavenegar_sender: str | None = None
    kavenegar_otp_template: str | None = None
    speech_url: str | None = None
    speech_model: str = "Systran/faster-whisper-small"
    speech_language: str | None = None
    speech_api_key: SecretStr | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
