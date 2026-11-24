"""Acceptance tests for AC-001-23, AC-001-24, AC-001-25 — call orchestration."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from app.adapters.calendar.in_memory import InMemoryCalendarGateway
from app.adapters.sms.in_memory import InMemorySmsGateway
from app.domain.enums import CallOutcome
from app.domain.errors import CalendarError, CalendarErrorKind
from app.repositories.call_sessions import InMemoryCallSessionStore
from app.services.booking_service import BookingService
from app.services.orchestration import CallOrchestrator
from tests.support.builders import TZ, make_details

NOW = datetime(2026, 11, 24, 13, 0, tzinfo=timezone.utc)
OWNER_PHONE = "+13055550199"
CALL_ID = "call-abc-123"


def make_orchestrator(**calendar_kwargs: Any) -> tuple[CallOrchestrator, InMemorySmsGateway]:
    calendar = InMemoryCalendarGateway(
        slot_length=timedelta(hours=1), timezone=TZ, **calendar_kwargs
    )
    sms = InMemorySmsGateway()
    orchestrator = CallOrchestrator(
        booking=BookingService(calendar, horizon=timedelta(hours=2)),
        sms=sms,
        sessions=InMemoryCallSessionStore(),
        owner_phone=OWNER_PHONE,
        clock=lambda: NOW,
    )
    return orchestrator, sms


def test_ac_001_23_happy_path_books_a_slot() -> None:
    """AC-001-23: happy path books a slot."""
    orchestrator, _ = make_orchestrator()

    outcome = orchestrator.run(
        CALL_ID, make_details(problem_description="there is an active leak under the sink")
    )

    assert outcome.status is CallOutcome.BOOKED
    assert outcome.event_id is not None
    assert outcome.is_emergency is True


def test_ac_001_24_booking_failure_still_notifies_the_owner() -> None:
    """AC-001-24: booking failure still notifies the owner."""
    orchestrator, sms = make_orchestrator(
        book_failure=CalendarError(kind=CalendarErrorKind.SLOT_TAKEN)
    )

    outcome = orchestrator.run(CALL_ID, make_details())

    assert outcome.status is CallOutcome.NOT_BOOKED
    assert "NOT BOOKED - call back" in sms.messages[0][1]


def test_ac_001_25_gas_emergency_surfaces_the_safety_instruction() -> None:
    """AC-001-25: gas emergency surfaces the safety instruction."""
    orchestrator, _ = make_orchestrator()

    outcome = orchestrator.run(
        CALL_ID, make_details(problem_description="there is a gas smell near the stove")
    )

    assert outcome.is_emergency is True
    assert outcome.safety_instruction is not None
    assert "911" in outcome.safety_instruction
