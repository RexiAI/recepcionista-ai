"""Unit tests for the conversation state, message log, onboarding record and retention purge."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.domain.conversation import Conversation, ConversationState, MessageDirection
from app.domain.handoff import OnboardingResult
from tests.support.whatsapp import CALLER, NOW, wa_rig

PHONE = CALLER


def test_unknown_conversation_is_idle(tmp_path: Path) -> None:
    with wa_rig(tmp_path) as rig:
        conv = rig.conversations.get("t1", PHONE)

    assert conv.state is ConversationState.IDLE
    assert conv.handed_off_at is None and conv.last_activity_at is None


def test_save_roundtrips_and_is_tenant_scoped(tmp_path: Path) -> None:
    with wa_rig(tmp_path) as rig:
        saved = Conversation("t1", PHONE, ConversationState.HANDED_OFF, NOW, NOW)
        rig.conversations.save(saved)
        rig.conversations.save(
            Conversation("t1", PHONE, ConversationState.AWAITING_CHOICE, None, NOW)
        )

        assert rig.conversations.get("t1", PHONE).state is ConversationState.AWAITING_CHOICE
        assert rig.conversations.get("t2", PHONE).state is ConversationState.IDLE


def test_handed_off_lists_newest_activity_first_for_one_tenant(tmp_path: Path) -> None:
    with wa_rig(tmp_path) as rig:
        for tenant, phone, hours in [("t1", "+1", 5), ("t1", "+2", 1), ("t2", "+3", 0)]:
            at = NOW - timedelta(hours=hours)
            rig.conversations.save(
                Conversation(tenant, phone, ConversationState.HANDED_OFF, at, at)
            )
        rig.conversations.save(Conversation("t1", "+4", ConversationState.IDLE, None, NOW))

        listed = rig.conversations.handed_off("t1")

    assert [c.phone for c in listed] == ["+2", "+1"]


def test_record_activity_only_touches_existing_conversations(tmp_path: Path) -> None:
    with wa_rig(tmp_path) as rig:
        rig.conversations.record_activity("t1", PHONE, NOW)
        assert rig.conversations.get("t1", PHONE).last_activity_at is None
        rig.conversations.save(Conversation("t1", PHONE, ConversationState.HANDED_OFF, NOW, NOW))
        later = NOW + timedelta(hours=2)
        rig.conversations.record_activity("t1", PHONE, later)

        assert rig.conversations.get("t1", PHONE).last_activity_at == later


def test_messages_come_back_in_timestamp_order_with_direction(tmp_path: Path) -> None:
    with wa_rig(tmp_path) as rig:
        log = rig.conversations
        log.log_message(
            "t1", PHONE, MessageDirection.OWNER_REPLY, "c", NOW + timedelta(hours=2), ""
        )
        log.log_message("t1", PHONE, MessageDirection.CUSTOMER, "a", NOW, "w1")
        log.log_message(
            "t1", PHONE, MessageDirection.OWNER_ECHO, "b", NOW + timedelta(hours=1), "e"
        )
        log.log_message("t2", PHONE, MessageDirection.CUSTOMER, "other", NOW, "w9")

        got = log.messages("t1", PHONE)

    assert [(m.text, m.direction) for m in got] == [
        ("a", MessageDirection.CUSTOMER),
        ("b", MessageDirection.OWNER_ECHO),
        ("c", MessageDirection.OWNER_REPLY),
    ]


def test_purge_deletes_only_entries_older_than_cutoff(tmp_path: Path) -> None:
    cutoff = NOW - timedelta(days=90)
    with wa_rig(tmp_path) as rig:
        log = rig.conversations
        log.log_message(
            "t1", PHONE, MessageDirection.CUSTOMER, "old", cutoff - timedelta(seconds=1), "1"
        )
        log.log_message("t1", PHONE, MessageDirection.CUSTOMER, "edge", cutoff, "2")
        log.log_message(
            "t1", PHONE, MessageDirection.CUSTOMER, "new", cutoff + timedelta(seconds=1), "3"
        )

        removed = log.purge_before(cutoff)

        assert removed == 1
        assert [m.text for m in log.messages("t1", PHONE)] == ["edge", "new"]


def test_timestamps_roundtrip_with_microseconds_and_zone(tmp_path: Path) -> None:
    moment = datetime(2026, 11, 30, 9, 0, 0, 123456, tzinfo=timezone(timedelta(hours=1)))
    with wa_rig(tmp_path) as rig:
        rig.conversations.log_message("t1", PHONE, MessageDirection.CUSTOMER, "x", moment, "w")

        (got,) = rig.conversations.messages("t1", PHONE)

    assert got.timestamp == moment and got.timestamp.utcoffset() == timedelta(0)


def test_onboarding_record_keeps_latest_per_tenant(tmp_path: Path) -> None:
    with wa_rig(tmp_path) as rig:
        assert rig.conversations.get_onboarding("t1") is None
        rig.conversations.record_onboarding("t1", OnboardingResult(False, "3441042"), NOW)
        rig.conversations.record_onboarding("t1", OnboardingResult(True), NOW + timedelta(hours=1))
        rig.conversations.record_onboarding("t2", OnboardingResult(False, "1"), NOW)

        got = rig.conversations.get_onboarding("t1")

    assert got is not None and got.result == OnboardingResult(True)
    assert got.recorded_at == NOW + timedelta(hours=1)
