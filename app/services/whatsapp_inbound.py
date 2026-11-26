"""Route a customer's WhatsApp reply to the slot-offer or booking handler."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime

from app.core.tenants import TenantContainer
from app.domain.whatsapp import NO_PREFIX, SEE_SLOTS_ID, SLOT_PREFIX, YES_PREFIX, InboundReply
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

    def handle(self, tenant: TenantContainer, reply: InboundReply) -> None:
        if not self._store.claim_message(tenant.config.tenant_id, reply.wamid):
            log.info("duplicate inbound message ignored: %s", reply.wamid)
            return
        rid = reply.reply_id
        if rid == SEE_SLOTS_ID:
            self._offers.offer(tenant, reply.phone)
        elif rid.startswith(SLOT_PREFIX):
            self._booking.select(tenant, reply.phone, rid)
        elif rid.startswith(YES_PREFIX):
            self._booking.confirm(
                tenant, reply.phone, rid.removeprefix(YES_PREFIX), reply.profile_name
            )
        elif rid.startswith(NO_PREFIX):
            self._booking.decline(tenant, reply.phone, rid.removeprefix(NO_PREFIX))
        else:
            log.info("unrecognised reply id ignored: %s", rid)
