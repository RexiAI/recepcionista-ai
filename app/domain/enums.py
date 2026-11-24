"""Closed enums shared by the domain, the ports, and the wire surface."""

from __future__ import annotations

from enum import Enum

from app.domain.errors import DomainValidationError


class Language(str, Enum):
    """The languages the demo receptionist speaks."""

    EN = "EN"
    ES = "ES"

    @classmethod
    def parse(cls, raw: str) -> Language:
        """Parse a language code, rejecting anything outside the closed set."""
        try:
            return cls(raw.strip().upper())
        except ValueError:
            raise DomainValidationError("language", f"unsupported value {raw!r}") from None


class Urgency(str, Enum):
    """How quickly the caller needs a technician."""

    EMERGENCY_NOW = "EMERGENCY_NOW"
    SOON = "SOON"
    QUOTE = "QUOTE"

    @classmethod
    def parse(cls, raw: str) -> Urgency:
        """Parse a caller-declared urgency, rejecting anything outside the closed set."""
        try:
            return cls(raw.strip().upper())
        except ValueError:
            raise DomainValidationError("urgency", f"unsupported value {raw!r}") from None


class CallOutcome(str, Enum):
    """The result of the booking half of the call flow."""

    BOOKED = "BOOKED"
    NOT_BOOKED = "NOT_BOOKED"
