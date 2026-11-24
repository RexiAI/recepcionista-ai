"""The operation run when the voice platform reports a call ended."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from app.domain.call_log import CallLogEntry
from app.domain.errors import SmsError
from app.domain.events import EndOfCallEvent
from app.domain.outcomes import CallResult
from app.domain.ports import CallLogStore, SmsGateway
from app.services.notification import notify_owner

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class EndOfCallOutcome:
    """What the handler did: the persisted row and how the SMS went."""

    entry: CallLogEntry
    sms_error: SmsError | None = None


class EndOfCallHandler:
    """Persists the call and sends the owner exactly one summary."""

    def __init__(self, logs: CallLogStore, sms: SmsGateway, owner_phone: str) -> None:
        self._logs = logs
        self._sms = sms
        self._owner_phone = owner_phone

    def handle(self, event: EndOfCallEvent, result: CallResult) -> EndOfCallOutcome:
        entry = CallLogEntry.from_event(event, backend_outcome=result.status)
        # Persist first: a delivery failure must never lose the call record.
        self._logs.add(entry)
        sms_error = notify_owner(self._sms, self._owner_phone, result)
        log.info(
            "end of call handled: call_id=%s duration_seconds=%d",
            entry.call_id,
            entry.duration_seconds,
        )
        return EndOfCallOutcome(entry=entry, sms_error=sms_error)
