"""Unit tests for the SQLite call-log store mapping."""

from __future__ import annotations

from datetime import timedelta

from app.domain.call_log import CallLogEntry
from app.domain.enums import CallOutcome, Language
from app.repositories.sqlite_call_log import SqliteCallLogStore
from tests.support.builders import ENDED_AT, make_entry, make_event


def test_null_cost_round_trips(log_store: SqliteCallLogStore) -> None:
    log_store.add(make_entry(cost_minor_units=None))

    assert log_store.list_all()[0].cost_minor_units is None


def test_languages_round_trip(log_store: SqliteCallLogStore) -> None:
    log_store.add(make_entry(detected_languages=(Language.ES,)))

    assert log_store.list_all()[0].detected_languages == (Language.ES,)


def test_entries_are_listed_in_recorded_order(log_store: SqliteCallLogStore) -> None:
    later = make_entry(call_id="call-later", recorded_at=ENDED_AT + timedelta(minutes=5))
    earlier = make_entry(call_id="call-earlier", recorded_at=ENDED_AT)

    log_store.add(later)
    log_store.add(earlier)

    assert [entry.call_id for entry in log_store.list_all()] == ["call-earlier", "call-later"]


def test_from_event_maps_every_field() -> None:
    event = make_event()

    entry = CallLogEntry.from_event(event)

    assert entry.call_id == event.call_id
    assert entry.duration_seconds == event.duration_seconds
    assert entry.detected_languages == event.detected_languages
    assert entry.outcome is CallOutcome.BOOKED
    assert entry.cost_minor_units == event.cost_minor_units
    assert entry.recorded_at == event.ended_at


def test_empty_store_lists_nothing(log_store: SqliteCallLogStore) -> None:
    assert log_store.list_all() == []
