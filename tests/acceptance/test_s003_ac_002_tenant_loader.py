"""Acceptance tests for spec 003 AC-002-01 .. AC-002-14 — tenant config loader."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

from app.core.config import Settings
from app.core.container import build_container
from app.core.tenant_loader import TENANTS_DIR_ENV, load_tenants
from app.domain.errors import TenantConfigError
from app.main import create_app
from tests.support.builders import es_followup, make_tenant_data

FOLLOWUP_PLAN = {
    "id": "es_whatsapp_30",
    "voice_minutes_per_month": 0,
    "whatsapp_followups_per_month": 1,
}


def write(directory: Path, name: str, **overrides: Any) -> Path:
    stem = name.removesuffix(".yml")
    data = make_tenant_data(tenant_id=stem, **overrides)
    path = directory / name
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path


def two_tenants(directory: Path) -> None:
    write(directory, "acme.yml")
    write(
        directory,
        "beta.yml",
        voice={"provider": "in_memory", "phone_number": "+13055550121"},
        whatsapp={"provider": "in_memory", "phone_number_id": "1002"},
    )


def test_ac_002_01_loads_all_tenant_files_except_example(tmp_path: Path) -> None:
    two_tenants(tmp_path)
    write(tmp_path, "example.yml")

    assert set(load_tenants(tmp_path)) == {"acme", "beta"}


def test_ac_002_02_directory_comes_from_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write(tmp_path, "acme.yml")
    monkeypatch.setenv(TENANTS_DIR_ENV, str(tmp_path))

    assert set(load_tenants()) == {"acme"}


def test_ac_002_03_malformed_yaml_names_the_file(tmp_path: Path) -> None:
    (tmp_path / "acme.yml").write_text("tenant_id: [unclosed", encoding="utf-8")

    with pytest.raises(TenantConfigError, match="acme.yml"):
        load_tenants(tmp_path)


def test_ac_002_04_schema_error_names_file_and_key(tmp_path: Path) -> None:
    write(tmp_path, "acme.yml", contact_mode="sms")

    with pytest.raises(TenantConfigError) as caught:
        load_tenants(tmp_path)

    assert "acme.yml" in str(caught.value)
    assert "contact_mode" in str(caught.value)


def test_ac_002_05_file_stem_must_match_tenant_id(tmp_path: Path) -> None:
    path = write(tmp_path, "acme.yml")
    path.write_text(path.read_text().replace("tenant_id: acme", "tenant_id: beta"))

    with pytest.raises(TenantConfigError) as caught:
        load_tenants(tmp_path)

    assert "acme.yml" in str(caught.value)
    assert "tenant_id" in str(caught.value)


def test_ac_002_06_missing_env_var_is_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("CALENDAR_API_KEY_ACME", raising=False)
    write(
        tmp_path,
        "acme.yml",
        calendar={"provider": "in_memory", "api_key_env": "CALENDAR_API_KEY_ACME"},
    )

    with pytest.raises(TenantConfigError) as caught:
        load_tenants(tmp_path)

    message = str(caught.value)
    assert "acme.yml" in message
    assert "calendar.api_key_env" in message
    assert "CALENDAR_API_KEY_ACME" in message


def test_ac_002_07_empty_env_var_counts_as_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("X_KEY", "")
    write(tmp_path, "acme.yml", calendar={"provider": "in_memory", "api_key_env": "X_KEY"})

    with pytest.raises(TenantConfigError, match="X_KEY"):
        load_tenants(tmp_path)


def test_ac_002_08_duplicate_voice_number_across_tenants(tmp_path: Path) -> None:
    write(tmp_path, "acme.yml")
    write(tmp_path, "beta.yml", whatsapp={"provider": "in_memory", "phone_number_id": "1002"})

    with pytest.raises(TenantConfigError) as caught:
        load_tenants(tmp_path)

    message = str(caught.value)
    assert "acme.yml" in message
    assert "beta.yml" in message
    assert "voice.phone_number" in message


def test_ac_002_09_duplicate_whatsapp_phone_number_id(tmp_path: Path) -> None:
    write(tmp_path, "acme.yml")
    write(tmp_path, "beta.yml", voice={"provider": "in_memory", "phone_number": "+13055550121"})

    with pytest.raises(TenantConfigError, match="whatsapp.phone_number_id"):
        load_tenants(tmp_path)


def test_ac_002_10_directory_with_only_example_is_refused(tmp_path: Path) -> None:
    write(tmp_path, "example.yml")

    with pytest.raises(TenantConfigError):
        load_tenants(tmp_path)


def test_ac_002_10b_missing_directory_is_refused(tmp_path: Path) -> None:
    with pytest.raises(TenantConfigError):
        load_tenants(tmp_path / "nope")


def test_ac_002_11_app_refuses_to_start_on_invalid_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write(tmp_path, "acme.yml", contact_mode="sms")
    monkeypatch.setenv(TENANTS_DIR_ENV, str(tmp_path))

    with pytest.raises(TenantConfigError):
        create_app(settings=Settings(_env_file=None))
    with pytest.raises(TenantConfigError):
        build_container(Settings(_env_file=None))


def test_ac_002_12_duplicate_telephony_number_across_tenants(tmp_path: Path) -> None:
    telephony = {"phone_number": "+34910000000"}
    write(tmp_path, "acme.yml", **es_followup(telephony=telephony))
    write(
        tmp_path,
        "beta.yml",
        **es_followup(
            telephony=telephony,
            whatsapp={"provider": "in_memory", "phone_number_id": "1002"},
        ),
    )

    with pytest.raises(TenantConfigError) as caught:
        load_tenants(tmp_path)

    message = str(caught.value)
    assert "acme.yml" in message
    assert "beta.yml" in message
    assert "telephony.phone_number" in message


def test_ac_002_13_telephony_colliding_with_another_voice_number(tmp_path: Path) -> None:
    write(tmp_path, "acme.yml")
    write(
        tmp_path,
        "beta.yml",
        contact_mode="whatsapp_followup",
        voice=None,
        plan={
            "id": "es_whatsapp_30",
            "voice_minutes_per_month": 0,
            "whatsapp_followups_per_month": 1,
        },
        telephony={"phone_number": "+13055550120"},
        whatsapp={"provider": "in_memory", "phone_number_id": "1002"},
    )

    with pytest.raises(TenantConfigError) as caught:
        load_tenants(tmp_path)

    assert "acme.yml" in str(caught.value)
    assert "beta.yml" in str(caught.value)


def test_ac_002_14_same_number_in_voice_and_telephony_of_one_tenant_is_allowed(
    tmp_path: Path,
) -> None:
    write(tmp_path, "acme.yml", telephony={"phone_number": "+13055550120"})

    assert set(load_tenants(tmp_path)) == {"acme"}
