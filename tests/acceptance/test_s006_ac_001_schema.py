"""Acceptance tests for spec 006 AC-001-01 .. AC-001-10 — meta_cloud schema, routing."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest
import yaml

from app.adapters.messaging.meta_cloud import MetaCloudMessagingGateway
from app.core.tenant_config import TenantConfig
from app.core.tenant_factories import default_factories
from app.core.tenant_loader import load_tenants
from app.domain.errors import TenantConfigError
from tests.support.whatsapp import wa_data

EXAMPLE = Path("config/tenants/example.yml")


def meta_data(**overrides: Any) -> dict[str, Any]:
    data = wa_data(**overrides)
    data["whatsapp"] = {
        "provider": "meta_cloud",
        "phone_number_id": "111",
        "access_token_env": "WA_TOKEN",
        "app_secret_env": "WA_APP_SECRET",
        "templates": {"missed_call_followup": "missed_call_v1"},
    }
    return data


def load(tmp_path: Path, data: dict[str, Any]) -> dict[str, TenantConfig]:
    (tmp_path / f"{data['tenant_id']}.yml").write_text(yaml.safe_dump(data), encoding="utf-8")
    return load_tenants(tmp_path)


def message_of(tmp_path: Path, data: dict[str, Any]) -> str:
    with pytest.raises(TenantConfigError) as caught:
        load(tmp_path, data)
    return str(caught.value)


@pytest.fixture(autouse=True)
def _env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WA_TOKEN", "tok")
    monkeypatch.setenv("WA_APP_SECRET", "sec")


def test_ac_001_01_meta_cloud_tenant_loads(tmp_path: Path) -> None:
    tenants = load(tmp_path, meta_data())

    gateway = default_factories().messaging.build(tenants["t1"])
    assert isinstance(gateway, MetaCloudMessagingGateway)


def test_ac_001_02_meta_cloud_without_app_secret_env(tmp_path: Path) -> None:
    data = meta_data()
    del data["whatsapp"]["app_secret_env"]

    message = message_of(tmp_path, data)

    assert "t1.yml" in message and "whatsapp.app_secret_env" in message


def test_ac_001_03_meta_cloud_without_template(tmp_path: Path) -> None:
    data = meta_data()
    data["whatsapp"]["templates"] = {}

    assert "whatsapp.templates.missed_call_followup" in message_of(tmp_path, data)


def test_ac_001_04_followup_requires_telephony_number(tmp_path: Path) -> None:
    data = wa_data()
    del data["telephony"]

    assert "telephony.phone_number" in message_of(tmp_path, data)


def test_ac_001_05_invalid_telephony_number(tmp_path: Path) -> None:
    data = wa_data(telephony={"phone_number": "612345678"})

    assert "telephony.phone_number" in message_of(tmp_path, data)


def test_ac_001_06_example_documents_new_keys() -> None:
    text = EXAMPLE.read_text(encoding="utf-8")

    for key in (
        "telephony:",
        "phone_number:",
        "access_token_env",
        "app_secret_env",
        "missed_call_followup",
        "price_minor_units",
        "currency",
        "address",
    ):
        assert key in text


def test_ac_001_07_optional_price_and_address_load(tmp_path: Path) -> None:
    data = wa_data(business={"address": "Calle Mayor 1", "currency": "EUR"})
    data["staff"][0]["price_minor_units"] = 2500

    tenant = load(tmp_path, data)["t1"]

    assert tenant.staff[0].price_minor_units == 2500
    assert tenant.business is not None and tenant.business.currency == "EUR"
    assert tenant.business.address == "Calle Mayor 1"


def test_ac_001_08_price_without_currency(tmp_path: Path) -> None:
    data = wa_data()
    data["staff"][0]["price_minor_units"] = 2500

    assert "business.currency" in message_of(tmp_path, data)


def test_ac_001_09_negative_price(tmp_path: Path) -> None:
    data = wa_data(business={"currency": "EUR"})
    data["staff"][0]["price_minor_units"] = -1

    assert "staff.0.price_minor_units" in message_of(tmp_path, data)


def test_ac_001_10_no_business_no_prices(tmp_path: Path) -> None:
    data = deepcopy(wa_data())

    assert load(tmp_path, data)["t1"].business is None
