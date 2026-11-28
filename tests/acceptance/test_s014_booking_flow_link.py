"""Acceptance tests for spec 014 AC-014-13 .. AC-014-15 — the booking flow replies with the link."""

from __future__ import annotations

from sqlmodel import select

from app.domain.conversation import (
    MENU_CITA,
    MENU_OTRO,
    MENU_RESERVA,
    Conversation,
    ConversationState,
)
from app.domain.whatsapp import SEE_SLOTS_ID, InboundMessage
from app.models.whatsapp import SlotTokenRow
from app.services.whatsapp_conversation import InboundConversationService
from app.services.whatsapp_inbound import InboundReplyRouter
from tests.support.whatsapp import CALLER, WaRig, slot

BOOKING_URL = "https://example.com/book/acme"
TENANT_ID = "t1"


def booking_tenant(wa: WaRig) -> None:
    wa.retenant(booking_url=BOOKING_URL)


def conversation(wa: WaRig) -> InboundConversationService:
    router = InboundReplyRouter(wa.store, wa.clock)
    return InboundConversationService(wa.store, wa.conversations, wa.clock, router)


def awaiting_choice(wa: WaRig) -> None:
    state = ConversationState.AWAITING_CHOICE
    wa.conversations.save(Conversation(TENANT_ID, CALLER, state, None, wa.now))


def stored_tokens(wa: WaRig) -> int:
    statement = select(SlotTokenRow).where(SlotTokenRow.tenant_id == TENANT_ID)
    return len(wa.session.exec(statement).all())


def test_ac_014_13_the_idle_menu_is_unchanged(wa: WaRig) -> None:
    booking_tenant(wa)

    conversation(wa).handle(wa.tenant, InboundMessage("w1", CALLER, "hola"))

    (sent,) = wa.messaging.messages
    assert sent.kind == "buttons"
    assert [b.title for b in sent.buttons] == ["Cita", "Reserva", "Otro"]
    assert [b.id for b in sent.buttons] == [MENU_CITA, MENU_RESERVA, MENU_OTRO]
    assert all(BOOKING_URL not in message.body for message in wa.messaging.messages)


def test_ac_014_14_cita_replies_with_the_link_and_does_not_offer_slots(wa: WaRig) -> None:
    booking_tenant(wa)
    wa.calendar.slots = [slot(2, 10)]
    awaiting_choice(wa)

    conversation(wa).handle(wa.tenant, InboundMessage("w2", CALLER, "btn", MENU_CITA))

    (sent,) = wa.messaging.messages
    assert sent.kind == "text" and sent.to == CALLER
    assert BOOKING_URL in sent.body
    assert wa.calendar.listed == []
    assert wa.calendar.booked == []
    assert stored_tokens(wa) == 0
    assert wa.conversations.get(TENANT_ID, CALLER).state is ConversationState.IDLE


def test_ac_014_15_a_ver_citas_reply_also_gets_the_link(wa: WaRig) -> None:
    booking_tenant(wa)
    wa.calendar.slots = [slot(2, 10)]

    conversation(wa).handle(wa.tenant, InboundMessage("w3", CALLER, "x", SEE_SLOTS_ID))

    (sent,) = wa.messaging.messages
    assert sent.kind == "text" and BOOKING_URL in sent.body
    assert wa.calendar.listed == []
    assert wa.calendar.booked == []
    assert stored_tokens(wa) == 0
    assert wa.sms.messages == []
