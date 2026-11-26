"""Acceptance tests for spec 003 AC-005-01 .. AC-005-07 — per-tenant containers."""

from __future__ import annotations

from typing import Any

from app.core.config import Settings
from app.core.tenant_config import TenantConfig
from app.core.tenant_factories import default_factories
from app.core.tenants import TenantRegistry
from tests.support.builders import es_followup, make_tenant

FOLLOWUP_PLAN = {
    "id": "es_whatsapp_30",
    "voice_minutes_per_month": 0,
    "whatsapp_followups_per_month": 30,
}


def registry_of(*tenants: TenantConfig) -> TenantRegistry:
    configs = {t.tenant_id: t for t in tenants}
    return TenantRegistry.from_configs(configs, default_factories())


def beta(**overrides: Any) -> TenantConfig:
    return make_tenant(
        tenant_id="beta",
        **es_followup(whatsapp={"provider": "in_memory", "phone_number_id": "1002"}, **overrides),
    )


def test_ac_005_01_resolve_by_called_number() -> None:
    acme = make_tenant()
    other = make_tenant(
        tenant_id="beta",
        voice={"provider": "in_memory", "phone_number": "+13055550121"},
        whatsapp={"provider": "in_memory", "phone_number_id": "1002"},
    )

    found = registry_of(acme, other).by_called_number("+13055550121")

    assert found is not None
    assert found.config.tenant_id == "beta"


def test_ac_005_02_resolve_by_whatsapp_phone_number_id() -> None:
    found = registry_of(make_tenant()).by_whatsapp_phone_number_id("1001")

    assert found is not None
    assert found.config.tenant_id == "acme"


def test_ac_005_03_no_match_returns_none_without_default_fallback() -> None:
    registry = registry_of(
        make_tenant(),
        make_tenant(
            tenant_id="default",
            voice={"provider": "in_memory", "phone_number": "+13055550122"},
            whatsapp={"provider": "in_memory", "phone_number_id": "1"},
        ),
    )

    assert registry.by_called_number("+13055550199") is None


def test_ac_005_04_whatsapp_followup_tenant_has_no_voice_adapter() -> None:
    registry = registry_of(beta())

    container = registry.by_tenant_id("beta")

    assert container is not None
    assert container.voice is None
    assert registry.by_called_number("+13055550120") is None


def test_ac_005_05_policy_keys_are_gone_from_settings() -> None:
    fields = set(Settings.model_fields)

    assert {"database_url", "webhook_secret"} <= fields
    assert not fields & {
        "owner_phone",
        "slot_length_minutes",
        "booking_horizon_days",
        "calendar_timezone",
    }


def test_ac_005_06_resolve_by_telephony_number() -> None:
    registry = registry_of(beta(telephony={"phone_number": "+34910000000"}))

    found = registry.by_telephony_number("+34910000000")

    assert found is not None
    assert found.config.tenant_id == "beta"


def test_ac_005_07_telephony_lookup_without_match_returns_none() -> None:
    assert (
        registry_of(beta(telephony={"phone_number": "+34910000000"})).by_telephony_number(
            "+34919999999"
        )
        is None
    )
