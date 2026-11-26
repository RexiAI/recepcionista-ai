"""Acceptance tests for spec 003 AC-001-01 .. AC-001-30 — tenant config schema."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest
from pydantic import ValidationError

from app.core.tenant_config import TenantConfig
from tests.support.builders import es_followup, make_tenant_data


def failed_keys(data: dict[str, Any]) -> set[str]:
    with pytest.raises(ValidationError) as caught:
        TenantConfig.model_validate(data)
    return {".".join(str(part) for part in err["loc"]) for err in caught.value.errors()}


def valid(**overrides: Any) -> dict[str, Any]:
    return make_tenant_data(**overrides)


def nested(path: str, value: Any, base: dict[str, Any] | None = None) -> dict[str, Any]:
    data = deepcopy(base or valid())
    *parents, leaf = path.split(".")
    node = data
    for part in parents:
        node = node[part]
    node[leaf] = value
    return data


def followup(**overrides: Any) -> dict[str, Any]:
    return make_tenant_data(**es_followup(**overrides))


def test_ac_001_01_valid_ai_voice_tenant_is_accepted() -> None:
    assert TenantConfig.model_validate(valid()).tenant_id == "acme"


def test_ac_001_02_whatsapp_followup_without_voice_is_accepted() -> None:
    TenantConfig.model_validate(followup())


def test_ac_001_03_unknown_contact_mode_rejected() -> None:
    assert "contact_mode" in failed_keys(valid(contact_mode="sms"))


def test_ac_001_04_ai_voice_without_voice_rejected() -> None:
    assert "voice" in failed_keys(valid(voice=None))


def test_ac_001_05_missing_whatsapp_rejected() -> None:
    assert "whatsapp" in failed_keys(valid(whatsapp=None))


def test_ac_001_06_invalid_timezone_rejected() -> None:
    assert "timezone" in failed_keys(valid(timezone="Mars/Olympus"))


def test_ac_001_07_unknown_nested_key_rejected() -> None:
    assert "calendar.colour" in failed_keys(nested("calendar.colour", "red"))


def test_ac_001_08_unknown_calendar_provider_rejected() -> None:
    assert "calendar.provider" in failed_keys(nested("calendar.provider", "outlook"))


def test_ac_001_09_non_e164_voice_number_rejected() -> None:
    assert "voice.phone_number" in failed_keys(nested("voice.phone_number", "555-1234"))


def test_ac_001_10_slot_integers_must_be_at_least_one() -> None:
    assert "slots.max_options" in failed_keys(nested("slots.max_options", 0))


def test_ac_001_11_env_reference_must_be_an_env_var_name() -> None:
    assert "calendar.api_key_env" in failed_keys(nested("calendar.api_key_env", "sk_live_abc"))


def test_ac_001_12_unimplemented_calendar_provider_rejected() -> None:
    assert "calendar.provider" in failed_keys(nested("calendar.provider", "booksy"))


def test_ac_001_13_meta_cloud_accepted_when_complete() -> None:
    data = nested("whatsapp.provider", "meta_cloud")
    data["whatsapp"].update(access_token_env="WA_TOKEN", app_secret_env="WA_APP_SECRET")
    data["whatsapp"]["templates"] = {"missed_call_followup": "missed_call_v1"}

    assert TenantConfig.model_validate(data).whatsapp.provider == "meta_cloud"


def test_ac_001_14_valid_locale_and_country_accepted() -> None:
    es = valid(locale="es-ES", country="ES", owner_phone="+34612345678")
    es["voice"]["phone_number"] = "+34912345678"
    TenantConfig.model_validate(es)


def test_ac_001_15_malformed_locale_rejected() -> None:
    assert "locale" in failed_keys(valid(locale="spanish"))


def test_ac_001_16_malformed_country_rejected() -> None:
    assert "country" in failed_keys(valid(country="esp"))


def test_ac_001_17_country_outside_iso_list_rejected() -> None:
    assert "country" in failed_keys(valid(country="ZZ"))


def test_ac_001_18_locale_region_outside_iso_list_rejected() -> None:
    assert "locale" in failed_keys(valid(locale="es-ZZ"))


@pytest.mark.parametrize("provider", ["retell", "vapi"])
def test_ac_001_19_20_dropped_voice_providers_rejected(provider: str) -> None:
    assert "voice.provider" in failed_keys(nested("voice.provider", provider))


def test_ac_001_21_valid_plan_accepted() -> None:
    plan = {
        "id": "es_whatsapp_voice_60",
        "voice_minutes_per_month": 90,
        "whatsapp_followups_per_month": 90,
    }
    TenantConfig.model_validate(valid(plan=plan))


def test_ac_001_22_unknown_plan_id_rejected() -> None:
    assert "plan.id" in failed_keys(nested("plan.id", "gold"))


def test_ac_001_23_negative_voice_minutes_rejected() -> None:
    assert "plan.voice_minutes_per_month" in failed_keys(nested("plan.voice_minutes_per_month", -1))


def test_ac_001_24_negative_followups_rejected() -> None:
    assert "plan.whatsapp_followups_per_month" in failed_keys(
        nested("plan.whatsapp_followups_per_month", -1)
    )


def test_ac_001_25_ai_voice_with_zero_minutes_rejected() -> None:
    assert "plan.voice_minutes_per_month" in failed_keys(nested("plan.voice_minutes_per_month", 0))


def test_ac_001_26_followup_with_zero_minutes_accepted() -> None:
    TenantConfig.model_validate(followup())


def test_ac_001_27_missing_plan_rejected() -> None:
    assert "plan" in failed_keys(valid(plan=None))


def test_ac_001_28_telephony_number_accepted() -> None:
    TenantConfig.model_validate(followup(telephony={"phone_number": "+34910000000"}))


def test_ac_001_29_non_e164_telephony_number_rejected() -> None:
    keys = failed_keys(followup(telephony={"phone_number": "910000000"}))

    assert "telephony.phone_number" in keys


def test_ac_001_30_unknown_telephony_key_rejected() -> None:
    assert "telephony.provider" in failed_keys(followup(telephony={"provider": "twilio"}))
