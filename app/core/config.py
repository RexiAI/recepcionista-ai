"""Settings from environment variables (never hardcoded secrets)."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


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

    database_url: str = "sqlite:///./receptionist.db"


def load_settings() -> Settings:
    """Read settings from the environment (and ``.env`` when present)."""
    return Settings()
