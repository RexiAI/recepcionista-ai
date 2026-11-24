"""Unit tests for report arithmetic edge cases."""

from __future__ import annotations

import pytest

from app.domain.enums import CallOutcome
from app.services.report import build_cost_report
from tests.support.builders import make_entry


def test_zero_calls_yields_a_zeroed_report() -> None:
    report = build_cost_report([])

    assert report.calls == 0
    assert report.total_minutes == 0.0
    assert report.total_cost_minor_units == 0
    assert report.average_cost_per_minute_minor_units == 0.0
    assert report.calls_without_cost == 0
    assert report.booking_success_rate == 0.0


def test_calls_without_cost_are_counted_separately_and_excluded_from_the_average() -> None:
    entries = [
        make_entry(call_id="call-1", duration_seconds=120, cost_minor_units=60),
        make_entry(call_id="call-2", duration_seconds=180, cost_minor_units=None),
    ]

    report = build_cost_report(entries)

    assert report.calls == 2
    assert report.total_minutes == 5.0
    assert report.calls_without_cost == 1
    assert report.total_cost_minor_units == 60
    assert report.average_cost_per_minute_minor_units == 30.0


def test_all_calls_without_cost_yields_a_zero_average() -> None:
    entries = [make_entry(call_id="call-1", cost_minor_units=None)]

    report = build_cost_report(entries)

    assert report.average_cost_per_minute_minor_units == 0.0
    assert report.calls_without_cost == 1


def test_zero_duration_does_not_divide_by_zero() -> None:
    entries = [make_entry(call_id="call-1", duration_seconds=0, cost_minor_units=10)]

    report = build_cost_report(entries)

    assert report.total_minutes == 0.0
    assert report.average_cost_per_minute_minor_units == 0.0


def test_success_rate_counts_only_booked_calls() -> None:
    entries = [
        make_entry(call_id="call-1", backend_outcome=CallOutcome.BOOKED),
        make_entry(call_id="call-2", backend_outcome=CallOutcome.NOT_BOOKED),
        make_entry(call_id="call-3", backend_outcome=CallOutcome.NOT_BOOKED),
    ]

    assert build_cost_report(entries).booking_success_rate == 1 / 3


def test_report_is_immutable() -> None:
    report = build_cost_report([])

    with pytest.raises(AttributeError):
        report.calls = 5  # type: ignore[misc]
