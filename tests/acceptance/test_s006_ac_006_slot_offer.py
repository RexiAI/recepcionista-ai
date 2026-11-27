"""Acceptance tests for spec 006 AC-006-01 .. AC-006-05 — slot offer."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.tenant_config import TenantConfig
from app.domain.errors import CalendarError, CalendarErrorKind
from app.services.slot_offer import SlotOfferService
from tests.support.whatsapp import CALLER, WaRig, slot, wa_data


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
    assert [r.title for r in sent.rows] == [
        "Luis 09:00 02/12/2026",
        "Ana 10:00 02/12/2026",
        "Luis 09:00 03/12/2026",
    ]
    assert [r.description for r in sent.rows] == ["Luis", "Ana", "Luis"]
    assert len({r.id for r in sent.rows}) == 3


def test_ac_006_02_capped_at_ten_rows(wa: WaRig) -> None:
    # Rewritten for spec 005 (AC-007-02): the schema now bounds max_options to 1..10.
    slots = {
        "max_options": 15,
        "slot_length_minutes": 60,
        "booking_horizon_days": 7,
        "display_format": "preset:es",
    }

    with pytest.raises(ValidationError) as raised:
        TenantConfig.model_validate(wa_data(slots=slots))

    assert ("slots", "max_options") in [e["loc"] for e in raised.value.errors()]


def test_ac_006_03_fewer_slots_than_max(wa: WaRig) -> None:
    wa.retenant(
        slots={
            "max_options": 5,
            "slot_length_minutes": 60,
            "booking_horizon_days": 7,
            "display_format": "preset:es",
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
