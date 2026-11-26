"""Vendor-neutral end-of-call payload fixture (the ``in_memory`` voice platform shape)."""

from __future__ import annotations

from typing import Any

from tests.support.builders import ENDED_AT

VENDOR_CALL_ID = "call-abc-123"
DURATION_SECONDS = 125
COST_MINOR_UNITS = 34
LANGUAGES = ["en-US", "es-US"]
CALLED_NUMBER = "+13055550120"


def end_of_call(**overrides: Any) -> dict[str, Any]:
    """An in_memory end-of-call payload; ``None`` overrides drop the key."""
    payload: dict[str, Any] = {
        "call_id": VENDOR_CALL_ID,
        "called_number": CALLED_NUMBER,
        "duration_seconds": DURATION_SECONDS,
        "detected_languages": list(LANGUAGES),
        "outcome": "booked",
        "ended_at": ENDED_AT.isoformat().replace("+00:00", "Z"),
        "cost_minor_units": COST_MINOR_UNITS,
    }
    payload.update(overrides)
    return {key: value for key, value in payload.items() if value is not None}
