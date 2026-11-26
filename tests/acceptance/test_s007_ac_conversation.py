"""Acceptance tests for spec 007 AC-002 .. AC-006 — menu, booking reuse, handoff, resume."""

from __future__ import annotations

from datetime import timedelta

import pytest

from app.core.tenants import TenantContainer
from app.domain.conversation import (
    MENU_CITA,
    MENU_OTRO,
    MENU_RESERVA,
    Conversation,
    ConversationState,
    MessageDirection,
)
from app.domain.whatsapp import FlowOutcome, InboundEcho, InboundMessage, InboundReply
from app.services.handoff_transport import HandoffTransportService
from app.services.inbox import InboxService
from app.services.whatsapp_conversation import InboundConversationService
from tests.support.whatsapp import CALLER, OWNER, WaRig

IDLE = ConversationState.IDLE
AWAITING = ConversationState.AWAITING_CHOICE
HANDED = ConversationState.HANDED_OFF


class FakeFlow:
    """Stands in for the spec 006 entry points and records how they were called."""

    def __init__(self, outcome: FlowOutcome = FlowOutcome.IN_PROGRESS) -> None:
        self.outcome = outcome
        self.started: list[tuple[str, str]] = []
        self.dispatched: list[InboundReply] = []

    def start(self, tenant: TenantContainer, phone: str) -> FlowOutcome:
        self.started.append((tenant.config.tenant_id, phone))
        return self.outcome

    def dispatch(self, tenant: TenantContainer, reply: InboundReply) -> FlowOutcome | None:
        self.dispatched.append(reply)
        return self.outcome if reply.reply_id.startswith(("slot:", "yes:", "no:", "see_")) else None


def service(wa: WaRig, flow: FakeFlow | None = None) -> InboundConversationService:
    return InboundConversationService(wa.store, wa.conversations, wa.clock, flow or FakeFlow())


def say(wa: WaRig, text: str = "hola", wamid: str = "w1", flow: FakeFlow | None = None) -> None:
    service(wa, flow).handle(wa.tenant, InboundMessage(wamid, CALLER, text))


def press(wa: WaRig, reply_id: str, wamid: str = "w2", flow: FakeFlow | None = None) -> None:
    message = InboundMessage(wamid, CALLER, "btn", reply_id)
    service(wa, flow).handle(wa.tenant, message)


def state(wa: WaRig) -> ConversationState:
    return wa.conversations.get("t1", CALLER).state


def put(wa: WaRig, st: ConversationState, *, last: timedelta | None = None) -> None:
    at = wa.now - last if last is not None else wa.now
    handed = at if st is HANDED else None
    wa.conversations.save(Conversation("t1", CALLER, st, handed, at))


def titles(wa: WaRig) -> list[str]:
    return [b.title for b in wa.messaging.messages[-1].buttons]


# --- AC-002 ---------------------------------------------------------------------


def test_ac_002_02_owner_echo_is_not_customer_input(wa: WaRig) -> None:
    service(wa).handle(wa.tenant, InboundEcho("e1", CALLER, "hola"))

    assert wa.messaging.messages == []
    assert state(wa) is IDLE
    (logged,) = wa.conversations.messages("t1", CALLER)
    assert logged.direction is MessageDirection.OWNER_ECHO


def test_ac_002_04_duplicate_message_id_replies_once(wa: WaRig) -> None:
    say(wa, wamid="wamid.X")
    say(wa, wamid="wamid.X")

    assert len(wa.messaging.messages) == 1
    assert len(wa.conversations.messages("t1", CALLER)) == 1


# --- AC-003 ---------------------------------------------------------------------


def test_ac_003_01_text_in_idle_sends_spanish_menu(wa: WaRig) -> None:
    say(wa)

    (sent,) = wa.messaging.messages
    assert sent.kind == "buttons" and sent.to == CALLER
    assert titles(wa) == ["Cita", "Reserva", "Otro"]
    assert [b.id for b in sent.buttons] == [MENU_CITA, MENU_RESERVA, MENU_OTRO]
    assert state(wa) is AWAITING


def test_ac_003_02_menu_labels_in_english(wa: WaRig) -> None:
    wa.retenant(locale="en-GB")

    say(wa, "hi")

    assert titles(wa) == ["Appointment", "Booking", "Other"]


def test_ac_003_03_free_text_while_awaiting_resends_menu(wa: WaRig) -> None:
    put(wa, AWAITING)

    say(wa, "what are your hours?")

    assert titles(wa) == ["Cita", "Reserva", "Otro"]
    assert state(wa) is AWAITING


def test_ac_003_04_both_contact_modes_get_the_same_menu(wa: WaRig) -> None:
    say(wa)
    wa.with_config(contact_mode="ai_voice")
    wa.conversations.save(Conversation("t1", CALLER))
    say(wa, wamid="w2")

    first, second = wa.messaging.messages
    assert first == second


def test_customer_text_is_logged_for_the_inbox(wa: WaRig) -> None:
    say(wa, "hola <b>")

    (logged,) = wa.conversations.messages("t1", CALLER)
    assert (logged.direction, logged.text, logged.wamid) == (
        MessageDirection.CUSTOMER,
        "hola <b>",
        "w1",
    )


# --- AC-004 ---------------------------------------------------------------------


def test_ac_004_01_cita_starts_the_006_flow(wa: WaRig) -> None:
    flow = FakeFlow()
    put(wa, AWAITING)

    press(wa, MENU_CITA, flow=flow)

    assert flow.started == [("t1", CALLER)]
    assert wa.messaging.messages == []


def test_ac_004_02_reserva_starts_the_identical_flow(wa: WaRig) -> None:
    cita, reserva = FakeFlow(), FakeFlow()
    put(wa, AWAITING)
    press(wa, MENU_CITA, flow=cita)
    put(wa, AWAITING)
    press(wa, MENU_RESERVA, wamid="w3", flow=reserva)

    assert cita.started == reserva.started == [("t1", CALLER)]


@pytest.mark.parametrize(
    "outcome", [FlowOutcome.BOOKED, FlowOutcome.DECLINED, FlowOutcome.NO_SLOTS, FlowOutcome.FAILED]
)
def test_ac_004_03_state_returns_to_idle_when_the_flow_ends(
    wa: WaRig, outcome: FlowOutcome
) -> None:
    put(wa, AWAITING)

    press(wa, MENU_CITA, flow=FakeFlow(outcome))

    assert state(wa) is IDLE


def test_ac_004_04_in_progress_leaves_state_unchanged(wa: WaRig) -> None:
    put(wa, AWAITING)

    press(wa, MENU_RESERVA, flow=FakeFlow(FlowOutcome.IN_PROGRESS))

    assert state(wa) is AWAITING


def test_006_reply_ids_are_routed_to_the_flow_and_end_it(wa: WaRig) -> None:
    flow = FakeFlow(FlowOutcome.BOOKED)
    put(wa, AWAITING)

    press(wa, "yes:tok", flow=flow)

    assert [r.reply_id for r in flow.dispatched] == ["yes:tok"]
    assert state(wa) is IDLE


def test_menu_button_outside_the_menu_state_is_treated_as_free_text(wa: WaRig) -> None:
    flow = FakeFlow()

    press(wa, MENU_CITA, flow=flow)

    assert flow.started == []
    assert titles(wa) == ["Cita", "Reserva", "Otro"] and state(wa) is AWAITING


def test_unrecognised_reply_id_is_treated_as_free_text(wa: WaRig) -> None:
    press(wa, "garbage")

    assert titles(wa) == ["Cita", "Reserva", "Otro"]


# --- AC-005 ---------------------------------------------------------------------


def test_ac_005_01_otro_hands_off_and_notifies_the_owner(wa: WaRig) -> None:
    put(wa, AWAITING)

    press(wa, MENU_OTRO)

    (sent,) = wa.messaging.messages
    assert sent.kind == "text" and sent.body == "El responsable te responderá en breve."
    ((to, body),) = wa.sms.messages
    assert to == OWNER and CALLER in body and "web_inbox" in body
    conv = wa.conversations.get("t1", CALLER)
    assert conv.state is HANDED and conv.handed_off_at == wa.now


def test_ac_005_01b_owner_is_told_the_effective_transport(wa: WaRig) -> None:
    wa.retenant(handoff={"transport": "coexistence_app"})
    put(wa, AWAITING)

    press(wa, MENU_OTRO)

    assert "web_inbox" in wa.sms.messages[0][1]


def test_ac_005_02_english_handoff_message(wa: WaRig) -> None:
    wa.retenant(locale="en-GB")
    put(wa, AWAITING)

    press(wa, MENU_OTRO)

    assert wa.messaging.messages[0].body == "The owner will reply to you shortly."


def test_ac_005_03_silent_while_handed_off(wa: WaRig) -> None:
    put(wa, HANDED, last=timedelta(hours=1))

    say(wa)

    assert wa.messaging.messages == [] and wa.sms.messages == []
    assert state(wa) is HANDED


def test_handed_off_ignores_006_reply_ids_too(wa: WaRig) -> None:
    flow = FakeFlow()
    put(wa, HANDED, last=timedelta(hours=1))

    press(wa, "slot:abc", flow=flow)

    assert flow.dispatched == [] and wa.messaging.messages == []


# --- AC-006 ---------------------------------------------------------------------


def test_ac_006_01_resume_at_exactly_quiet_hours(wa: WaRig) -> None:
    put(wa, HANDED, last=timedelta(hours=24))

    say(wa)

    assert titles(wa) == ["Cita", "Reserva", "Otro"]
    assert state(wa) is AWAITING


def test_ac_006_02_still_silent_just_before_quiet_hours(wa: WaRig) -> None:
    put(wa, HANDED, last=timedelta(hours=23, minutes=59))

    say(wa)

    assert wa.messaging.messages == []
    assert wa.conversations.get("t1", CALLER).last_activity_at == wa.now


def test_ac_006_03_owner_echo_extends_the_silence(wa: WaRig) -> None:
    put(wa, HANDED, last=timedelta(hours=30))
    wa.now -= timedelta(hours=2)
    service(wa).handle(wa.tenant, InboundEcho("e1", CALLER, "ya voy"))
    wa.now += timedelta(hours=2)

    say(wa)

    assert wa.messaging.messages == [] and state(wa) is HANDED


def test_quiet_hours_comes_from_tenant_config(wa: WaRig) -> None:
    wa.retenant(handoff={"quiet_hours": 2})
    put(wa, HANDED, last=timedelta(hours=2))

    say(wa)

    assert titles(wa) == ["Cita", "Reserva", "Otro"]


def test_ac_006_04_reset_reactivates_without_sending(wa: WaRig) -> None:
    put(wa, HANDED, last=timedelta(hours=1))

    InboxService(wa.conversations, wa.clock).reset(wa.tenant, CALLER)

    assert state(wa) is IDLE and wa.messaging.messages == []
    say(wa)
    assert titles(wa) == ["Cita", "Reserva", "Otro"]


def test_transport_service_feeds_the_handoff_notice(wa: WaRig) -> None:
    wa.retenant(handoff={"transport": "coexistence_app"})
    from app.domain.handoff import OnboardingResult

    HandoffTransportService(wa.conversations).record_onboarding(
        wa.tenant, OnboardingResult(True), wa.now
    )
    put(wa, AWAITING)

    press(wa, MENU_OTRO)

    assert "coexistence_app" in wa.sms.messages[0][1]
