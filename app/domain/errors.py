"""Typed domain errors.

Expected failures are values (``CalendarError``, ``SmsError``, ``VoiceParseError``)
returned through a Result. ``DomainValidationError`` is the one genuinely raised
error: it signals a violated invariant at construction time, where there is no
result to return.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class CalendarErrorKind(str, Enum):
    """Why a calendar operation could not be completed."""

    SLOT_TAKEN = "SLOT_TAKEN"
    UNAVAILABLE = "UNAVAILABLE"
    INVALID_RANGE = "INVALID_RANGE"
    UNKNOWN_STAFF = "UNKNOWN_STAFF"
    INVALID_ATTENDEE = "INVALID_ATTENDEE"
    CANCEL_FAILED = "CANCEL_FAILED"
    UNKNOWN_BOOKING = "UNKNOWN_BOOKING"


class SmsErrorKind(str, Enum):
    """Why an SMS could not be delivered."""

    DELIVERY_FAILED = "DELIVERY_FAILED"
    INVALID_RECIPIENT = "INVALID_RECIPIENT"


@dataclass(frozen=True)
class CalendarError:
    """A calendar port failure — never an exception."""

    kind: CalendarErrorKind
    detail: str = ""


@dataclass(frozen=True)
class SmsError:
    """An SMS port failure — never an exception."""

    kind: SmsErrorKind
    detail: str = ""


# Every expected failure at a port boundary carries a kind; mapping that kind to
# the code the wire shows has one home instead of one copy per caller.
def error_code(error: CalendarError | SmsError | None) -> str | None:
    """The stable code of an expected failure (``None`` when there was none)."""
    return error.kind.value if error is not None else None


@dataclass(frozen=True)
class VoiceParseError:
    """A vendor payload that could not be normalized, naming the offending field."""

    field: str
    detail: str = "missing or invalid field"


class DomainValidationError(ValueError):
    """A violated domain invariant, naming the field at fault."""

    def __init__(self, field: str, reason: str = "must be a non-empty string") -> None:
        super().__init__(f"{field}: {reason}")
        self.field = field
        self.reason = reason


class TenantConfigError(Exception):
    """Tenant configuration that cannot be used; raised at startup so the app never serves."""
