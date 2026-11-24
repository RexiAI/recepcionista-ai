"""Unit tests for environment-driven settings."""

from __future__ import annotations

import pytest

from app.core.config import Settings, load_settings


def test_defaults_are_safe() -> None:
    settings = Settings(_env_file=None)

    assert settings.webhook_secret is None
    assert settings.owner_phone == ""
    assert settings.slot_length_minutes == 60
    assert settings.booking_horizon_days == 7
    assert settings.calendar_timezone == "America/New_York"


def test_environment_overrides_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RECEPTIONIST_OWNER_PHONE", "+13055550199")
    monkeypatch.setenv("RECEPTIONIST_WEBHOOK_SECRET", "s3cret")
    monkeypatch.setenv("RECEPTIONIST_SLOT_LENGTH_MINUTES", "30")
    monkeypatch.setenv("RECEPTIONIST_BOOKING_HORIZON_DAYS", "3")

    settings = load_settings()

    assert settings.owner_phone == "+13055550199"
    assert settings.webhook_secret == "s3cret"
    assert settings.slot_length_minutes == 30
    assert settings.booking_horizon_days == 3


def test_unprefixed_environment_variables_are_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WEBHOOK_SECRET", "leaked-from-another-service")

    assert load_settings().webhook_secret is None


def test_settings_are_immutable() -> None:
    settings = Settings(_env_file=None)

    with pytest.raises(ValueError):
        settings.webhook_secret = "changed"  # type: ignore[misc]
