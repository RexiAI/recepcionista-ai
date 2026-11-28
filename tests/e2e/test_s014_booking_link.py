"""Spec 014: a booking-link tenant replies with its own URL over the real Meta sandbox.

AC-014-14 in the real-provider lane (spec 008 harness): the inbound ``Cita`` text and its
menu button arrive through the signed Meta webhook, the outbound text is the response the
Meta Cloud API actually accepted, and a recording calendar proves the provider was never
called. The URL comes only from ``E2E_BOOKING_URL`` — this file names no booking vendor.

The missed-call follow-up is deliberately out of scope: its link-bearing template is not yet
Meta-approved (``10-tasks.md`` Task 4, open question 1), so only the inbound flow runs here.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import pytest

from app.domain.caller import CallerDetails
from app.domain.events import Slot
from app.domain.ports import (
    CalendarBookResult,
    CalendarCancelResult,
    CalendarGateway,
    CalendarSlotsResult,
)
from tests.e2e.flow import Flow, flow_app
from tests.e2e.harness import MESSAGING_TOKEN, MISSED_CALL_ENV, PHONE_NUMBER_ID, base_tenant
from tests.e2e.support import require_env

pytestmark = pytest.mark.e2e
BUTTON = "button_reply"
BOOKING_URL = "E2E_BOOKING_URL"
SPANISH_LINK_TEMPLATE = "Reserva tu cita aquí: {url}"


class RecordingCalendar:
    """Delegates to the tenant's calendar and records every call it receives."""

    def __init__(self, inner: CalendarGateway) -> None:
        self._inner = inner
        self.calls: list[str] = []

    def list_free_slots(
        self, start: datetime, end: datetime, staff_id: str | None = None
    ) -> CalendarSlotsResult:
        self.calls.append("list_free_slots")
        return self._inner.list_free_slots(start, end, staff_id)

    def book(self, slot: Slot, details: CallerDetails) -> CalendarBookResult:
        self.calls.append("book")
        return self._inner.book(slot, details)

    def cancel(self, booking_ref: str) -> CalendarCancelResult:
        self.calls.append("cancel")
        return self._inner.cancel(booking_ref)


@dataclass(frozen=True)
class Sandbox:
    flow: Flow
    calendar: RecordingCalendar
    booking_url: str


def require_booking_link_env() -> str:
    """The sandbox credentials plus ``E2E_BOOKING_URL``; skip naming each missing variable."""
    env = require_env(*MISSED_CALL_ENV, BOOKING_URL)
    url = env[BOOKING_URL]
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        pytest.fail(f"{BOOKING_URL} must be an absolute https URL")
    return url


def link_tenant(tenant_id: str, url: str) -> dict[str, Any]:
    """A booking-link tenant on the real Meta gateway and the credential-free calendar."""
    return base_tenant(
        tenant_id,
        booking_url=url,
        whatsapp={
            "provider": "meta_cloud",
            "phone_number_id": os.environ[PHONE_NUMBER_ID],
            "access_token_env": MESSAGING_TOKEN,
            "templates": {},
        },
    )


@pytest.fixture
def sandbox(tmp_path: Path, run_id: str) -> Iterator[Sandbox]:
    url = require_booking_link_env()
    data = link_tenant("e2ebooking", url)
    holder: list[RecordingCalendar] = []

    def wrap(calendar: CalendarGateway) -> CalendarGateway:
        holder.append(RecordingCalendar(calendar))
        return holder[-1]

    with flow_app(tmp_path, data, run_id, wrap_calendar=wrap) as flow:
        yield Sandbox(flow, holder[0], url)


def test_s014_ac_014_14_sandbox_cita_replies_with_the_link_and_skips_the_calendar(
    sandbox: Sandbox,
) -> None:
    # Given a booking_url tenant whose conversation is idle
    # When the customer sends "Cita" and taps the menu's Cita button, both signed as Meta does
    assert sandbox.flow.say("Cita").status_code == 200
    assert sandbox.flow.tap(BUTTON, "menu:cita").status_code == 200
    # Then the sandbox accepted exactly one text, carrying the configured URL verbatim
    texts = sandbox.flow.recorder.accepted("text")
    assert len(texts) == 1
    body = str(texts[0].payload["text"]["body"])
    assert body == SPANISH_LINK_TEMPLATE.format(url=sandbox.booking_url)
    # And no slot list was sent and the calendar provider was never called
    assert not sandbox.flow.recorder.accepted("interactive", "list")
    assert sandbox.calendar.calls == []
