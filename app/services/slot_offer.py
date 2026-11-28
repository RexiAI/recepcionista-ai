"""Offer the earliest free slots of every staff member as a WhatsApp list."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.core.tenant_config import StaffMember
from app.core.tenants import TenantContainer
from app.domain.errors import CalendarError
from app.domain.events import Slot
from app.domain.message_catalog import messages_for
from app.domain.messaging import MAX_LIST_ROWS, ListRow
from app.domain.result import Err, Ok
from app.domain.slot_format import ROW_TITLE_LIMIT, format_slot
from app.domain.whatsapp import SLOT_PREFIX, FlowOutcome
from app.repositories.whatsapp_store import WhatsappStore
from app.services.outbound import log_failed_send


class SlotOfferService:
    """Lists free slots and remembers each offered row behind an opaque token."""

    def __init__(self, store: WhatsappStore, clock: Callable[[], datetime]) -> None:
        self._store = store
        self._clock = clock

    def offer(self, tenant: TenantContainer, phone: str) -> FlowOutcome:
        messages = messages_for(tenant.config.locale)
        url = tenant.config.booking_url
        if url is not None:
            # A tenant with its own booking page offers no in-chat slots; the link ends the flow.
            text = messages.booking_link.format(booking_url=url)
            log_failed_send(tenant.messaging.send_text(phone, text), "booking link")
            return FlowOutcome.NO_SLOTS
        found = self._free_slots(tenant)
        if isinstance(found, Err):
            log_failed_send(tenant.messaging.send_text(phone, messages.generic_error), "apology")
            return FlowOutcome.FAILED
        if not found.value:
            log_failed_send(tenant.messaging.send_text(phone, messages.no_slots), "no-slots")
            return FlowOutcome.NO_SLOTS
        rows = [self._row(tenant, phone, staff, slot) for staff, slot in found.value]
        log_failed_send(tenant.messaging.send_list(phone, messages.pick_slot, rows), "slot list")
        return FlowOutcome.IN_PROGRESS

    def _free_slots(
        self, tenant: TenantContainer
    ) -> Ok[list[tuple[StaffMember, Slot]]] | Err[CalendarError]:
        config = tenant.config
        now = self._clock()
        end = now + timedelta(days=config.slots.booking_horizon_days)
        found: list[tuple[StaffMember, Slot]] = []
        for staff in (m for m in config.staff if m.visible):
            listed = tenant.calendar.list_free_slots(now, end, staff.provider_id)
            if isinstance(listed, Err):
                return listed
            found.extend((staff, replace(s, staff_id=staff.provider_id)) for s in listed.value)
        found.sort(key=lambda pair: pair[1].start)
        limit = min(config.slots.max_options, MAX_LIST_ROWS)
        return Ok(found[:limit])

    def _row(self, tenant: TenantContainer, phone: str, staff: StaffMember, slot: Slot) -> ListRow:
        config = tenant.config
        token = self._store.create_token(config.tenant_id, phone, staff.provider_id, slot.start)
        zone = ZoneInfo(config.timezone)
        shown = format_slot(
            config.slots.display_format, staff.name, slot.start, config.locale, zone
        )
        title = shown[:ROW_TITLE_LIMIT]
        return ListRow(SLOT_PREFIX + token, title, staff.name)
