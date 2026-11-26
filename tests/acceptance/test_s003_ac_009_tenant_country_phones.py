"""Acceptance tests for spec 003 AC-009-01 .. AC-009-09 — per-tenant-country phones."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from app.adapters.sms.in_memory import InMemorySmsGateway
from app.core.tenant_config import TenantConfig
from app.core.tenant_factories import default_factories
from app.domain.errors import SmsErrorKind
from app.domain.phones import is_valid_for_country
from app.domain.result import Err, Ok
from tests.support.builders import es_followup, make_tenant, make_tenant_data

ROOT = Path(__file__).resolve().parents[2]


def failed_keys(data: dict[str, Any]) -> set[str]:
    with pytest.raises(ValidationError) as caught:
        TenantConfig.model_validate(data)
    return {".".join(str(part) for part in err["loc"]) for err in caught.value.errors()}


def es(**overrides: Any) -> dict[str, Any]:
    return make_tenant_data(**es_followup(**overrides))


def test_ac_009_01_es_tenant_with_spanish_owner_accepted() -> None:
    TenantConfig.model_validate(es(owner_phone="+34612345678"))


def test_ac_009_02_es_tenant_with_us_owner_refused() -> None:
    assert "owner_phone" in failed_keys(es(owner_phone="+13055550101"))


def test_ac_009_03_us_tenant_with_305_owner_accepted() -> None:
    make_tenant(owner_phone="+13055550101")


def test_ac_009_04_us_tenant_with_spanish_voice_number_refused() -> None:
    data = make_tenant_data()
    data["voice"]["phone_number"] = "+34912345678"

    assert "voice.phone_number" in failed_keys(data)


def test_ac_009_05_telephony_number_checked_against_tenant_country() -> None:
    assert "telephony.phone_number" in failed_keys(es(telephony={"phone_number": "+13055550102"}))


def test_ac_009_06_well_formed_but_invalid_number_refused() -> None:
    assert "owner_phone" in failed_keys(es(owner_phone="+34000000000"))


def test_ac_009_07_sms_to_owner_in_es_tenant_delivered() -> None:
    sms = default_factories().sms.build(make_tenant(**es_followup()))

    assert sms.send("+34612345678", "nueva llamada") == Ok(None)
    assert sms.messages == [("+34612345678", "nueva llamada")]  # type: ignore[attr-defined]


def test_ac_009_08_sms_to_foreign_number_from_es_tenant_refused() -> None:
    sms = default_factories().sms.build(make_tenant(**es_followup()))

    result = sms.send("+13055550101", "x")

    assert isinstance(result, Err)
    assert result.error.kind is SmsErrorKind.INVALID_RECIPIENT
    assert sms.messages == []  # type: ignore[attr-defined]


def test_ac_009_09_sms_gateway_no_longer_us_only() -> None:
    source = (ROOT / "app/adapters/sms/in_memory.py").read_text()

    assert "is_us_e164" not in source


@pytest.mark.parametrize(
    ("number", "country", "expected"),
    [
        ("+34612345678", "ES", True),
        ("+34612345678", "US", False),
        ("not-a-number", "ES", False),
        ("", "US", False),
        ("3055550101", "US", False),
    ],
)
def test_is_valid_for_country(number: str, country: str, expected: bool) -> None:
    assert is_valid_for_country(number, country) is expected


def test_sms_gateway_type_is_in_memory() -> None:
    assert isinstance(default_factories().sms.build(make_tenant()), InMemorySmsGateway)
