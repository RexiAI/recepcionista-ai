"""Acceptance tests for spec 007 AC-006-05/06, AC-007-01/02, AC-010-01/04/05 — config."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.tenant_config import TenantConfig
from tests.support.whatsapp import wa_data


def failed_keys(data: dict[str, object]) -> list[str]:
    with pytest.raises(ValidationError) as caught:
        TenantConfig.model_validate(data)
    return [".".join(str(p) for p in e["loc"]) for e in caught.value.errors()]


def test_ac_006_05_default_quiet_hours_is_24() -> None:
    assert TenantConfig.model_validate(wa_data()).handoff.quiet_hours == 24


def test_ac_006_06_quiet_hours_zero_rejected() -> None:
    assert "handoff.quiet_hours" in failed_keys(wa_data(handoff={"quiet_hours": 0}))


def test_ac_007_01_default_transport_is_web_inbox() -> None:
    assert TenantConfig.model_validate(wa_data()).handoff.transport == "web_inbox"


def test_ac_007_02_invalid_transport_rejected() -> None:
    assert "handoff.transport" in failed_keys(wa_data(handoff={"transport": "sms"}))


def test_coexistence_transport_and_token_hash_load() -> None:
    digest = "a" * 64
    config = TenantConfig.model_validate(
        wa_data(handoff={"transport": "coexistence_app", "inbox_token_sha256": digest})
    )

    assert config.handoff.transport == "coexistence_app"
    assert config.handoff.inbox_token_sha256 == digest


def test_token_hash_must_be_sha256_hex() -> None:
    assert "handoff.inbox_token_sha256" in failed_keys(
        wa_data(handoff={"inbox_token_sha256": "plain-token"})
    )


def test_ac_010_01_default_retention_is_90_days(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("RECEPTIONIST_MESSAGE_LOG_RETENTION_DAYS", raising=False)

    assert Settings(_env_file=None).message_log_retention_days == 90


def rejected_message(monkeypatch: pytest.MonkeyPatch, value: str) -> str:
    monkeypatch.setenv("RECEPTIONIST_MESSAGE_LOG_RETENTION_DAYS", value)
    with pytest.raises(ValidationError) as caught:
        Settings(_env_file=None)
    return str(caught.value)


def test_ac_010_04_retention_zero_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    assert "RECEPTIONIST_MESSAGE_LOG_RETENTION_DAYS" in rejected_message(monkeypatch, "0")


def test_ac_010_05_retention_above_max_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    assert "RECEPTIONIST_MESSAGE_LOG_RETENTION_DAYS" in rejected_message(monkeypatch, "366")


@pytest.mark.parametrize("value", ["-5", "abc"])
def test_retention_negative_or_non_numeric_rejected(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    assert "RECEPTIONIST_MESSAGE_LOG_RETENTION_DAYS" in rejected_message(monkeypatch, value)


@pytest.mark.parametrize("value", ["1", "365"])
def test_retention_boundaries_accepted(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("RECEPTIONIST_MESSAGE_LOG_RETENTION_DAYS", value)

    assert Settings(_env_file=None).message_log_retention_days == int(value)
