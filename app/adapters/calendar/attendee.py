"""The synthetic attendee both providers book under.

The customer is never asked for an email: the attendee's address is derived from
their E.164 phone on a domain the tenant owns, and the real phone travels in the notes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.domain.caller import CallerDetails
from app.domain.e164 import E164_PATTERN
from app.domain.errors import CalendarError, CalendarErrorKind
from app.domain.rendering import render_event_description
from app.domain.result import Err, Ok


@dataclass(frozen=True)
class Attendee:
    name: str
    email: str
    notes: str
    phone: str


def build_attendee(details: CallerDetails, domain: str) -> Ok[Attendee] | Err[CalendarError]:
    """``<digits>@<domain>`` attendee for ``details``, or INVALID_ATTENDEE for a non-E.164 phone."""
    phone = details.callback_phone
    if re.fullmatch(E164_PATTERN, phone) is None:
        return Err(CalendarError(CalendarErrorKind.INVALID_ATTENDEE, "phone is not E.164"))
    email = f"{phone.removeprefix('+')}@{domain}"
    return Ok(Attendee(details.name, email, render_event_description(details), phone))
