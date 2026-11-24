"""Vendor end-of-call payload fixtures.

Both fixtures describe the *same* call, so a conforming pair of adapters must
normalize them to an equal ``EndOfCallEvent`` (AC-001-09). The payload shapes
mirror the documented subsets each adapter accepts — see the adapter modules.
"""

from __future__ import annotations

from typing import Any

from tests.support.builders import ENDED_AT

VENDOR_CALL_ID = "call-abc-123"
DURATION_SECONDS = 125
COST_MINOR_UNITS = 34
LANGUAGES = ["en-US", "es-US"]


def retell_end_of_call(**overrides: Any) -> dict[str, Any]:
    """Retell end-of-call payload: milliseconds, cents, snake_case."""
    call: dict[str, Any] = {
        "call_id": VENDOR_CALL_ID,
        "duration_ms": DURATION_SECONDS * 1000,
        "languages": list(LANGUAGES),
        "outcome": "booked",
        "end_timestamp": int(ENDED_AT.timestamp() * 1000),
        "call_cost": {"combined_cost": COST_MINOR_UNITS},
    }
    call.update(overrides)
    return {"event": "call_ended", "call": call}


def vapi_end_of_call(**overrides: Any) -> dict[str, Any]:
    """Vapi end-of-call payload: seconds, USD, camelCase, ISO timestamp."""
    call: dict[str, Any] = {
        "id": VENDOR_CALL_ID,
        "durationSeconds": DURATION_SECONDS,
        "languages": list(LANGUAGES),
        "outcome": "booked",
        "endedAt": ENDED_AT.isoformat().replace("+00:00", "Z"),
        "cost": COST_MINOR_UNITS / 100,
    }
    call.update(overrides)
    return {"message": {"type": "end-of-call-report", "call": call}}
