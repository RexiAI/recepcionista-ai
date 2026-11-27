"""Settings from environment variables (never hardcoded secrets)."""

from __future__ import annotations

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_RETENTION_DAYS = 90
MIN_RETENTION_DAYS = 1
MAX_RETENTION_DAYS = 365


class Settings(BaseSettings):
    """Runtime configuration, read from ``RECEPTIONIST_*`` environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="RECEPTIONIST_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    # Unset means unauthenticated webhooks are refused outright (fail closed).
    webhook_secret: str | None = None

    # Unset means the matching webhook answers 503 (fail closed), never open.
    telephony_auth_token: str | None = None
    messaging_verify_token: str | None = None
    # The one platform-wide Meta App Secret every inbound webhook is signed with.
    messaging_app_secret: str | None = None
    # The externally visible origin Twilio signed against, e.g. https://api.example.com
    public_base_url: str | None = None

    # The wss:// URL of the self-hosted voice agent's media stream; unset => inbound AI calls 503.
    voice_media_stream_url: str | None = None

    database_url: str = "sqlite:///./receptionist.db"

    # Where tenant files live (the admin page writes them); same variable the loader reads.
    tenants_dir: str = "config/tenants"
    # Signs the admin session cookie; required as soon as any tenant enables the admin page.
    admin_session_secret: str | None = None

    # Personal data in the inbox message log is deleted after this many days.
    message_log_retention_days: int = DEFAULT_RETENTION_DAYS

    @field_validator("message_log_retention_days", mode="before")
    @classmethod
    def _retention_in_range(cls, value: object) -> int:
        try:
            days = int(str(value))
        except ValueError:
            days = 0
        if not MIN_RETENTION_DAYS <= days <= MAX_RETENTION_DAYS:
            raise ValueError(
                "RECEPTIONIST_MESSAGE_LOG_RETENTION_DAYS must be an integer "
                f"{MIN_RETENTION_DAYS}-{MAX_RETENTION_DAYS}"
            )
        return days


def load_settings() -> Settings:
    """Read settings from the environment (and ``.env`` when present)."""
    return Settings()
