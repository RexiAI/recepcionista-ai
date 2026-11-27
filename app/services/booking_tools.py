"""Runs the LLM's booking tool calls against the tenant calendar; every failure is a value."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from app.core.tenant_config import TenantConfig
from app.domain.booking_tools import BOOK_SLOT, FIND_SLOTS
from app.domain.caller import CallerDetails
from app.domain.enums import Language, Urgency
from app.domain.errors import error_code
from app.domain.events import Slot
from app.domain.message_catalog import messages_for
from app.domain.ports import CalendarGateway
from app.domain.result import Err
from app.domain.voice_language import ENGLISH, conversation_language

INVALID_ARGUMENTS = "INVALID_ARGUMENTS"
UNKNOWN_SLOT = "UNKNOWN_SLOT"
UNKNOWN_TOOL = "UNKNOWN_TOOL"


@dataclass(frozen=True)
class ToolResult:
    """What goes back to the model: a payload, or an error code."""

    ok: bool
    payload: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


@dataclass(frozen=True)
class CallBooking:
    """The booking a call made, kept for the end-of-call result."""

    slot: Slot
    details: CallerDetails
    event_id: str


def _fail(code: str) -> ToolResult:
    return ToolResult(ok=False, error=code)


def _arguments(raw: str | Mapping[str, Any]) -> Mapping[str, Any] | None:
    """The arguments object (JSON text is decoded), or None when it is not an object."""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return None
    return raw if isinstance(raw, Mapping) else None


def _text(args: Mapping[str, Any], key: str) -> str | None:
    value = args.get(key)
    return value.strip() if isinstance(value, str) and value.strip() else None


def _day(value: str | None) -> date | None:
    try:
        return date.fromisoformat(value or "")
    except ValueError:
        return None


class BookingTools:
    """``find_slots`` and ``book_slot`` for one call; slot ids only mean something in that call."""

    def __init__(
        self, calendar: CalendarGateway, config: TenantConfig, clock: Callable[[], datetime]
    ) -> None:
        self._calendar = calendar
        self._config = config
        self._clock = clock
        self._zone = ZoneInfo(config.timezone)
        self._slots: dict[str, Slot] = {}
        self._booked: dict[str, ToolResult] = {}
        self.booking: CallBooking | None = None
        self._handlers: dict[str, Callable[[Mapping[str, Any]], ToolResult]] = {
            FIND_SLOTS: self._find_slots,
            BOOK_SLOT: self._book_slot,
        }

    def execute(self, name: str, raw_arguments: str | Mapping[str, Any]) -> ToolResult:
        handler = self._handlers.get(name)
        if handler is None:
            return _fail(UNKNOWN_TOOL)
        args = _arguments(raw_arguments)
        return _fail(INVALID_ARGUMENTS) if args is None else handler(args)

    def _window(self, args: Mapping[str, Any]) -> tuple[datetime, datetime] | None:
        start_day, end_day = _day(_text(args, "date_from")), _day(_text(args, "date_to"))
        if start_day is None or end_day is None:
            return None
        now = self._clock()
        start = max(now, datetime.combine(start_day, time.min, self._zone))
        end = datetime.combine(end_day + timedelta(days=1), time.min, self._zone)
        horizon = now + timedelta(days=self._config.slots.booking_horizon_days)
        return start, min(end, horizon)

    def _find_slots(self, args: Mapping[str, Any]) -> ToolResult:
        window = self._window(args)
        if window is None:
            return _fail(INVALID_ARGUMENTS)
        start, end = window
        if start >= end:
            return ToolResult(ok=True, payload={"slots": []})
        found = self._calendar.list_free_slots(start, end)
        if isinstance(found, Err):
            return _fail(error_code(found.error) or "UNAVAILABLE")
        inside = [s for s in found.value if start <= s.start < end]
        offered = inside[: self._config.slots.max_options]
        return ToolResult(ok=True, payload={"slots": [self._offer(s) for s in offered]})

    def _offer(self, slot: Slot) -> dict[str, Any]:
        slot_id = next((i for i, known in self._slots.items() if known == slot), None)
        if slot_id is None:
            slot_id = f"s{len(self._slots) + 1}"
            self._slots[slot_id] = slot
        local = slot.start.astimezone(self._zone)
        return {"slot_id": slot_id, "start": local.isoformat(), "staff_id": slot.staff_id}

    def _book_slot(self, args: Mapping[str, Any]) -> ToolResult:
        slot_id = _text(args, "slot_id")
        name, phone = _text(args, "caller_name"), _text(args, "caller_phone")
        if slot_id is None or name is None or phone is None:
            return _fail(INVALID_ARGUMENTS)
        slot = self._slots.get(slot_id)
        if slot is None:
            return _fail(UNKNOWN_SLOT)
        if slot_id in self._booked:
            return self._booked[slot_id]
        return self._book(slot_id, slot, self._details(name, phone))

    def _book(self, slot_id: str, slot: Slot, details: CallerDetails) -> ToolResult:
        booked = self._calendar.book(slot, details)
        if isinstance(booked, Err):
            return _fail(error_code(booked.error) or "UNAVAILABLE")
        self.booking = CallBooking(slot, details, booked.value)
        result = ToolResult(ok=True, payload={"event_id": booked.value, "slot_id": slot_id})
        self._booked[slot_id] = result
        return result

    def _details(self, name: str, phone: str) -> CallerDetails:
        config = self._config
        business = config.business.address if config.business and config.business.address else None
        language = conversation_language(config.locale)
        return CallerDetails(
            name=name,
            callback_phone=phone,
            service_address=business or config.display_name,
            problem_description=messages_for(config.locale).voice_booking_note,
            urgency=Urgency.SOON,
            preferred_language=Language.EN if language == ENGLISH else Language.ES,
        )
