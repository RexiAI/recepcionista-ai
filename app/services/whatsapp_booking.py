"""Confirmation prompt and booking for a slot the customer picked on WhatsApp."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.core.tenants import TenantContainer
from app.domain.caller import CallerDetails
from app.domain.enums import Language, Urgency
from app.domain.errors import CalendarErrorKind
from app.domain.events import Slot
from app.domain.message_catalog import SPANISH, Messages, messages_for
from app.domain.messaging import Button
from app.domain.money import format_minor_units
from app.domain.result import Err
from app.domain.slot_format import format_slot
from app.domain.whatsapp import NO_PREFIX, SLOT_PREFIX, YES_PREFIX, FlowOutcome
from app.repositories.whatsapp_store import SlotChoice, WhatsappStore
from app.services.outbound import log_failed_send, notify_owner_text
from app.services.slot_offer import SlotOfferService

log = logging.getLogger(__name__)
BOOKING_NOTE = "WhatsApp follow-up booking"


def _staff_name(tenant: TenantContainer, staff_id: str) -> str:
    names = {m.provider_id: m.name for m in tenant.config.staff}
    return names.get(staff_id, staff_id)


def _when(tenant: TenantContainer, start: datetime, staff_id: str) -> str:
    config = tenant.config
    return format_slot(
        config.slots.display_format,
        _staff_name(tenant, staff_id),
        start,
        config.locale,
        ZoneInfo(config.timezone),
    )


def _where(tenant: TenantContainer) -> str:
    business = tenant.config.business
    return business.address if business and business.address else tenant.config.display_name


def _price_line(tenant: TenantContainer, staff_id: str, messages: Messages) -> list[str]:
    member = next((m for m in tenant.config.staff if m.provider_id == staff_id), None)
    business = tenant.config.business
    if member is None or member.price_minor_units is None or business is None:
        return []
    amount = format_minor_units(member.price_minor_units, business.currency or "")
    return [f"{messages.price}: {amount}"]


def confirmation_body(tenant: TenantContainer, choice: SlotChoice) -> str:
    """The prompt summarising the slot, ending with the localized question."""
    messages = messages_for(tenant.config.locale)
    lines = [
        f"{messages.when}: {_when(tenant, choice.start, choice.staff_id)}",
        f"{messages.where}: {_where(tenant)}",
        f"{messages.with_staff}: {_staff_name(tenant, choice.staff_id)}",
        *_price_line(tenant, choice.staff_id, messages),
        messages.count_on_you,
    ]
    return "\n".join(lines)


class BookingConfirmationService:
    """select → confirm (book once) or decline (re-offer)."""

    def __init__(self, store: WhatsappStore, clock: Callable[[], datetime]) -> None:
        self._store = store
        self._offers = SlotOfferService(store, clock)

    def select(self, tenant: TenantContainer, phone: str, row_id: str) -> FlowOutcome:
        token = row_id.removeprefix(SLOT_PREFIX)
        choice = self._store.get_choice(tenant.config.tenant_id, phone, token)
        if choice is None:
            return self._offers.offer(tenant, phone)
        messages = messages_for(tenant.config.locale)
        buttons = [Button(YES_PREFIX + token, messages.yes), Button(NO_PREFIX + token, messages.no)]
        body = confirmation_body(tenant, choice)
        log_failed_send(tenant.messaging.send_buttons(phone, body, buttons), "confirmation")
        return FlowOutcome.IN_PROGRESS

    def decline(self, tenant: TenantContainer, phone: str, token: str) -> FlowOutcome:
        self._offers.offer(tenant, phone)
        return FlowOutcome.DECLINED

    def confirm(
        self, tenant: TenantContainer, phone: str, token: str, profile_name: str | None
    ) -> FlowOutcome:
        choice = self._store.get_choice(tenant.config.tenant_id, phone, token)
        if choice is None:
            return self._offers.offer(tenant, phone)
        if not self._store.claim_booking(token):
            log.info("confirmation token already used: tenant=%s", tenant.config.tenant_id)
            return FlowOutcome.IN_PROGRESS
        return self._book(tenant, phone, token, choice, profile_name or phone)

    def _book(
        self, tenant: TenantContainer, phone: str, token: str, choice: SlotChoice, name: str
    ) -> FlowOutcome:
        config = tenant.config
        length = timedelta(minutes=config.slots.slot_length_minutes)
        slot = Slot(choice.start, choice.start + length, choice.staff_id)
        booked = tenant.calendar.book(slot, _details(tenant, phone, name))
        if isinstance(booked, Err):
            self._store.release_booking(token)
            return self._apologise(tenant, phone, booked.error.kind)
        messages = messages_for(config.locale)
        when = _when(tenant, choice.start, choice.staff_id)
        text = messages.confirmed.format(when=when)
        log_failed_send(tenant.messaging.send_text(phone, text), "booking confirmation")
        owner_text = messages.owner_booking.format(
            customer=name, phone=phone, when=when, staff=_staff_name(tenant, choice.staff_id)
        )
        notify_owner_text(tenant.sms, config.owner_phone, owner_text, "booking")
        return FlowOutcome.BOOKED

    def _apologise(
        self, tenant: TenantContainer, phone: str, kind: CalendarErrorKind
    ) -> FlowOutcome:
        messages = messages_for(tenant.config.locale)
        taken = kind is CalendarErrorKind.SLOT_TAKEN
        text = messages.slot_taken if taken else messages.generic_error
        log_failed_send(tenant.messaging.send_text(phone, text), "apology")
        if taken:
            return self._offers.offer(tenant, phone)
        return FlowOutcome.FAILED


def _details(tenant: TenantContainer, phone: str, name: str) -> CallerDetails:
    spanish = messages_for(tenant.config.locale) is SPANISH
    return CallerDetails(
        name=name,
        callback_phone=phone,
        service_address=_where(tenant),
        problem_description=BOOKING_NOTE,
        urgency=Urgency.QUOTE,
        preferred_language=Language.ES if spanish else Language.EN,
    )
