"""In-memory SMS gateway standing in for Twilio.

Validates the recipient against the tenant's country, records delivered messages, and
can be told to fail delivery so the degradation path is testable. A Twilio
adapter implements the same port.
"""

from __future__ import annotations

from app.domain.errors import SmsError, SmsErrorKind
from app.domain.phones import is_valid_for_country
from app.domain.ports import SmsResult
from app.domain.result import Err, Ok


class InMemorySmsGateway:
    """An SMS provider that keeps its outbox in this process."""

    def __init__(self, country: str = "US", failure: SmsError | None = None) -> None:
        self._country = country
        self._failure = failure
        self.messages: list[tuple[str, str]] = []

    def send(self, to: str, body: str) -> SmsResult:
        if not is_valid_for_country(to, self._country):
            return Err(SmsError(SmsErrorKind.INVALID_RECIPIENT, to or "empty recipient"))
        if self._failure is not None:
            return Err(self._failure)
        self.messages.append((to, body))
        return Ok(None)
