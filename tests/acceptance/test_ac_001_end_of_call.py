"""Acceptance tests for AC-001-31, AC-001-32 — end-of-call handler."""

from __future__ import annotations

from typing import Any

from app.adapters.sms.in_memory import InMemorySmsGateway
from app.domain.errors import SmsError, SmsErrorKind
from app.repositories.sqlite_call_log import SqliteCallLogStore
from app.services.end_of_call import EndOfCallHandler
from tests.support.builders import make_event, make_result

OWNER_PHONE = "+13055550199"


def make_handler(
    log_store: SqliteCallLogStore, **sms_kwargs: Any
) -> tuple[EndOfCallHandler, InMemorySmsGateway]:
    sms = InMemorySmsGateway(**sms_kwargs)
    return EndOfCallHandler(logs=log_store, sms=sms, owner_phone=OWNER_PHONE), sms


def test_ac_001_31_end_of_call_persists_the_log_and_sends_one_sms(
    log_store: SqliteCallLogStore,
) -> None:
    """AC-001-31: end of call persists the log and sends one sms."""
    """AC-001-31: end of call persists the log and sends one sms."""
    handler, sms = make_handler(log_store)

    handler.handle(make_event(), make_result())

    assert len(log_store.list_all()) == 1
    assert len(sms.messages) == 1
    assert sms.messages[0][0] == OWNER_PHONE


def test_ac_001_32_sms_failure_does_not_lose_the_log(log_store: SqliteCallLogStore) -> None:
    """AC-001-32: sms failure does not lose the log."""
    handler, sms = make_handler(
        log_store, failure=SmsError(kind=SmsErrorKind.DELIVERY_FAILED, detail="carrier rejected")
    )

    outcome = handler.handle(make_event(), make_result())

    assert len(log_store.list_all()) == 1
    assert outcome.sms_error is not None
    assert outcome.sms_error.kind is SmsErrorKind.DELIVERY_FAILED
    assert sms.messages == []
