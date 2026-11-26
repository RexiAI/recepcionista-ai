"""Acceptance tests for spec 006 AC-008-01 .. AC-008-04 — customer message language."""

from __future__ import annotations

from app.domain.whatsapp import FollowUpReason
from app.services.followup import MissedCallFollowUpService
from app.services.slot_offer import SlotOfferService
from app.services.whatsapp_booking import BookingConfirmationService
from tests.support.whatsapp import CALLER, WaRig, slot


def run_flow(wa: WaRig) -> None:
    wa.calendar.slots = [slot(2, 10)]
    MissedCallFollowUpService(wa.store, wa.clock).handle(
        wa.tenant, "CA1", CALLER, FollowUpReason.MISSED_CALL
    )
    SlotOfferService(wa.store, wa.clock).offer(wa.tenant, CALLER)
    row = wa.messaging.messages[-1].rows[0]
    BookingConfirmationService(wa.store, wa.clock).select(wa.tenant, CALLER, row.id)


def test_ac_008_01_spanish_locale(wa: WaRig) -> None:
    wa.retenant(locale="es-MX")
    run_flow(wa)

    template, offer, confirm = wa.messaging.messages
    assert template.buttons[0].title == "Ver citas"
    assert offer.kind == "list"
    assert [b.title for b in confirm.buttons] == ["Sí", "No"]
    assert confirm.body.endswith("¿Contamos contigo?")


def test_ac_008_02_english_locale(wa: WaRig) -> None:
    wa.retenant(locale="en-US")
    run_flow(wa)

    template, _, confirm = wa.messaging.messages
    assert template.buttons[0].title == "See slots"
    assert [b.title for b in confirm.buttons] == ["Yes", "No"]
    assert confirm.body.endswith("Can we count on you?")


def test_ac_008_03_other_locale_falls_back_to_english(wa: WaRig) -> None:
    wa.retenant(locale="pt-BR")
    run_flow(wa)

    assert wa.messaging.messages[-1].body.endswith("Can we count on you?")


def test_ac_008_04_apologies_localized(wa: WaRig) -> None:
    wa.retenant(locale="en-GB")

    SlotOfferService(wa.store, wa.clock).offer(wa.tenant, CALLER)

    sent = wa.messaging.messages[-1]
    assert sent.kind == "text"
    assert sent.body == "Sorry, there are no available slots right now."
