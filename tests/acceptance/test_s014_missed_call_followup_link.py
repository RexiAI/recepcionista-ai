"""Acceptance tests for spec 014 AC-014-16 .. AC-014-18 — the follow-up carries the link."""

from __future__ import annotations

from app.domain.whatsapp import FollowUpOutcome, FollowUpReason
from app.services.followup import MissedCallFollowUpService
from tests.support.whatsapp import WaRig

BOOKING_URL = "https://example.com/book/acme"
CALLER_CA = "+13055550100"
MISSED = FollowUpReason.MISSED_CALL


def service(wa: WaRig) -> MissedCallFollowUpService:
    return MissedCallFollowUpService(wa.store, wa.clock)


def test_ac_014_16_whatsapp_followup_sends_the_link_template(wa: WaRig) -> None:
    wa.retenant(booking_url=BOOKING_URL)

    outcome = service(wa).handle(wa.tenant, "CA1", CALLER_CA, MISSED)

    (sent,) = wa.messaging.messages
    assert sent.kind == "template" and sent.to == CALLER_CA
    assert sent.template_name == "missed_call_v1"
    assert BOOKING_URL in sent.params.values()
    assert sent.buttons == ()
    assert wa.calendar.listed == []
    assert wa.calendar.booked == []
    assert outcome is FollowUpOutcome.SENT


def test_ac_014_17_ai_voice_tenant_with_exhausted_minutes_also_gets_the_link(wa: WaRig) -> None:
    wa.retenant(booking_url=BOOKING_URL)
    wa.with_config(contact_mode="ai_voice")

    outcome = service(wa).handle(
        wa.tenant, "CA2", CALLER_CA, FollowUpReason.VOICE_MINUTES_EXHAUSTED
    )

    (sent,) = wa.messaging.messages
    assert sent.kind == "template" and sent.to == CALLER_CA
    assert BOOKING_URL in sent.params.values()
    assert sent.buttons == ()
    assert wa.calendar.listed == []
    assert wa.calendar.booked == []
    assert outcome is FollowUpOutcome.SENT


def test_ac_014_18_the_monthly_quota_still_applies(wa: WaRig) -> None:
    plan = {
        "id": "es_whatsapp_30",
        "voice_minutes_per_month": 0,
        "whatsapp_followups_per_month": 30,
    }
    wa.retenant(booking_url=BOOKING_URL, plan=plan)
    for index in range(30):
        wa.store.record_followup("t1", f"old{index}", "2026-11", sent=True)

    outcome = service(wa).handle(wa.tenant, "CA9", CALLER_CA, MISSED)

    assert wa.messaging.messages == []
    assert wa.calendar.listed == []
    assert wa.calendar.booked == []
    assert outcome is FollowUpOutcome.QUOTA_EXHAUSTED
