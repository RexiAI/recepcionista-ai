"""Unit tests for spec 014 booking-link paths the acceptance scenarios do not reach."""

from __future__ import annotations

import pytest

from app.domain.message_catalog import ENGLISH, SPANISH, Messages
from app.domain.messaging import MessagingError, MessagingErrorCode
from app.domain.ports import MessagingResult
from app.domain.result import Err
from app.domain.whatsapp import FlowOutcome, FollowUpOutcome, FollowUpReason
from app.services.followup import MissedCallFollowUpService
from app.services.slot_offer import SlotOfferService
from app.services.whatsapp_booking import BookingConfirmationService
from tests.support.whatsapp import CALLER, WaRig, slot

BOOKING_URL = "https://example.com/book/acme"
MISSED = FollowUpReason.MISSED_CALL


class FailingMessaging:
    """A gateway whose every send fails upstream."""

    def send_text(self, *args: object, **kwargs: object) -> MessagingResult:
        return Err(MessagingError(MessagingErrorCode.UPSTREAM_UNAVAILABLE))

    def send_template(self, *args: object, **kwargs: object) -> MessagingResult:
        return Err(MessagingError(MessagingErrorCode.UPSTREAM_UNAVAILABLE))


def offers(wa: WaRig) -> SlotOfferService:
    return SlotOfferService(wa.store, wa.clock)


def booking(wa: WaRig) -> BookingConfirmationService:
    return BookingConfirmationService(wa.store, wa.clock)


def followup(wa: WaRig) -> MissedCallFollowUpService:
    return MissedCallFollowUpService(wa.store, wa.clock)


VENDORS = ("booksy", "calendly", "calcom", "cal.com")


@pytest.mark.parametrize("catalogue", [SPANISH, ENGLISH])
def test_booking_link_message_has_one_placeholder_and_no_vendor(catalogue: Messages) -> None:
    text = catalogue.booking_link

    assert text.count("{booking_url}") == 1
    assert (text.count("{"), text.count("}")) == (1, 1)
    assert [vendor for vendor in VENDORS if vendor in text] == []


def test_failed_link_send_still_ends_the_flow(wa: WaRig) -> None:
    wa.retenant(booking_url=BOOKING_URL)
    wa.with_messaging(FailingMessaging())

    outcome = offers(wa).offer(wa.tenant, CALLER)

    assert outcome is FlowOutcome.NO_SLOTS


def test_decline_sends_the_link_instead_of_slots(wa: WaRig) -> None:
    wa.retenant(booking_url=BOOKING_URL)
    wa.calendar.slots = [slot(2, 10)]

    outcome = booking(wa).decline(wa.tenant, CALLER, "tok")

    (sent,) = wa.messaging.messages
    assert sent.kind == "text" and BOOKING_URL in sent.body
    assert wa.calendar.listed == []
    assert outcome is FlowOutcome.DECLINED


def test_unknown_slot_token_sends_the_link_and_never_books(wa: WaRig) -> None:
    wa.retenant(booking_url=BOOKING_URL)

    selected = booking(wa).select(wa.tenant, CALLER, "slot:nope")
    confirmed = booking(wa).confirm(wa.tenant, CALLER, "nope", "M")

    assert (selected, confirmed) == (FlowOutcome.NO_SLOTS, FlowOutcome.NO_SLOTS)
    assert [message.kind for message in wa.messaging.messages] == ["text", "text"]
    assert all(BOOKING_URL in message.body for message in wa.messaging.messages)
    assert wa.calendar.booked == []


def test_followup_without_booking_url_keeps_the_see_slots_button(wa: WaRig) -> None:
    followup(wa).handle(wa.tenant, "CA1", CALLER, MISSED)

    (sent,) = wa.messaging.messages
    assert dict(sent.params) == {"business": "Peluquería Sol"}
    assert [button.id for button in sent.buttons] == ["see_slots"]


def test_failed_link_template_is_recorded_but_not_counted(wa: WaRig) -> None:
    wa.retenant(booking_url=BOOKING_URL)
    wa.with_messaging(FailingMessaging())

    outcome = followup(wa).handle(wa.tenant, "CA1", CALLER, MISSED)

    assert outcome is FollowUpOutcome.SEND_FAILED
    assert wa.store.count_sent("t1", "2026-11") == 0
    assert wa.store.followup_seen("t1", "CA1") is True


def test_link_followup_without_a_configured_template_fails_closed(wa: WaRig) -> None:
    wa.retenant(
        booking_url=BOOKING_URL,
        whatsapp={"provider": "in_memory", "phone_number_id": "111", "templates": {}},
    )

    outcome = followup(wa).handle(wa.tenant, "CA1", CALLER, MISSED)

    assert outcome is FollowUpOutcome.SEND_FAILED
    assert wa.messaging.messages == []


def test_link_followup_stays_idempotent_per_call(wa: WaRig) -> None:
    wa.retenant(booking_url=BOOKING_URL)
    service = followup(wa)

    first = service.handle(wa.tenant, "CA1", CALLER, MISSED)
    second = service.handle(wa.tenant, "CA1", CALLER, MISSED)

    assert (first, second) == (FollowUpOutcome.SENT, FollowUpOutcome.DUPLICATE)
    assert len(wa.messaging.messages) == 1
