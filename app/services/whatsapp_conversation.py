"""The inbound WhatsApp conversation: menu, spec 006 booking flow, owner handoff, resume."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime, timedelta
from typing import Protocol

from app.core.tenants import TenantContainer
from app.domain.conversation import (
    MENU_CITA,
    MENU_IDS,
    MENU_OTRO,
    MENU_RESERVA,
    Conversation,
    ConversationState,
    MessageDirection,
)
from app.domain.message_catalog import messages_for
from app.domain.messaging import Button
from app.domain.whatsapp import FlowOutcome, InboundEcho, InboundEvent, InboundMessage, InboundReply
from app.repositories.conversation_store import ConversationStore
from app.repositories.whatsapp_store import WhatsappStore
from app.services.handoff_transport import HandoffTransportService
from app.services.outbound import log_failed_send, notify_owner_text

log = logging.getLogger(__name__)


class BookingFlow(Protocol):
    """The spec 006 booking flow, as this conversation drives it."""

    def start(self, tenant: TenantContainer, phone: str) -> FlowOutcome: ...

    def dispatch(self, tenant: TenantContainer, reply: InboundReply) -> FlowOutcome | None: ...


class InboundConversationService:
    """Turns inbound customer messages and owner echoes into replies and state changes."""

    def __init__(
        self,
        store: WhatsappStore,
        conversations: ConversationStore,
        clock: Callable[[], datetime],
        flow: BookingFlow,
    ) -> None:
        self._store = store
        self._conversations = conversations
        self._clock = clock
        self._flow = flow
        self._transport = HandoffTransportService(conversations)

    def handle(self, tenant: TenantContainer, event: InboundEvent) -> None:
        if not self._store.claim_message(tenant.config.tenant_id, event.wamid):
            log.info("duplicate inbound message ignored: %s", event.wamid)
        elif isinstance(event, InboundEcho):
            self._echo(tenant, event)
        else:
            self._customer(tenant, event)

    # --- owner echo ------------------------------------------------------------

    def _echo(self, tenant: TenantContainer, echo: InboundEcho) -> None:
        tenant_id, now = tenant.config.tenant_id, self._clock()
        direction = MessageDirection.OWNER_ECHO
        self._conversations.log_message(
            tenant_id, echo.phone, direction, echo.text, now, echo.wamid
        )
        self._conversations.record_activity(tenant_id, echo.phone, now)

    # --- customer message ------------------------------------------------------

    def _customer(self, tenant: TenantContainer, message: InboundMessage) -> None:
        tenant_id, now = tenant.config.tenant_id, self._clock()
        direction = MessageDirection.CUSTOMER
        self._conversations.log_message(
            tenant_id, message.phone, direction, message.text, now, message.wamid
        )
        current = self._conversations.get(tenant_id, message.phone)
        awake = self._awake(tenant, current, now)
        if awake is None:
            self._conversations.record_activity(tenant_id, message.phone, now)
            return
        self._route(tenant, message, replace(awake, last_activity_at=now))

    def _awake(
        self, tenant: TenantContainer, conversation: Conversation, now: datetime
    ) -> Conversation | None:
        """The conversation the bot may answer, or ``None`` while the owner has the floor."""
        if conversation.state is not ConversationState.HANDED_OFF:
            return conversation
        last = conversation.last_activity_at or conversation.handed_off_at or now
        quiet = timedelta(hours=tenant.config.handoff.quiet_hours)
        if now - last >= quiet:
            return replace(conversation, state=ConversationState.IDLE, handed_off_at=None)
        return None

    def _route(self, tenant: TenantContainer, message: InboundMessage, conv: Conversation) -> None:
        rid = message.reply_id
        reply = message.as_reply()
        if rid in MENU_IDS and conv.state is ConversationState.AWAITING_CHOICE:
            self._menu_choice(tenant, message, conv)
        elif reply is not None and (outcome := self._flow.dispatch(tenant, reply)) is not None:
            self._conversations.save(_after(conv, outcome))
        else:
            self._send_menu(tenant, conv)

    def _menu_choice(
        self, tenant: TenantContainer, message: InboundMessage, conv: Conversation
    ) -> None:
        if message.reply_id == MENU_OTRO:
            self._hand_off(tenant, conv)
            return
        outcome = self._flow.start(tenant, message.phone)
        self._conversations.save(_after(conv, outcome))

    def _send_menu(self, tenant: TenantContainer, conv: Conversation) -> None:
        texts = messages_for(tenant.config.locale)
        buttons = [
            Button(MENU_CITA, texts.menu_cita),
            Button(MENU_RESERVA, texts.menu_reserva),
            Button(MENU_OTRO, texts.menu_otro),
        ]
        log_failed_send(tenant.messaging.send_buttons(conv.phone, texts.menu_body, buttons), "menu")
        self._conversations.save(replace(conv, state=ConversationState.AWAITING_CHOICE))

    def _hand_off(self, tenant: TenantContainer, conv: Conversation) -> None:
        texts = messages_for(tenant.config.locale)
        log_failed_send(tenant.messaging.send_text(conv.phone, texts.handoff_notice), "handoff")
        transport = self._transport.effective(tenant)
        notice = texts.owner_handoff.format(phone=conv.phone, transport=transport)
        notify_owner_text(tenant.sms, tenant.config.owner_phone, notice, "handoff")
        now = self._clock()
        self._conversations.save(
            replace(
                conv, state=ConversationState.HANDED_OFF, handed_off_at=now, last_activity_at=now
            )
        )


def _after(conv: Conversation, outcome: FlowOutcome) -> Conversation:
    """In-progress flows keep the state; every ending sends the customer back to idle."""
    if outcome is FlowOutcome.IN_PROGRESS:
        return conv
    return replace(conv, state=ConversationState.IDLE)
