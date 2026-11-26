"""Unit tests for tenant-config edge cases not spelled out as scenarios."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from app.adapters.voice.in_memory import InMemoryVoicePlatform
from app.core.tenant_config import TenantConfig
from app.core.tenant_loader import load_tenants
from app.domain.errors import TenantConfigError
from app.domain.result import Err, Ok
from tests.support.builders import make_tenant, make_tenant_data
from tests.support.payloads import end_of_call


def test_config_is_frozen() -> None:
    with pytest.raises(ValidationError):
        make_tenant().tenant_id = "other"  # type: ignore[misc]


def test_numeric_locale_region_is_shape_checked_only() -> None:
    assert make_tenant(locale="es-419").locale == "es-419"


def test_script_subtag_locale_is_accepted() -> None:
    assert make_tenant(locale="zh-Hans-US").locale == "zh-Hans-US"


def test_empty_staff_list_is_accepted() -> None:
    assert make_tenant(staff=[]).staff == ()


def test_staff_entry_needs_non_empty_fields() -> None:
    with pytest.raises(ValidationError):
        TenantConfig.model_validate(make_tenant_data(staff=[{"name": "", "provider_id": "x"}]))


def test_empty_whatsapp_phone_number_id_rejected() -> None:
    data = make_tenant_data()
    data["whatsapp"]["phone_number_id"] = ""
    with pytest.raises(ValidationError):
        TenantConfig.model_validate(data)


def test_non_mapping_yaml_is_a_config_error(tmp_path: Path) -> None:
    (tmp_path / "acme.yml").write_text("- a\n- b\n", encoding="utf-8")

    with pytest.raises(TenantConfigError, match="acme.yml"):
        load_tenants(tmp_path)


def test_env_secret_value_is_never_in_the_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SET_KEY", "s3cr3t-value")
    monkeypatch.delenv("MISSING_KEY", raising=False)
    data = make_tenant_data(
        calendar={"provider": "in_memory", "api_key_env": "SET_KEY"},
        voice={
            "provider": "in_memory",
            "phone_number": "+13055550120",
            "api_key_env": "MISSING_KEY",
        },
    )
    (tmp_path / "acme.yml").write_text(yaml.safe_dump(data), encoding="utf-8")

    with pytest.raises(TenantConfigError) as caught:
        load_tenants(tmp_path)

    assert "voice.api_key_env" in str(caught.value)
    assert "s3cr3t-value" not in str(caught.value)


def test_in_memory_voice_payload_without_cost_yields_null_cost() -> None:
    result = InMemoryVoicePlatform().normalize_end_of_call(end_of_call(cost_minor_units=None))

    assert isinstance(result, Ok)
    assert result.value.cost_minor_units is None


def test_in_memory_voice_unsupported_language_is_a_parse_error() -> None:
    result = InMemoryVoicePlatform().normalize_end_of_call(
        end_of_call(detected_languages=["fr-FR"])
    )

    assert isinstance(result, Err)
    assert result.error.field == "detected_languages"


def test_in_memory_voice_unknown_outcome_is_a_parse_error() -> None:
    result = InMemoryVoicePlatform().normalize_end_of_call(end_of_call(outcome="maybe"))

    assert isinstance(result, Err)
    assert result.error.field == "outcome"


def test_in_memory_voice_negative_duration_is_a_parse_error() -> None:
    result = InMemoryVoicePlatform().normalize_end_of_call(end_of_call(duration_seconds=-1))

    assert isinstance(result, Err)
    assert result.error.field == "duration_seconds"
