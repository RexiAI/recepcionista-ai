"""Spec 016 Task 7: the provider cancel endpoints through the app's gateways (real sandboxes)."""

from __future__ import annotations

import os
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest

from app.adapters.calendar.calcom import CalcomCalendarGateway
from app.adapters.calendar.calendly import CalendlyCalendarGateway
from app.adapters.calendar.http_client import ResilientHttpClient
from app.adapters.calendar.staff_calendar import StaffCalendarGateway
from app.core.tenant_config import TenantConfig
from app.domain.caller import CallerDetails
from app.domain.events import Slot
from app.domain.result import Ok
from tests.e2e.harness import (
    BOOKING_DOMAIN,
    CALCOM_EVENT,
    CALENDAR_KEY,
    CALENDAR_KEY_SECONDARY,
    CALENDLY_EVENT,
    RECIPIENT,
    base_tenant,
    cancel_quietly,
)
from tests.e2e.providers import CalcomApi, CalendlyApi
from tests.e2e.support import require_env
from tests.support.builders import make_details

pytestmark = pytest.mark.e2e


def tenant(provider: str, key_env: str, event: str) -> TenantConfig:
    data = base_tenant(
        "e2ecancel",
        calendar={
            "provider": provider,
            "api_key_env": key_env,
            "booking_email_domain": BOOKING_DOMAIN,
        },
        staff=[{"name": "Ana", "provider_id": "ana", "event_type_id": event}],
    )
    return TenantConfig.model_validate(data)


def first_slot(gateway: StaffCalendarGateway) -> Slot:
    now = datetime.now(tz=UTC)
    result = gateway.list_free_slots(now + timedelta(hours=1), now + timedelta(days=6), "ana")
    assert isinstance(result, Ok) and result.value, "the sandbox has no free slot"
    return result.value[0]


def attendee(run_id: str) -> CallerDetails:
    return make_details(name=f"E2E {run_id}", callback_phone=os.environ[RECIPIENT])


def email() -> str:
    return f"{os.environ[RECIPIENT].removeprefix('+')}@{BOOKING_DOMAIN}"


@pytest.fixture
def calcom() -> Iterator[tuple[CalcomCalendarGateway, CalcomApi, list[str]]]:
    env = require_env(CALENDAR_KEY, CALCOM_EVENT, RECIPIENT)
    config = tenant("calcom", CALENDAR_KEY, env[CALCOM_EVENT])
    api, booked = CalcomApi(env[CALENDAR_KEY]), list[str]()
    gateway = CalcomCalendarGateway(config, env[CALENDAR_KEY], ResilientHttpClient())
    yield gateway, api, booked
    for uid in booked:
        cancel_quietly(api.cancel, uid)


@pytest.fixture
def calendly() -> Iterator[tuple[CalendlyCalendarGateway, CalendlyApi, list[str]]]:
    env = require_env(CALENDAR_KEY_SECONDARY, CALENDLY_EVENT, RECIPIENT)
    config = tenant("calendly", CALENDAR_KEY_SECONDARY, env[CALENDLY_EVENT])
    api, booked = CalendlyApi(env[CALENDAR_KEY_SECONDARY]), list[str]()
    gateway = CalendlyCalendarGateway(config, env[CALENDAR_KEY_SECONDARY], ResilientHttpClient())
    yield gateway, api, booked
    for uri in booked:
        cancel_quietly(api.cancel_invitee, uri)


def test_s016_calcom_cancel_booking(
    calcom: tuple[CalcomCalendarGateway, CalcomApi, list[str]], run_id: str
) -> None:
    gateway, api, booked = calcom
    booked_result = gateway.book(first_slot(gateway), attendee(run_id))
    assert isinstance(booked_result, Ok)
    booked.append(booked_result.value)

    actual = gateway.cancel(booked_result.value)

    assert actual == Ok(None)
    assert api.booking(booked_result.value)["status"] == "cancelled"


def test_s016_calendly_cancel_booking(
    calendly: tuple[CalendlyCalendarGateway, CalendlyApi, list[str]], run_id: str
) -> None:
    gateway, api, booked = calendly
    booked_result = gateway.book(first_slot(gateway), attendee(run_id))
    assert isinstance(booked_result, Ok)
    booked.append(booked_result.value)

    actual = gateway.cancel(booked_result.value)

    assert actual == Ok(None)
    assert api.events_for(email()) == []
