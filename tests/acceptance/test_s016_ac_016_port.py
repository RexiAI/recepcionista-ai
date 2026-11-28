"""Acceptance tests for spec 016 AC-016-01 .. AC-016-03 — the calendar cancel port."""

from __future__ import annotations

import inspect

import pytest

from app.adapters.calendar.calcom import CalcomCalendarGateway
from app.core.tenant_config import TenantConfig
from app.core.tenant_factories import default_factories
from app.domain.errors import CalendarErrorKind
from app.domain.result import Err
from tests.support.builders import make_tenant
from tests.support.calendar_stubs import API_KEY, Recorder, json_reply, make_http, provider_tenant

ENV = "CALENDAR_API_KEY_ACME"


def provider_configs() -> list[tuple[str, TenantConfig]]:
    return [
        ("in_memory", make_tenant()),
        ("calcom", provider_tenant("calcom")),
        ("calendly", provider_tenant("calendly")),
    ]


def test_s016_ac_016_01_every_registered_provider_can_cancel(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(ENV, "k")
    factories = default_factories()

    built = {name: factories.calendar.build(config) for name, config in provider_configs()}

    assert {name: factories.calendar.is_registered(name) for name in built} == {
        "in_memory": True,
        "calcom": True,
        "calendly": True,
    }
    for gateway in built.values():
        assert callable(gateway.cancel)
        assert list(inspect.signature(gateway.cancel).parameters) == ["booking_ref"]
    actual = built["in_memory"].cancel("gcal-event-9")
    assert isinstance(actual, Err)


def test_s016_ac_016_02_blank_reference_is_rejected_before_any_provider_call() -> None:
    recorder = Recorder(json_reply(200, {}))
    gateway = CalcomCalendarGateway(provider_tenant("calcom"), API_KEY, make_http(recorder))

    actual = gateway.cancel("   ")

    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.UNKNOWN_BOOKING
    assert recorder.requests == []


def test_s016_ac_016_03_cancel_error_kinds_have_stable_codes() -> None:
    assert CalendarErrorKind.CANCEL_FAILED.value == "CANCEL_FAILED"
    assert CalendarErrorKind.UNKNOWN_BOOKING.value == "UNKNOWN_BOOKING"
