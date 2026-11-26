"""Spec 005 AC-001 — schema extensions (admin block, staff visibility, limits, format)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from app.core.tenant_config import TenantConfig
from app.core.tenant_loader import load_tenants
from app.domain.errors import TenantConfigError
from tests.support.builders import make_tenant_data

SLOTS = {
    "max_options": 3,
    "slot_length_minutes": 60,
    "booking_horizon_days": 7,
    "display_format": "preset:es",
}


def failed_keys(**overrides: Any) -> list[str]:
    with pytest.raises(ValidationError) as raised:
        TenantConfig.model_validate(make_tenant_data(**overrides))
    return [".".join(str(p) for p in e["loc"]) for e in raised.value.errors()]


def test_s005_ac_001_01_admin_block_and_display_format_accepted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ACME_ADMIN_HASH", "x")
    data = make_tenant_data(admin={"password_hash_env": "ACME_ADMIN_HASH"})
    (tmp_path / "acme.yml").write_text(yaml.safe_dump(data), encoding="utf-8")

    loaded = load_tenants(tmp_path)

    assert loaded["acme"].admin is not None
    assert loaded["acme"].slots.display_format == "preset:es"


def test_s005_ac_001_02_admin_block_optional() -> None:
    config = TenantConfig.model_validate(make_tenant_data())

    assert config.admin is None


def test_s005_ac_001_03_staff_visible_defaults_true() -> None:
    config = TenantConfig.model_validate(make_tenant_data())

    assert config.staff[0].visible is True


def test_s005_ac_001_04_all_staff_hidden_rejected() -> None:
    staff = [{"name": "Juan", "provider_id": "j", "visible": False}]

    assert "staff" in failed_keys(staff=staff)


@pytest.mark.parametrize("value", [1, 10])
def test_s005_ac_001_05_max_options_boundaries_load(value: int) -> None:
    config = TenantConfig.model_validate(make_tenant_data(slots={**SLOTS, "max_options": value}))

    assert config.slots.max_options == value


@pytest.mark.parametrize("value", [0, 11])
def test_s005_ac_001_05_max_options_out_of_range_rejected(value: int) -> None:
    assert "slots.max_options" in failed_keys(slots={**SLOTS, "max_options": value})


def test_s005_ac_001_06_unknown_preset_rejected() -> None:
    assert "slots.display_format" in failed_keys(slots={**SLOTS, "display_format": "preset:fr"})


def test_s005_ac_001_07_committed_files_still_valid() -> None:
    for name in ("default.yml", "example.yml"):
        data = yaml.safe_load(Path("config/tenants", name).read_text(encoding="utf-8"))
        assert TenantConfig.model_validate(data).slots.display_format == "preset:es"


def test_s005_ac_001_08_admin_env_ref_checked_by_loader(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("ACME_ADMIN_HASH", raising=False)
    data = make_tenant_data(admin={"password_hash_env": "ACME_ADMIN_HASH"})
    (tmp_path / "acme.yml").write_text(yaml.safe_dump(data), encoding="utf-8")

    with pytest.raises(TenantConfigError) as raised:
        load_tenants(tmp_path)

    message = str(raised.value)
    assert "acme.yml" in message and "admin.password_hash_env" in message
    assert "ACME_ADMIN_HASH" in message


def test_s005_ac_001_09_strftime_display_format_rejected() -> None:
    directive_format = "%d/%m %H:%M"

    assert "slots.display_format" in failed_keys(
        slots={**SLOTS, "display_format": directive_format}
    )
