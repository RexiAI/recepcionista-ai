"""The ports: every vendor boundary the business logic is allowed to see.

Services and domain code depend on these protocols only. Adapters (voice platforms,
the in-memory calendar and SMS fakes, a future Twilio or Google Calendar client)
implement them; no vendor SDK type crosses a port.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Protocol

from app.domain.call_log import CallLogEntry
from app.domain.caller import CallerDetails
from app.domain.errors import CalendarError, SmsError, VoiceParseError
from app.domain.events import EndOfCallEvent, Slot
from app.domain.llm import LlmError, LlmReply
from app.domain.messaging import Button, ListRow, MessagingError
from app.domain.outcomes import CallResult
from app.domain.result import Err, Ok
from app.domain.tenant_user import EventType

CalendarSlotsResult = Ok[list[Slot]] | Err[CalendarError]
CalendarBookResult = Ok[str] | Err[CalendarError]
CalendarCancelResult = Ok[None] | Err[CalendarError]
SmsResult = Ok[None] | Err[SmsError]
MessagingResult = Ok[None] | Err[MessagingError]
EndOfCallResult = Ok[EndOfCallEvent] | Err[VoiceParseError]
LlmResult = Ok[LlmReply] | Err[LlmError]


class VoicePlatform(Protocol):
    """A voice vendor's end-of-call payload, normalized into our own event."""

    vendor: str

    def normalize_end_of_call(self, payload: Mapping[str, Any]) -> EndOfCallResult: ...


class CalendarGateway(Protocol):
    """The calendar the booking service books into."""

    def list_free_slots(
        self, start: datetime, end: datetime, staff_id: str | None = None
    ) -> CalendarSlotsResult: ...

    def book(self, slot: Slot, details: CallerDetails) -> CalendarBookResult: ...

    def cancel(self, booking_ref: str) -> CalendarCancelResult:
        """Cancel the booking ``book`` returned; an expected failure is a value."""


class SmsGateway(Protocol):
    """The SMS channel the owner is notified on."""

    def send(self, to: str, body: str) -> SmsResult: ...


class MessagingGateway(Protocol):
    """The WhatsApp-style channel a tenant talks to its customers on."""

    def send_text(self, to: str, body: str) -> MessagingResult: ...

    def send_buttons(self, to: str, body: str, buttons: Sequence[Button]) -> MessagingResult: ...

    def send_list(self, to: str, body: str, rows: Sequence[ListRow]) -> MessagingResult: ...

    def send_template(
        self,
        to: str,
        template_name: str,
        params: Mapping[str, str],
        buttons: Sequence[Button] = (),
    ) -> MessagingResult: ...


class CallLogStore(Protocol):
    """Persistence for one row per finished call."""

    def add(self, entry: CallLogEntry) -> None: ...

    def list_all(self) -> list[CallLogEntry]: ...


class CallSessionStore(Protocol):
    """In-flight call state, joined with the vendor report at end of call."""

    def save(self, call_id: str, result: CallResult) -> None: ...

    def get(self, call_id: str) -> CallResult | None: ...


class LlmClient(Protocol):
    """A conversation model that can call the booking tools."""

    def build_request(self, messages: Sequence[Mapping[str, Any]]) -> dict[str, Any]: ...

    def complete(self, messages: Sequence[Mapping[str, Any]]) -> LlmResult: ...


class VoiceUsageStore(Protocol):
    """Seconds of AI voice used per tenant and calendar month, counted once per call."""

    def record_call(self, tenant_id: str, month: str, call_id: str, seconds: int) -> bool: ...

    def used_seconds(self, tenant_id: str, month: str) -> int: ...


class EventTypeSource(Protocol):
    """Read-only list of the bookable event types of a calendar account."""

    def list_event_types(self) -> Ok[list[EventType]] | Err[CalendarError]: ...
