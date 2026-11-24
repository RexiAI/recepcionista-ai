"""In-memory SMS gateway standing in for Twilio.

Validates the recipient the way the vendor would, records delivered messages, and
can be told to fail delivery so the degradation path is testable. A Twilio
adapter implements the same port.
"""

from __future__ import annotations

from app.domain.caller import is_us_e164
from app.domain.errors import SmsError, SmsErrorKind
from app.domain.ports import SmsResult
from app.domain.result import Err, Ok


class InMemorySmsGateway:
    """An SMS provider that keeps its outbox in this process."""

    def __init__(self, failure: SmsError | None = None) -> None:
        self._failure = failure
        self.messages: list[tuple[str, str]] = []

    def send(self, to: str, body: str) -> SmsResult:
        if not is_us_e164(to):
            return Err(SmsError(SmsErrorKind.INVALID_RECIPIENT, to or "empty recipient"))
        if self._failure is not None:
            return Err(self._failure)
        self.messages.append((to, body))
        return Ok(None)
