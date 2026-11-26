"""Test-data builders (docs/TESTING.md §Test Data (Builder Pattern))."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from app.core.tenant_config import TenantConfig
from app.domain.call_log import CallLogEntry
from app.domain.caller import CallerDetails
from app.domain.enums import CallOutcome, Language, Urgency
from app.domain.events import EndOfCallEvent, Slot
from app.domain.outcomes import CallResult

TZ = ZoneInfo("America/New_York")

DEFAULT_DETAILS: dict[str, Any] = {
    "name": "Pat Rivera",
    "callback_phone": "+13055550100",
    "service_address": "1200 Biscayne Blvd, Miami FL",
    "problem_description": "the kitchen faucet is dripping",
    "urgency": Urgency.SOON,
    "preferred_language": Language.EN,
    "preferred_time_window": "",
}

ENDED_AT = datetime(2026, 11, 24, 14, 0, tzinfo=timezone.utc)


def make_details(**overrides: Any) -> CallerDetails:
    return CallerDetails(**{**DEFAULT_DETAILS, **overrides})


def make_slot(start: datetime | None = None) -> Slot:
    slot_start = start or datetime(2026, 11, 24, 9, 0, tzinfo=TZ)
    return Slot(start=slot_start, end=slot_start + timedelta(hours=1))


def make_event(**overrides: Any) -> EndOfCallEvent:
    values: dict[str, Any] = {
        "call_id": "call-abc-123",
        "duration_seconds": 125,
        "detected_languages": (Language.EN, Language.ES),
        "outcome": CallOutcome.BOOKED,
        "ended_at": ENDED_AT,
        "called_number": "+13055550120",
        "cost_minor_units": 34,
    }
    return EndOfCallEvent(**{**values, **overrides})


def make_result(**overrides: Any) -> CallResult:
    values: dict[str, Any] = {
        "status": CallOutcome.BOOKED,
        "details": make_details(),
        "event_id": "gcal-event-1",
        "slot": make_slot(),
    }
    return CallResult(**{**values, **overrides})


def make_not_booked_result(**overrides: Any) -> CallResult:
    values: dict[str, Any] = {"status": CallOutcome.NOT_BOOKED, "event_id": None, "slot": None}
    return make_result(**{**values, **overrides})


def make_entry(**overrides: Any) -> CallLogEntry:
    values: dict[str, Any] = {
        "call_id": "call-abc-123",
        "duration_seconds": 120,
        "detected_languages": (Language.EN, Language.ES),
        "outcome": CallOutcome.BOOKED,
        "cost_minor_units": 60,
        "recorded_at": ENDED_AT,
        "backend_outcome": None,
    }
    return CallLogEntry(**{**values, **overrides})


def make_tenant_data(**overrides: Any) -> dict[str, Any]:
    """A valid raw tenant mapping (ai_voice); override top-level keys."""
    data: dict[str, Any] = {
        "tenant_id": "acme",
        "display_name": "Acme Plumbing",
        "timezone": "America/New_York",
        "locale": "en-US",
        "country": "US",
        "contact_mode": "ai_voice",
        "owner_phone": "+13055550110",
        "calendar": {"provider": "in_memory"},
        "whatsapp": {"provider": "in_memory", "phone_number_id": "1001", "templates": {}},
        "voice": {"provider": "in_memory", "phone_number": "+13055550120"},
        "staff": [{"name": "Pat", "provider_id": "p1"}],
        "slots": {
            "max_options": 3,
            "slot_length_minutes": 60,
            "booking_horizon_days": 7,
            "display_format": "preset:es",
        },
        "plan": {
            "id": "us_premium_600",
            "voice_minutes_per_month": 600,
            "whatsapp_followups_per_month": 600,
        },
    }
    data.update(overrides)
    return {key: value for key, value in data.items() if value is not None}


def make_tenant(**overrides: Any) -> TenantConfig:
    return TenantConfig.model_validate(make_tenant_data(**overrides))


ES_OWNER_PHONE = "+34612345678"


def es_followup(**overrides: Any) -> dict[str, Any]:
    """Overrides for a Spanish whatsapp_followup tenant (no voice)."""
    values: dict[str, Any] = {
        "country": "ES",
        "locale": "es-ES",
        "timezone": "Europe/Madrid",
        "owner_phone": ES_OWNER_PHONE,
        "contact_mode": "whatsapp_followup",
        "voice": None,
        # spec 006: whatsapp_followup tenants must have a telephony routing number.
        "telephony": {"phone_number": "+34910000001"},
        "plan": {
            "id": "es_whatsapp_30",
            "voice_minutes_per_month": 0,
            "whatsapp_followups_per_month": 30,
        },
    }
    values.update(overrides)
    return values
