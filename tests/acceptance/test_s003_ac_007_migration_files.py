"""Acceptance tests for spec 003 AC-007-01 .. AC-007-06 — committed tenant files."""

from __future__ import annotations

import subprocess
from pathlib import Path

import yaml

from app.core.config import Settings
from app.core.container import build_container
from app.core.tenant_config import TenantConfig
from app.core.tenant_loader import load_tenants
from app.domain.result import Ok

ROOT = Path(__file__).resolve().parents[2]
TENANTS = ROOT / "config" / "tenants"
PLAN_IDS = {"es_whatsapp_30", "es_whatsapp_voice_60", "us_premium_600"}


def committed() -> list[TenantConfig]:
    example = TenantConfig.model_validate(yaml.safe_load((TENANTS / "example.yml").read_text()))
    return [example, load_tenants(TENANTS)["default"]]


def test_ac_007_01_example_validates() -> None:
    assert committed()[0].tenant_id == "example"


def test_ac_007_02_default_carries_former_env_policy_values() -> None:
    default = load_tenants(TENANTS)["default"]

    assert default.slots.slot_length_minutes == 60
    assert default.slots.booking_horizon_days == 7
    assert default.timezone == "America/New_York"


def test_ac_007_03_real_tenant_files_are_gitignored() -> None:
    def ignored(path: str) -> bool:
        return subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT).returncode == 0

    assert ignored("config/tenants/acme.yml")
    assert not ignored("config/tenants/example.yml")
    assert not ignored("config/tenants/default.yml")


def test_ac_007_04_removed_env_keys_are_documented() -> None:
    readme = (ROOT / "README.md").read_text()

    for key in (
        "RECEPTIONIST_TENANTS_DIR",
        "RECEPTIONIST_OWNER_PHONE",
        "RECEPTIONIST_SLOT_LENGTH_MINUTES",
        "RECEPTIONIST_BOOKING_HORIZON_DAYS",
        "RECEPTIONIST_CALENDAR_TIMEZONE",
    ):
        assert key in readme


def test_ac_007_05_committed_files_use_placeholder_numbers() -> None:
    example, default = committed()

    for tenant in (example, default):
        assert tenant.voice is not None
        numbers = [tenant.owner_phone, tenant.voice.phone_number]
        if tenant.telephony and tenant.telephony.phone_number:
            numbers.append(tenant.telephony.phone_number)
        assert all("+13055550100" <= number <= "+13055550199" for number in numbers)
    assert example.voice is not None and default.voice is not None
    assert example.voice.phone_number != default.voice.phone_number
    assert example.whatsapp.phone_number_id != default.whatsapp.phone_number_id


def test_ac_007_06_committed_files_include_a_valid_plan() -> None:
    assert all(tenant.plan.id in PLAN_IDS for tenant in committed())


def test_ac_007_07_placeholder_default_loads_and_owner_sms_succeeds(tmp_path: Path) -> None:
    (tmp_path / "default.yml").write_text((TENANTS / "default.yml").read_text())
    configs = load_tenants(tmp_path)

    container = build_container(Settings(_env_file=None), configs)

    tenant = container.tenants.by_tenant_id("default")
    assert tenant is not None
    assert tenant.sms.send(tenant.config.owner_phone, "hola") == Ok(None)
