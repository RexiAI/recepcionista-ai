"""Acceptance tests for AC-001-28, AC-001-29, AC-001-30 — SMS summary composer."""

from __future__ import annotations

from app.domain.sms_summary import compose_owner_summary
from tests.support.builders import make_details, make_not_booked_result, make_result, make_slot


def test_ac_001_28_summary_contains_every_collected_field() -> None:
    """AC-001-28: summary contains every collected field."""
    details = make_details(
        name="Alex Chen",
        callback_phone="+13055551234",
        service_address="88 Ocean Drive, Miami Beach FL",
        problem_description="the water heater is leaking",
        urgency=make_details().urgency,
    )

    text = compose_owner_summary(make_result(details=details))

    assert details.preferred_language.value in text
    assert "Alex Chen" in text
    assert "+13055551234" in text
    assert "88 Ocean Drive, Miami Beach FL" in text
    assert "the water heater is leaking" in text
    assert details.urgency.value in text


def test_ac_001_29_booked_summary_shows_the_booked_time() -> None:
    """AC-001-29: booked summary shows the booked time."""
    slot = make_slot()

    text = compose_owner_summary(make_result(slot=slot))

    assert f"{slot.start:%Y-%m-%d %H:%M}" in text


def test_ac_001_30_not_booked_summary_says_call_back() -> None:
    """AC-001-30: not booked summary says call back."""
    text = compose_owner_summary(make_not_booked_result())

    assert "NOT BOOKED - call back" in text
