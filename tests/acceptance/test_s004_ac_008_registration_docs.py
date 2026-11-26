"""Acceptance tests for spec 004 AC-008-01 .. AC-008-05 — registration, example, docs."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from app.adapters.calendar.calcom import CalcomCalendarGateway
from app.adapters.calendar.calendly import CalendlyCalendarGateway
from app.core.tenant_config import TenantConfig
from app.core.tenant_factories import default_factories
from app.core.tenant_loader import load_tenants
from app.domain.errors import TenantConfigError
from tests.support.calendar_stubs import provider_tenant

ROOT = Path(__file__).resolve().parents[2]
ENV = "CALENDAR_API_KEY_ACME"


def test_ac_008_01_calcom_registered(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ENV, "k")

    built = default_factories().calendar.build(provider_tenant("calcom"))

    assert isinstance(built, CalcomCalendarGateway)


def test_ac_008_02_calendly_registered(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ENV, "k")

    built = default_factories().calendar.build(provider_tenant("calendly"))

    assert isinstance(built, CalendlyCalendarGateway)


def test_ac_008_03_missing_secret_stops_startup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(ENV, raising=False)
    data = provider_tenant("calcom").model_dump(mode="json")
    (tmp_path / "acme.yml").write_text(yaml.safe_dump(data), encoding="utf-8")

    with pytest.raises(TenantConfigError) as caught:
        load_tenants(tmp_path)

    message = str(caught.value)
    assert "acme.yml" in message
    assert "calendar.api_key_env" in message
    assert ENV in message


def test_ac_008_04_example_documents_both_providers_and_validates() -> None:
    text = (ROOT / "config" / "tenants" / "example.yml").read_text(encoding="utf-8")

    for provider in ("calcom", "calendly"):
        assert f"provider: {provider}" in text
    assert text.count("booking_email_domain") >= 2
    assert text.count("event_type_id") >= 2
    config = TenantConfig.model_validate(yaml.safe_load(text))
    assert config.calendar.provider == "in_memory"


def test_ac_008_05_readme_documents_providers() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    assert "Cal.com" in readme and "Calendly" in readme
    assert "Booksy" in readme and "unsupported" in readme.lower()
    assert "<booking_email_domain>" in readme
    assert "WhatsApp" in readme
    assert "Cal.com booking notes only" in readme
    assert "never sent to Calendly" in readme
    assert "one event type" in readme
    assert "multi-staff tenants need a paid" in readme
