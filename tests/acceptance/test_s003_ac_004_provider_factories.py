"""Acceptance tests for spec 003 AC-004-01 .. AC-004-07 — provider factories."""

from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.adapters.calendar.in_memory import InMemoryCalendarGateway
from app.adapters.messaging.in_memory import InMemoryMessagingGateway
from app.adapters.voice.in_memory import InMemoryVoicePlatform
from app.core.tenant_config import CALENDAR_PROVIDERS, MESSAGING_PROVIDERS, VOICE_PROVIDERS
from app.core.tenant_factories import calendar_factory, default_factories
from app.domain.errors import TenantConfigError
from app.domain.result import Ok
from tests.support.builders import make_tenant, make_tenant_data


def test_ac_004_01_calendar_uses_tenant_slot_length_and_timezone() -> None:
    madrid = ZoneInfo("Europe/Madrid")
    data = make_tenant_data(timezone="Europe/Madrid")
    data["slots"]["slot_length_minutes"] = 30
    tenant = make_tenant(**data)

    calendar = default_factories().calendar.build(tenant)

    assert isinstance(calendar, InMemoryCalendarGateway)
    start = datetime(2026, 11, 25, 9, 0, tzinfo=madrid)
    result = calendar.list_free_slots(start, start + timedelta(hours=1))
    assert isinstance(result, Ok)
    assert [s.end - s.start for s in result.value] == [timedelta(minutes=30)] * 2
    assert result.value[0].start.utcoffset() == madrid.utcoffset(start)


def test_ac_004_02_builds_in_memory_messaging() -> None:
    assert isinstance(default_factories().messaging.build(make_tenant()), InMemoryMessagingGateway)


def test_ac_004_03_builds_voice_adapter_by_name() -> None:
    assert isinstance(default_factories().voice.build(make_tenant()), InMemoryVoicePlatform)


def test_ac_004_04_unregistered_provider_is_a_startup_error() -> None:
    with pytest.raises(TenantConfigError) as caught:
        calendar_factory().build(make_tenant())

    assert "acme" in str(caught.value)
    assert "in_memory" in str(caught.value)


def test_ac_004_05_new_provider_is_one_registration() -> None:
    factory = calendar_factory()
    sentinel = object()
    factory.register("in_memory", lambda _config: sentinel)  # type: ignore[arg-type,return-value]

    assert factory.build(make_tenant()) is sentinel


def test_ac_004_06_duplicate_registration_is_rejected() -> None:
    factory = default_factories().calendar

    with pytest.raises(ValueError):
        factory.register("in_memory", lambda _config: None)  # type: ignore[arg-type,return-value]


def test_ac_004_07_every_schema_provider_is_registered_by_default() -> None:
    factories = default_factories()

    assert all(factories.calendar.is_registered(n) for n in CALENDAR_PROVIDERS)
    assert all(factories.messaging.is_registered(n) for n in MESSAGING_PROVIDERS)
    assert all(factories.voice.is_registered(n) for n in VOICE_PROVIDERS)
