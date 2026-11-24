"""Unit tests for the in-memory SMS gateway boundaries."""

from __future__ import annotations

import pytest

from app.adapters.sms.in_memory import InMemorySmsGateway
from app.domain.errors import SmsError, SmsErrorKind
from app.domain.result import Err, Ok


@pytest.mark.parametrize("recipient", ["", "   ", "3055550100"])
def test_unusable_recipient_is_a_typed_error(recipient: str) -> None:
    sms = InMemorySmsGateway()

    result = sms.send(recipient, "hello")

    assert isinstance(result, Err)
    assert result.error.kind is SmsErrorKind.INVALID_RECIPIENT
    assert sms.messages == []


def test_messages_are_recorded_in_order() -> None:
    sms = InMemorySmsGateway()

    sms.send("+13055550100", "first")
    sms.send("+13055550100", "second")

    assert [body for _, body in sms.messages] == ["first", "second"]


def test_configured_failure_wins_over_delivery() -> None:
    failure = SmsError(kind=SmsErrorKind.DELIVERY_FAILED, detail="provider down")
    sms = InMemorySmsGateway(failure=failure)

    first = sms.send("+13055550100", "hello")
    second = sms.send("+13055550100", "again")

    assert isinstance(first, Err)
    assert first.error == failure
    assert isinstance(second, Err)
    assert sms.messages == []


def test_success_result_carries_no_value() -> None:
    result = InMemorySmsGateway().send("+13055550100", "hello")

    assert isinstance(result, Ok)
    assert result.value is None
