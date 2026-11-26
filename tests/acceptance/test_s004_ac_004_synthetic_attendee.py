"""Acceptance tests for spec 004 AC-004-01 .. AC-004-02 — synthetic attendee identity."""

from __future__ import annotations

from app.adapters.calendar.attendee import Attendee, build_attendee
from app.domain.errors import CalendarErrorKind
from app.domain.result import Err, Ok
from tests.support.builders import make_details


def test_ac_004_01_email_derived_from_phone() -> None:
    details = make_details(name="Marta", callback_phone="+34600111222")

    actual = build_attendee(details, "book.example.com")

    assert isinstance(actual, Ok)
    attendee: Attendee = actual.value
    assert attendee.email == "34600111222@book.example.com"
    assert attendee.name == "Marta"
    assert "+34600111222" in attendee.notes


def test_ac_004_02_non_e164_phone_rejected() -> None:
    actual = build_attendee(make_details(callback_phone="600111222"), "book.example.com")

    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.INVALID_ATTENDEE
