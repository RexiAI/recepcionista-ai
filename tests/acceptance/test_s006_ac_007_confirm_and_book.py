"""Acceptance tests for spec 006 AC-007-01 .. AC-007-10 — confirmation and booking."""

from __future__ import annotations

from typing import Any

from app.domain.errors import CalendarError, CalendarErrorKind
from app.services.slot_offer import SlotOfferService
from app.services.whatsapp_booking import BookingConfirmationService
from tests.support.whatsapp import CALLER, OWNER, WaRig, slot, taken


def offered_token(wa: WaRig, staff: str = "ana") -> str:
    wa.calendar.slots = [slot(2, 10, staff)]
    SlotOfferService(wa.store, wa.clock).offer(wa.tenant, CALLER)
    return wa.messaging.messages[-1].rows[0].id.removeprefix("slot:")


def booking(wa: WaRig) -> BookingConfirmationService:
    return BookingConfirmationService(wa.store, wa.clock)


def select(wa: WaRig, **overrides: Any) -> str:
    token = offered_token(wa, **overrides)
    booking(wa).select(wa.tenant, CALLER, f"slot:{token}")
    return token


def test_ac_007_01_confirmation_prompt(wa: WaRig) -> None:
    select(wa)

    sent = wa.messaging.messages[-1]
    assert sent.kind == "buttons"
    assert [b.title for b in sent.buttons] == ["Sí", "No"]
    for part in ("Ana 10:00 02/12/2026", "Peluquería Sol", "Ana", "¿Contamos contigo?"):
        assert part in sent.body
    assert "EUR" not in sent.body and "Precio" not in sent.body


def test_ac_007_02_yes_books(wa: WaRig) -> None:
    token = select(wa)

    booking(wa).confirm(wa.tenant, CALLER, token, "María")

    ((booked_slot, details),) = wa.calendar.booked
    assert booked_slot.staff_id == "ana" and booked_slot.start == slot(2, 10).start
    assert details.name == "María" and details.callback_phone == CALLER
    assert wa.messaging.messages[-1].kind == "text"
    assert len(wa.sms.messages) == 1 and wa.sms.messages[0][0] == OWNER


def test_ac_007_03_no_profile_name_uses_phone(wa: WaRig) -> None:
    token = select(wa)

    booking(wa).confirm(wa.tenant, CALLER, token, None)

    assert wa.calendar.booked[0][1].name == CALLER


def test_ac_007_04_yes_twice_books_once(wa: WaRig) -> None:
    token = select(wa)

    booking(wa).confirm(wa.tenant, CALLER, token, "María")
    booking(wa).confirm(wa.tenant, CALLER, token, "María")

    assert len(wa.calendar.booked) == 1
    assert len(wa.sms.messages) == 1


def test_ac_007_05_slot_taken_meanwhile(wa: WaRig) -> None:
    token = select(wa)
    wa.calendar.book_error = taken()

    booking(wa).confirm(wa.tenant, CALLER, token, "María")

    apology, fresh = wa.messaging.messages[-2:]
    assert apology.kind == "text" and fresh.kind == "list"
    assert wa.sms.messages == []


def test_ac_007_06_other_calendar_error(wa: WaRig) -> None:
    token = select(wa)
    wa.calendar.book_error = CalendarError(CalendarErrorKind.UNAVAILABLE, "upstream-xyz")

    booking(wa).confirm(wa.tenant, CALLER, token, "María")

    sent = wa.messaging.messages[-1]
    assert sent.kind == "text" and "upstream-xyz" not in sent.body
    assert wa.sms.messages == []


def test_ac_007_07_no_reoffers(wa: WaRig) -> None:
    token = select(wa)

    booking(wa).decline(wa.tenant, CALLER, token)

    assert wa.calendar.booked == []
    assert wa.messaging.messages[-1].kind == "list"


def test_ac_007_08_unknown_token(wa: WaRig) -> None:
    wa.calendar.slots = [slot(2, 10)]

    booking(wa).confirm(wa.tenant, CALLER, "nope", "María")

    assert wa.calendar.booked == []
    assert wa.messaging.messages[-1].kind == "list"


def test_ac_007_09_address_and_price_shown(wa: WaRig) -> None:
    wa.retenant(
        business={"address": "Calle Mayor 1", "currency": "EUR"},
        staff=[{"name": "Ana", "provider_id": "ana", "price_minor_units": 2550}],
    )

    select(wa)

    body = wa.messaging.messages[-1].body
    assert "Calle Mayor 1" in body and "25.50 EUR" in body
    assert "Peluquería Sol" not in body


def test_ac_007_10_zero_decimal_currency(wa: WaRig) -> None:
    wa.retenant(
        business={"currency": "JPY"},
        staff=[{"name": "Ana", "provider_id": "ana", "price_minor_units": 3000}],
    )

    select(wa)

    assert "3000 JPY" in wa.messaging.messages[-1].body
