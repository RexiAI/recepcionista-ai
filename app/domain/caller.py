"""The CallerDetails value object — everything the call collects."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.domain.enums import Language, Urgency
from app.domain.errors import DomainValidationError

# NANP-shaped US E.164: +1, area code and exchange both starting 2-9.
_US_E164 = re.compile(r"\+1[2-9]\d{2}[2-9]\d{6}")

# Every field the call must collect; the preferred time window is informational
# and may be empty (10-tasks.md task 1, human-gate resolution 4).
REQUIRED_TEXT_FIELDS: tuple[str, ...] = (
    "name",
    "callback_phone",
    "service_address",
    "problem_description",
)


def is_us_e164(value: str) -> bool:
    """True when ``value`` is a US E.164 number (human-gate resolution 3)."""
    return _US_E164.fullmatch(value) is not None


@dataclass(frozen=True)
class CallerDetails:
    """What the receptionist collected during a call."""

    name: str
    callback_phone: str
    service_address: str
    problem_description: str
    urgency: Urgency
    preferred_language: Language
    preferred_time_window: str = ""
    gas_leak_suspected: bool | None = None

    def __post_init__(self) -> None:
        for field_name in REQUIRED_TEXT_FIELDS:
            value: object = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise DomainValidationError(field_name)

    @property
    def phone_validated(self) -> bool:
        """Whether ``callback_phone`` is a US E.164 number.

        An unusable phone is kept verbatim and flagged here rather than dropped
        (human-gate resolution 3): the owner can still call it back.
        """
        return is_us_e164(self.callback_phone)
