"""The per-call flow: classify, book, degrade gracefully, notify the owner."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime

from app.domain.caller import CallerDetails
from app.domain.outcomes import BookingAttempt, CallResult, Classification
from app.domain.ports import CallSessionStore, SmsGateway
from app.domain.urgency import classify_urgency
from app.services.booking_service import BookingService
from app.services.notification import notify_owner

log = logging.getLogger(__name__)


class CallOrchestrator:
    """Runs one call end to end and returns its outcome."""

    def __init__(
        self,
        booking: BookingService,
        sms: SmsGateway,
        sessions: CallSessionStore,
        owner_phone: str,
        clock: Callable[[], datetime],
    ) -> None:
        self._booking = booking
        self._sms = sms
        self._sessions = sessions
        self._owner_phone = owner_phone
        self._clock = clock

    def run(self, call_id: str, details: CallerDetails) -> CallResult:
        classification = classify_urgency(details)
        attempt = self._booking.book_next_available(details, self._clock())
        result = self._build_result(attempt, details, classification)
        # Tell the owner what happened — even when nothing could be booked.
        result = replace(
            result, notification_error=notify_owner(self._sms, self._owner_phone, result)
        )
        self._sessions.save(call_id, result)
        log.info(
            "call flow finished: call_id=%s status=%s emergency=%s",
            call_id,
            result.status.value,
            result.is_emergency,
        )
        return result

    @staticmethod
    def _build_result(
        attempt: BookingAttempt, details: CallerDetails, classification: Classification
    ) -> CallResult:
        return CallResult(
            status=attempt.status,
            details=details,
            event_id=attempt.event_id,
            slot=attempt.slot,
            is_emergency=classification.is_emergency,
            safety_instruction=classification.safety_instruction,
            booking_error=attempt.error,
        )
