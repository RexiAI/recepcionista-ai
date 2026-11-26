"""Spec 006 services report how the flow stands, so spec 007 can move conversation state."""

from __future__ import annotations

from app.domain.errors import CalendarError, CalendarErrorKind
from app.domain.whatsapp import FlowOutcome
from app.services.slot_offer import SlotOfferService
from app.services.whatsapp_booking import BookingConfirmationService
from tests.support.whatsapp import CALLER, WaRig, slot, taken


def offers(wa: WaRig) -> SlotOfferService:
    return SlotOfferService(wa.store, wa.clock)


def booking(wa: WaRig) -> BookingConfirmationService:
    return BookingConfirmationService(wa.store, wa.clock)


def token_for(wa: WaRig) -> str:
    wa.calendar.slots = [slot(2, 10)]
    offers(wa).offer(wa.tenant, CALLER)
    return wa.messaging.messages[-1].rows[0].id.removeprefix("slot:")


def test_offer_with_slots_is_in_progress(wa: WaRig) -> None:
    wa.calendar.slots = [slot(2, 10)]

    assert offers(wa).offer(wa.tenant, CALLER) is FlowOutcome.IN_PROGRESS


def test_offer_without_slots_is_no_slots(wa: WaRig) -> None:
    assert offers(wa).offer(wa.tenant, CALLER) is FlowOutcome.NO_SLOTS


def test_offer_with_calendar_error_is_failed(wa: WaRig) -> None:
    wa.calendar.list_error = CalendarError(CalendarErrorKind.UNAVAILABLE, "x")

    assert offers(wa).offer(wa.tenant, CALLER) is FlowOutcome.FAILED


def test_select_is_in_progress_and_unknown_token_reoffers(wa: WaRig) -> None:
    token = token_for(wa)

    assert booking(wa).select(wa.tenant, CALLER, f"slot:{token}") is FlowOutcome.IN_PROGRESS
    assert booking(wa).select(wa.tenant, CALLER, "slot:nope") is FlowOutcome.IN_PROGRESS


def test_confirm_books_once(wa: WaRig) -> None:
    token = token_for(wa)

    assert booking(wa).confirm(wa.tenant, CALLER, token, "M") is FlowOutcome.BOOKED
    assert booking(wa).confirm(wa.tenant, CALLER, token, "M") is FlowOutcome.IN_PROGRESS


def test_confirm_slot_taken_reoffers_and_other_error_fails(wa: WaRig) -> None:
    token = token_for(wa)
    wa.calendar.book_error = taken()
    assert booking(wa).confirm(wa.tenant, CALLER, token, "M") is FlowOutcome.IN_PROGRESS

    wa.calendar.book_error = CalendarError(CalendarErrorKind.UNAVAILABLE, "x")
    assert booking(wa).confirm(wa.tenant, CALLER, token, "M") is FlowOutcome.FAILED


def test_decline_is_declined(wa: WaRig) -> None:
    token = token_for(wa)

    assert booking(wa).decline(wa.tenant, CALLER, token) is FlowOutcome.DECLINED
