"""Acceptance tests for spec 006 AC-004-01 .. AC-004-11 — missed-call follow-up service."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

import pytest

from app.adapters.messaging.in_memory import SentMessage
from app.domain.messaging import MessagingError, MessagingErrorCode
from app.domain.ports import MessagingResult
from app.domain.result import Err
from app.domain.whatsapp import FollowUpReason
from app.services.followup import MissedCallFollowUpService
from tests.support.whatsapp import CALLER, OWNER, WaRig

MISSED = FollowUpReason.MISSED_CALL


def service(wa: WaRig) -> MissedCallFollowUpService:
    return MissedCallFollowUpService(wa.store, wa.clock)


def month_count(wa: WaRig, month: str = "2026-11") -> int:
    return wa.store.count_sent("t1", month)


def with_quota(wa: WaRig, quota: int) -> None:
    wa.retenant(
        plan={
            "id": "es_whatsapp_30",
            "voice_minutes_per_month": 0,
            "whatsapp_followups_per_month": quota,
        }
    )


def test_ac_004_01_followup_tenant_gets_template(wa: WaRig) -> None:
    service(wa).handle(wa.tenant, "CA1", CALLER, MISSED)

    (sent,) = wa.messaging.messages
    assert sent.kind == "template" and sent.to == CALLER
    assert sent.template_name == "missed_call_v1"
    assert [b.title for b in sent.buttons] == ["Ver citas"]
    assert month_count(wa) == 1


def test_ac_004_02_ai_voice_plain_missed_call_sends_nothing(wa: WaRig) -> None:
    wa.with_config(contact_mode="ai_voice")

    service(wa).handle(wa.tenant, "CA2", CALLER, MISSED)

    assert wa.messaging.messages == []


def test_ac_004_03_ai_voice_with_exhausted_minutes_sends(wa: WaRig) -> None:
    wa.with_config(contact_mode="ai_voice")

    service(wa).handle(wa.tenant, "CA3", CALLER, FollowUpReason.VOICE_MINUTES_EXHAUSTED)

    assert len(wa.messaging.messages) == 1
    assert month_count(wa) == 1


def test_ac_004_04_same_call_never_followed_up_twice(wa: WaRig) -> None:
    service(wa).handle(wa.tenant, "CA1", CALLER, MISSED)
    service(wa).handle(wa.tenant, "CA1", CALLER, MISSED)

    assert len(wa.messaging.messages) == 1
    assert month_count(wa) == 1


def test_ac_004_05_anonymous_caller(wa: WaRig, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO):
        service(wa).handle(wa.tenant, "CA4", "anonymous", MISSED)

    assert wa.messaging.messages == []
    assert any("CA4" in r.getMessage() for r in caplog.records)


def test_ac_004_06_last_followup_within_quota(wa: WaRig) -> None:
    for i in range(89):
        wa.store.record_followup("t1", f"old{i}", "2026-11", sent=True)

    service(wa).handle(wa.tenant, "CA1", CALLER, MISSED)

    assert len(wa.messaging.messages) == 1
    assert month_count(wa) == 90


def test_ac_004_07_quota_exhausted(wa: WaRig, caplog: pytest.LogCaptureFixture) -> None:
    for i in range(90):
        wa.store.record_followup("t1", f"old{i}", "2026-11", sent=True)

    with caplog.at_level(logging.WARNING):
        service(wa).handle(wa.tenant, "CA5", CALLER, MISSED)

    assert wa.messaging.messages == []
    assert any("t1" in r.getMessage() and "CA5" in r.getMessage() for r in caplog.records)
    assert [to for to, _ in wa.sms.messages] == [OWNER]


def test_ac_004_08_owner_notified_once_per_month(wa: WaRig) -> None:
    with_quota(wa, 0)

    service(wa).handle(wa.tenant, "CA1", CALLER, MISSED)
    service(wa).handle(wa.tenant, "CA2", CALLER, MISSED)

    assert wa.messaging.messages == []
    assert len(wa.sms.messages) == 1


def test_ac_004_09_zero_quota(wa: WaRig) -> None:
    with_quota(wa, 0)

    service(wa).handle(wa.tenant, "CA1", CALLER, MISSED)

    assert wa.messaging.messages == []
    assert len(wa.sms.messages) == 1


def test_ac_004_10_month_boundary_in_tenant_timezone(wa: WaRig) -> None:
    for i in range(90):
        wa.store.record_followup("t1", f"oct{i}", "2026-10", sent=True)
    wa.now = datetime(2026, 10, 31, 23, 30, tzinfo=timezone.utc)

    service(wa).handle(wa.tenant, "CA1", CALLER, MISSED)

    assert len(wa.messaging.messages) == 1
    assert wa.store.count_sent("t1", "2026-11") == 1
    assert wa.store.count_sent("t1", "2026-10") == 90


class FailingMessaging:
    def __init__(self) -> None:
        self.messages: list[SentMessage] = []

    def send_template(self, *args: object, **kwargs: object) -> MessagingResult:
        return Err(MessagingError(MessagingErrorCode.UPSTREAM_UNAVAILABLE))


def test_ac_004_11_failed_send_not_counted(wa: WaRig) -> None:
    ok_gateway = wa.messaging
    wa.with_messaging(FailingMessaging())

    service(wa).handle(wa.tenant, "CA6", CALLER, MISSED)
    wa.with_messaging(ok_gateway)
    service(wa).handle(wa.tenant, "CA6", CALLER, MISSED)

    assert month_count(wa) == 0
    assert ok_gateway.messages == []
