"""Unit tests for environment-driven settings."""

from __future__ import annotations

import pytest

from app.core.config import Settings, load_settings


def test_defaults_are_safe() -> None:
    settings = Settings(_env_file=None)

    assert settings.webhook_secret is None


def test_environment_overrides_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RECEPTIONIST_WEBHOOK_SECRET", "s3cret")

    settings = load_settings()

    assert settings.webhook_secret == "s3cret"


def test_unprefixed_environment_variables_are_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WEBHOOK_SECRET", "leaked-from-another-service")

    assert load_settings().webhook_secret is None


def test_settings_are_immutable() -> None:
    settings = Settings(_env_file=None)

    with pytest.raises(ValueError):
        settings.webhook_secret = "changed"  # type: ignore[misc]
