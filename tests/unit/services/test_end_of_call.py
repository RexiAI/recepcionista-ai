"""Unit tests for the end-of-call handler beyond its acceptance scenarios."""

from __future__ import annotations

from app.adapters.sms.in_memory import InMemorySmsGateway
from app.domain.enums import CallOutcome
from app.repositories.sqlite_call_log import SqliteCallLogStore
from app.services.end_of_call import EndOfCallHandler
from tests.support.builders import make_details, make_event, make_not_booked_result, make_result

OWNER_PHONE = "+13055550199"


def test_log_entry_mirrors_the_event(log_store: SqliteCallLogStore) -> None:
    handler = EndOfCallHandler(logs=log_store, sms=InMemorySmsGateway(), owner_phone=OWNER_PHONE)
    event = make_event(cost_minor_units=None, outcome=CallOutcome.NOT_BOOKED)

    outcome = handler.handle(event, make_not_booked_result())

    assert outcome.entry.call_id == event.call_id
    assert outcome.entry.cost_minor_units is None
    assert outcome.entry.outcome is CallOutcome.NOT_BOOKED
    assert outcome.entry.recorded_at == event.ended_at


def test_sms_body_is_the_composed_owner_summary(log_store: SqliteCallLogStore) -> None:
    sms = InMemorySmsGateway()
    handler = EndOfCallHandler(logs=log_store, sms=sms, owner_phone=OWNER_PHONE)
    details = make_details(name="Dana Ruiz")

    handler.handle(make_event(), make_result(details=details))

    assert "Dana Ruiz" in sms.messages[0][1]


def test_not_booked_call_still_sends_a_summary(log_store: SqliteCallLogStore) -> None:
    sms = InMemorySmsGateway()
    handler = EndOfCallHandler(logs=log_store, sms=sms, owner_phone=OWNER_PHONE)

    handler.handle(make_event(outcome=CallOutcome.NOT_BOOKED), make_not_booked_result())

    assert "NOT BOOKED - call back" in sms.messages[0][1]
