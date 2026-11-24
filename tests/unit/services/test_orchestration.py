"""Unit tests for call-orchestration edge cases."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.adapters.calendar.in_memory import InMemoryCalendarGateway
from app.adapters.sms.in_memory import InMemorySmsGateway
from app.domain.enums import CallOutcome
from app.domain.errors import SmsError, SmsErrorKind
from app.repositories.call_sessions import InMemoryCallSessionStore
from app.services.booking_service import BookingService
from app.services.orchestration import CallOrchestrator
from tests.support.builders import TZ, make_details

NOW = datetime(2026, 11, 24, 13, 0, tzinfo=timezone.utc)
OWNER_PHONE = "+13055550199"
CALL_ID = "call-abc-123"


def make_orchestrator(
    *, sms: InMemorySmsGateway | None = None, sessions: InMemoryCallSessionStore | None = None
) -> CallOrchestrator:
    calendar = InMemoryCalendarGateway(slot_length=timedelta(hours=1), timezone=TZ)
    return CallOrchestrator(
        booking=BookingService(calendar, horizon=timedelta(hours=2)),
        sms=sms or InMemorySmsGateway(),
        sessions=sessions or InMemoryCallSessionStore(),
        owner_phone=OWNER_PHONE,
        clock=lambda: NOW,
    )


def test_ordinary_call_is_not_flagged_emergency() -> None:
    outcome = make_orchestrator().run(CALL_ID, make_details())

    assert outcome.is_emergency is False
    assert outcome.safety_instruction is None


def test_outcome_is_saved_for_the_end_of_call_join() -> None:
    sessions = InMemoryCallSessionStore()

    outcome = make_orchestrator(sessions=sessions).run(CALL_ID, make_details())

    assert sessions.get(CALL_ID) == outcome


def test_owner_is_notified_on_the_owner_phone_with_the_summary() -> None:
    sms = InMemorySmsGateway()
    details = make_details(name="Dana Ruiz")

    make_orchestrator(sms=sms).run(CALL_ID, details)

    recipient, body = sms.messages[0]
    assert recipient == OWNER_PHONE
    assert "Dana Ruiz" in body


def test_sms_failure_does_not_break_the_call_flow() -> None:
    sms = InMemorySmsGateway(
        failure=SmsError(kind=SmsErrorKind.DELIVERY_FAILED, detail="carrier rejected")
    )

    outcome = make_orchestrator(sms=sms).run(CALL_ID, make_details())

    assert outcome.status is CallOutcome.BOOKED
    assert outcome.notification_error is not None


def test_emergency_flag_does_not_change_the_booking_decision() -> None:
    outcome = make_orchestrator().run(
        CALL_ID, make_details(problem_description="the basement is flooding")
    )

    assert outcome.is_emergency is True
    assert outcome.status is CallOutcome.BOOKED
