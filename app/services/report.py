"""Demo cost report: call count, minutes, cost, cost per minute, success rate."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from app.domain.call_log import CallLogEntry
from app.domain.enums import CallOutcome


@dataclass(frozen=True)
class CostReport:
    """The numbers the HTTP endpoint and the CLI both render."""

    calls: int
    total_minutes: float
    total_cost_minor_units: int
    average_cost_per_minute_minor_units: float
    calls_without_cost: int
    booking_success_rate: float
    calls_without_outcome: int


def build_cost_report(entries: Sequence[CallLogEntry]) -> CostReport:
    """Compute the report; a vendor that reported no cost is excluded, not guessed."""
    priced = _priced(entries)
    decided = [entry for entry in entries if entry.backend_outcome is not None]
    total_cost = sum(entry.cost_minor_units or 0 for entry in priced)

    return CostReport(
        calls=len(entries),
        total_minutes=_minutes(entries),
        total_cost_minor_units=total_cost,
        average_cost_per_minute_minor_units=_ratio(total_cost, _minutes(priced)),
        calls_without_cost=len(entries) - len(priced),
        booking_success_rate=_ratio(_booked(entries), len(decided)),
        calls_without_outcome=len(entries) - len(decided),
    )


def _priced(entries: Sequence[CallLogEntry]) -> list[CallLogEntry]:
    return [entry for entry in entries if entry.cost_minor_units is not None]


def _minutes(entries: Sequence[CallLogEntry]) -> float:
    return sum(entry.duration_seconds for entry in entries) / 60


def _booked(entries: Sequence[CallLogEntry]) -> int:
    return sum(1 for entry in entries if entry.backend_outcome is CallOutcome.BOOKED)


def _ratio(numerator: float, denominator: float) -> float:
    """Divide, yielding zero instead of raising when there is nothing to divide by."""
    if denominator == 0:
        return 0.0
    return numerator / denominator
