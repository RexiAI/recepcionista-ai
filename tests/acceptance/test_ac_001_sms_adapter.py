"""Acceptance tests for AC-001-14, AC-001-15 — SMS adapter."""

from __future__ import annotations

from app.adapters.sms.in_memory import InMemorySmsGateway
from app.domain.errors import SmsError, SmsErrorKind
from app.domain.result import Err, Ok


def test_ac_001_14_send_delivers_the_message() -> None:
    """AC-001-14: send delivers the message."""
    sms = InMemorySmsGateway()

    result = sms.send("+13055550100", "your technician is booked")

    assert isinstance(result, Ok)
    assert sms.messages == [("+13055550100", "your technician is booked")]


def test_ac_001_15_delivery_failure_is_a_typed_error() -> None:
    """AC-001-15: delivery failure is a typed error."""
    sms = InMemorySmsGateway(
        failure=SmsError(kind=SmsErrorKind.DELIVERY_FAILED, detail="carrier rejected")
    )

    result = sms.send("+13055550100", "your technician is booked")

    assert isinstance(result, Err)
    assert result.error.kind is SmsErrorKind.DELIVERY_FAILED
    assert sms.messages == []
