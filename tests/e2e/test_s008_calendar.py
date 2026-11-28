"""Spec 008 Task 3: Cal.com and Calendly sandboxes through the app's gateways."""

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
from app.domain.errors import CalendarErrorKind
from app.domain.events import Slot
from app.domain.result import Err, Ok
from tests.e2e.harness import (
    BOOKING_DOMAIN,
    CALCOM_EVENT,
    CALENDAR_KEY,
    CALENDAR_KEY_SECONDARY,
    CALENDLY_EVENT,
    PROVIDER_ACCESS,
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
        "e2ecal",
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
def calcom(calcom_access: int) -> Iterator[tuple[CalcomCalendarGateway, CalcomApi, list[str]]]:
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


def last_access_line() -> str:
    return PROVIDER_ACCESS.read_text(encoding="utf-8").splitlines()[-1]


def test_s008_ac_008_10_denied_plan_skips_and_records(calcom_access: int) -> None:
    """A denied plan never reaches this body: the probe skips and records ``denied HTTP <code>``."""
    assert "denied" not in last_access_line()


def test_s008_ac_008_11_allowed_plan_records_access(calcom_access: int) -> None:
    assert last_access_line().endswith("calcom-api-access allowed")


def test_s008_ac_008_12_calcom_booking_created_and_cancelled(
    calcom: tuple[CalcomCalendarGateway, CalcomApi, list[str]], run_id: str
) -> None:
    gateway, api, booked = calcom
    slot = first_slot(gateway)
    result = gateway.book(slot, attendee(run_id))
    assert isinstance(result, Ok)
    booked.append(result.value)
    stored = api.booking(result.value)
    assert datetime.fromisoformat(stored["start"].replace("Z", "+00:00")) == slot.start
    assert email() in {a["email"] for a in stored["attendees"]}
    api.cancel(result.value)
    assert api.booking(result.value)["status"] == "cancelled"


def test_s008_ac_008_13_calendly_booking_created_and_cancelled(
    calendly: tuple[CalendlyCalendarGateway, CalendlyApi, list[str]], run_id: str
) -> None:
    gateway, api, booked = calendly
    result = gateway.book(first_slot(gateway), attendee(run_id))
    assert isinstance(result, Ok)
    booked.append(result.value)
    invitee = api.invitee(result.value)
    assert invitee["email"] == email()
    assert not invitee.get("text_reminder_number")
    assert os.environ[RECIPIENT] not in str(invitee)
    api.cancel_invitee(result.value)
    assert api.events_for(email()) == []


def test_s008_ac_008_14_slot_taken_is_a_result(
    calcom: tuple[CalcomCalendarGateway, CalcomApi, list[str]], run_id: str
) -> None:
    gateway, _, booked = calcom
    slot = first_slot(gateway)
    first = gateway.book(slot, attendee(run_id))
    assert isinstance(first, Ok)
    booked.append(first.value)
    second = gateway.book(slot, attendee(run_id))
    assert isinstance(second, Err) and second.error.kind is CalendarErrorKind.SLOT_TAKEN
