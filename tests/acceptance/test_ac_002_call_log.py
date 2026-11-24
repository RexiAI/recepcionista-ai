"""Acceptance tests for AC-002-26 to AC-002-29 — backend outcome on the call log."""

from __future__ import annotations

import pytest

from app.adapters.sms.in_memory import InMemorySmsGateway
from app.domain.call_log import CallLogEntry
from app.domain.enums import CallOutcome
from app.repositories.sqlite_call_log import SqliteCallLogStore
from app.services.end_of_call import EndOfCallHandler
from tests.support.builders import make_entry, make_event, make_not_booked_result, make_result

OWNER_PHONE = "+13055550199"


def handler(store: SqliteCallLogStore) -> EndOfCallHandler:
    return EndOfCallHandler(logs=store, sms=InMemorySmsGateway(), owner_phone=OWNER_PHONE)


def test_ac_002_26_backend_not_booked_recorded_despite_vendor_booked(
    log_store: SqliteCallLogStore,
) -> None:
    """AC-002-26: backend NOT_BOOKED is recorded though the vendor says BOOKED."""
    event = make_event(call_id="c1", outcome=CallOutcome.BOOKED)

    handler(log_store).handle(event, make_not_booked_result())
    entry = log_store.list_all()[0]

    assert entry.backend_outcome is CallOutcome.NOT_BOOKED
    assert entry.outcome is CallOutcome.BOOKED


def test_ac_002_27_backend_booked_recorded(log_store: SqliteCallLogStore) -> None:
    """AC-002-27: backend BOOKED recorded."""
    handler(log_store).handle(make_event(call_id="c2"), make_result())

    assert log_store.list_all()[0].backend_outcome is CallOutcome.BOOKED


def test_ac_002_28_no_backend_outcome_is_recorded_as_none() -> None:
    """AC-002-28: with no /outcome call the logged backend outcome is None."""
    entry = CallLogEntry.from_event(make_event(call_id="c3"))

    assert entry.backend_outcome is None


@pytest.mark.parametrize(
    "backend", [CallOutcome.BOOKED, CallOutcome.NOT_BOOKED, None], ids=["booked", "not", "none"]
)
def test_ac_002_29_sqlite_round_trip_preserves_backend_outcome(
    log_store: SqliteCallLogStore, backend: CallOutcome | None
) -> None:
    """AC-002-29: SQLite round-trip preserves backend outcome."""
    log_store.add(make_entry(call_id="rt", backend_outcome=backend))

    assert log_store.list_all()[0].backend_outcome is backend
