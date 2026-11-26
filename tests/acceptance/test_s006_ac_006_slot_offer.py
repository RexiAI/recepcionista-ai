"""Acceptance tests for spec 006 AC-006-01 .. AC-006-05 — slot offer."""

from __future__ import annotations

from app.domain.errors import CalendarError, CalendarErrorKind
from app.services.slot_offer import SlotOfferService
from tests.support.whatsapp import CALLER, WaRig, slot


def offer(wa: WaRig) -> None:
    SlotOfferService(wa.store, wa.clock).offer(wa.tenant, CALLER)


def test_ac_006_01_list_of_earliest_slots(wa: WaRig) -> None:
    wa.calendar.slots = [
        slot(4, 9, "luis"),
        slot(2, 10, "ana"),
        slot(3, 9, "luis"),
        slot(2, 9, "luis"),
        slot(9, 9, "ana"),
    ]

    offer(wa)

    (sent,) = wa.messaging.messages
    assert sent.kind == "list"
    assert [r.title for r in sent.rows] == ["02/12 09:00", "02/12 10:00", "03/12 09:00"]
    assert [r.description for r in sent.rows] == ["Luis", "Ana", "Luis"]
    assert len({r.id for r in sent.rows}) == 3


def test_ac_006_02_capped_at_ten_rows(wa: WaRig) -> None:
    wa.retenant(
        slots={
            "max_options": 15,
            "slot_length_minutes": 60,
            "booking_horizon_days": 7,
            "display_format": "%d/%m %H:%M",
        }
    )
    wa.calendar.slots = [slot(2 + h // 8, 8 + h % 8) for h in range(20)]

    offer(wa)

    assert len(wa.messaging.messages[0].rows) == 10


def test_ac_006_03_fewer_slots_than_max(wa: WaRig) -> None:
    wa.retenant(
        slots={
            "max_options": 5,
            "slot_length_minutes": 60,
            "booking_horizon_days": 7,
            "display_format": "%d/%m %H:%M",
        }
    )
    wa.calendar.slots = [slot(2, 9), slot(2, 10)]

    offer(wa)

    assert len(wa.messaging.messages[0].rows) == 2


def test_ac_006_04_no_slots(wa: WaRig) -> None:
    offer(wa)

    (sent,) = wa.messaging.messages
    assert sent.kind == "text"
    assert sent.body == "Lo sentimos, no hay citas disponibles ahora mismo."


def test_ac_006_05_calendar_error(wa: WaRig) -> None:
    wa.calendar.list_error = CalendarError(CalendarErrorKind.UNAVAILABLE, "upstream-xyz")

    offer(wa)

    (sent,) = wa.messaging.messages
    assert sent.kind == "text"
    assert "upstream-xyz" not in sent.body
