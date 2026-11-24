"""Acceptance tests for AC-001-26, AC-001-27 — call log model and repository."""

from __future__ import annotations

from app.domain.call_log import CallLogEntry
from app.repositories.sqlite_call_log import SqliteCallLogStore
from tests.support.builders import make_entry, make_event


def test_ac_001_26_a_call_is_persisted_with_its_fields(log_store: SqliteCallLogStore) -> None:
    """AC-001-26: a call is persisted with its fields."""
    event = make_event()

    log_store.add(CallLogEntry.from_event(event))
    stored = log_store.list_all()

    assert len(stored) == 1
    entry = stored[0]
    assert entry.call_id == event.call_id
    assert entry.duration_seconds == event.duration_seconds
    assert entry.detected_languages == event.detected_languages
    assert entry.outcome is event.outcome
    assert entry.cost_minor_units == event.cost_minor_units
    assert entry.recorded_at == event.ended_at


def test_ac_001_27_logs_are_listed_for_the_report(log_store: SqliteCallLogStore) -> None:
    """AC-001-27: logs are listed for the report."""
    entries = [make_entry(call_id=f"call-{index}") for index in range(3)]

    for entry in entries:
        log_store.add(entry)

    stored = log_store.list_all()

    assert len(stored) == 3
    assert {entry.call_id for entry in stored} == {entry.call_id for entry in entries}
