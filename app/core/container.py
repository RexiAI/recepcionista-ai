"""App-scoped adapters: built once per app, injected where needed.

Held on ``app.state`` rather than in module-level globals, so a test can build an
app with different fakes and nothing leaks between them.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.adapters.calendar.in_memory import InMemoryCalendarGateway
from app.adapters.sms.in_memory import InMemorySmsGateway
from app.adapters.voice.retell import RetellVoicePlatform
from app.adapters.voice.vapi import VapiVoicePlatform
from app.core.config import Settings
from app.domain.ports import CalendarGateway, CallSessionStore, SmsGateway, VoicePlatform
from app.repositories.call_sessions import InMemoryCallSessionStore


@dataclass(frozen=True)
class Container:
    """The vendor adapters one app instance runs against."""

    voices: Mapping[str, VoicePlatform]
    calendar: CalendarGateway
    sms: SmsGateway
    sessions: CallSessionStore
    clock: Callable[[], datetime]


def build_container(settings: Settings) -> Container:
    """Wire the default (credential-free) adapters.

    Retell is the concrete voice vendor; Vapi is a documented stub that
    normalizes payloads but carries no live traffic (human-gate resolution 1).
    The calendar and SMS in-memory adapters stand in for Google Calendar and
    Twilio until those credentials exist.
    """
    return Container(
        voices={"retell": RetellVoicePlatform(), "vapi": VapiVoicePlatform()},
        calendar=InMemoryCalendarGateway(
            slot_length=timedelta(minutes=settings.slot_length_minutes),
            timezone=ZoneInfo(settings.calendar_timezone),
        ),
        sms=InMemorySmsGateway(),
        sessions=InMemoryCallSessionStore(),
        clock=lambda: datetime.now(tz=timezone.utc),
    )
