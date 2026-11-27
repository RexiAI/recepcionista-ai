"""Acceptance tests for spec 004 AC-002-01 .. AC-002-11 — calcom / calendly schema."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest
from pydantic import ValidationError

from app.core.tenant_config import TenantConfig
from tests.support.builders import make_tenant_data

CAL_STAFF = [{"name": "Ana", "provider_id": "ana", "event_type_id": "12345"}]
CLY_STAFF = [
    {
        "name": "Ana",
        "provider_id": "ana",
        "event_type_id": "https://api.calendly.com/event_types/ABC",
    }
]


def provider_data(provider: str, **calendar: Any) -> dict[str, Any]:
    staff = CAL_STAFF if provider == "calcom" else CLY_STAFF
    block: dict[str, Any] = {
        "provider": provider,
        "api_key_env": "CALENDAR_API_KEY_ACME",
        "booking_email_domain": "book.example.com",
    }
    block.update(calendar)
    return make_tenant_data(
        calendar={k: v for k, v in block.items() if v is not None}, staff=deepcopy(staff)
    )


def failed_keys(data: dict[str, Any]) -> set[str]:
    with pytest.raises(ValidationError) as caught:
        TenantConfig.model_validate(data)
    return {".".join(str(part) for part in err["loc"]) for err in caught.value.errors()}


def test_ac_002_01_calcom_tenant_accepted() -> None:
    TenantConfig.model_validate(provider_data("calcom"))


def test_ac_002_02_calendly_tenant_accepted() -> None:
    TenantConfig.model_validate(provider_data("calendly", api_key_env="CALENDLY_PAT_ACME"))


def test_ac_002_03_booksy_still_rejected() -> None:
    assert "calendar.provider" in failed_keys(provider_data("booksy"))


def test_ac_002_04_missing_api_key_env() -> None:
    assert "calendar.api_key_env" in failed_keys(provider_data("calcom", api_key_env=None))


def test_ac_002_05_missing_booking_email_domain() -> None:
    keys = failed_keys(provider_data("calendly", booking_email_domain=None))

    assert "calendar.booking_email_domain" in keys


def test_ac_002_06_invalid_booking_email_domain() -> None:
    keys = failed_keys(provider_data("calcom", booking_email_domain="localhost"))

    assert "calendar.booking_email_domain" in keys


def test_ac_002_07_in_memory_needs_no_provider_settings() -> None:
    data = make_tenant_data(calendar={"provider": "in_memory"})
    data["staff"] = [{"name": "Pat", "provider_id": "p1"}]

    TenantConfig.model_validate(data)


def test_ac_002_08_missing_event_type_id_on_second_staff() -> None:
    data = provider_data("calcom")
    data["staff"].append({"name": "Luis", "provider_id": "luis"})

    assert "staff.1.event_type_id" in failed_keys(data)


def test_ac_002_09_calcom_event_type_id_must_be_numeric() -> None:
    data = provider_data("calcom")
    data["staff"][0]["event_type_id"] = "abc"

    assert "staff.0.event_type_id" in failed_keys(data)


def test_ac_002_10_calendly_event_type_id_must_be_a_uri() -> None:
    data = provider_data("calendly")
    data["staff"][0]["event_type_id"] = "12345"

    assert "staff.0.event_type_id" in failed_keys(data)


def test_ac_002_11_provider_tenant_needs_staff() -> None:
    data = provider_data("calendly")
    data["staff"] = []

    assert "staff" in failed_keys(data)
