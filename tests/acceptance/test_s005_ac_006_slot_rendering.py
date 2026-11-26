"""Spec 005 AC-006 — spec 006/007 slot rendering goes through format_slot."""

from __future__ import annotations

from typing import Any

from app.services.slot_offer import SlotOfferService
from app.services.whatsapp_booking import BookingConfirmationService
from tests.support.whatsapp import CALLER, WaRig, slot


def slots(display_format: str) -> dict[str, Any]:
    return {
        "max_options": 3,
        "slot_length_minutes": 60,
        "booking_horizon_days": 7,
        "display_format": display_format,
    }


def offer(wa: WaRig) -> None:
    SlotOfferService(wa.store, wa.clock).offer(wa.tenant, CALLER)


def test_s005_ac_006_01_row_titles_use_format_slot(wa: WaRig) -> None:
    wa.retenant(slots=slots("preset:es"))
    wa.calendar.slots = [slot(2, 9, "luis")]

    offer(wa)

    (row,) = wa.messaging.messages[0].rows
    assert row.title == "Luis 09:00 02/12/2026" and row.description == "Luis"


def test_s005_ac_006_02_custom_template_used_in_rows(wa: WaRig) -> None:
    wa.retenant(slots=slots("{weekday} {time} {staff}"))
    wa.calendar.slots = [slot(2, 10, "ana")]

    offer(wa)

    assert wa.messaging.messages[0].rows[0].title == "miércoles 10:00 Ana"


def test_s005_ac_006_03_booking_confirmation_uses_format_slot(wa: WaRig) -> None:
    wa.retenant(slots=slots("preset:us"), locale="en-US")
    wa.calendar.slots = [slot(2, 10, "ana")]
    offer(wa)
    chosen = wa.messaging.messages[-1].rows[0].id

    BookingConfirmationService(wa.store, wa.clock).select(wa.tenant, CALLER, chosen)

    assert "Ana 10:00 AM 12/02/2026" in wa.messaging.messages[-1].body


def test_s005_ac_006_04_hidden_staff_not_offered(wa: WaRig) -> None:
    staff = [
        {"name": "Luis", "provider_id": "luis"},
        {"name": "Ana", "provider_id": "ana", "visible": False},
    ]
    wa.retenant(staff=staff)
    wa.calendar.slots = [slot(2, 9, "luis"), slot(2, 10, "ana")]

    offer(wa)

    assert [r.description for r in wa.messaging.messages[0].rows] == ["Luis"]
