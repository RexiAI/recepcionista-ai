"""Route a customer's WhatsApp reply to the slot-offer or booking handler."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime

from app.core.tenants import TenantContainer
from app.domain.whatsapp import (
    NO_PREFIX,
    SEE_SLOTS_ID,
    SLOT_PREFIX,
    YES_PREFIX,
    FlowOutcome,
    InboundReply,
)
from app.repositories.whatsapp_store import WhatsappStore
from app.services.slot_offer import SlotOfferService
from app.services.whatsapp_booking import BookingConfirmationService

log = logging.getLogger(__name__)


class InboundReplyRouter:
    """Dispatches by reply-id prefix; a redelivered message id is handled once."""

    def __init__(self, store: WhatsappStore, clock: Callable[[], datetime]) -> None:
        self._store = store
        self._offers = SlotOfferService(store, clock)
        self._booking = BookingConfirmationService(store, clock)

    def handle(self, tenant: TenantContainer, reply: InboundReply) -> FlowOutcome | None:
        if not self._store.claim_message(tenant.config.tenant_id, reply.wamid):
            log.info("duplicate inbound message ignored: %s", reply.wamid)
            return None
        return self.dispatch(tenant, reply)

    def start(self, tenant: TenantContainer, phone: str) -> FlowOutcome:
        """The booking flow's entry point: offer the earliest free slots."""
        return self._offers.offer(tenant, phone)

    def dispatch(self, tenant: TenantContainer, reply: InboundReply) -> FlowOutcome | None:
        """Route one already-deduplicated reply; ``None`` when the id is not a booking-flow id."""
        rid = reply.reply_id
        if rid == SEE_SLOTS_ID:
            return self.start(tenant, reply.phone)
        if rid.startswith(SLOT_PREFIX):
            return self._booking.select(tenant, reply.phone, rid)
        if rid.startswith(YES_PREFIX):
            token = rid.removeprefix(YES_PREFIX)
            return self._booking.confirm(tenant, reply.phone, token, reply.profile_name)
        if rid.startswith(NO_PREFIX):
            return self._booking.decline(tenant, reply.phone, rid.removeprefix(NO_PREFIX))
        log.info("unrecognised reply id ignored: %s", rid)
        return None
