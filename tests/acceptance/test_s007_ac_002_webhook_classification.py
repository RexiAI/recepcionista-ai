"""Acceptance tests for spec 007 AC-002-01 .. AC-002-04 through the signed webhook."""

from __future__ import annotations

import logging
from datetime import timedelta
from pathlib import Path

import pytest

from app.domain.conversation import Conversation, ConversationState
from tests.support.whatsapp import (
    CALLER,
    echo_payload,
    post_meta,
    status_payload,
    text_payload,
    wa_app,
)


def test_ac_002_01_unknown_phone_number_id_is_ignored(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with wa_app(tmp_path) as rig, caplog.at_level(logging.WARNING):
        response = post_meta(rig.client, text_payload(phone_number_id="999"))

    assert response.status_code == 200
    assert rig.wa.messaging.messages == []
    assert any("999" in r.getMessage() for r in caplog.records)


def test_ac_002_02_owner_echo_is_not_customer_input(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        response = post_meta(rig.client, echo_payload(customer=CALLER.removeprefix("+")))
        state = rig.wa.conversations.get("t1", CALLER).state

    assert response.status_code == 200
    assert rig.wa.messaging.messages == [] and state is ConversationState.IDLE


def test_ac_002_03_status_updates_produce_no_reply(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        response = post_meta(rig.client, status_payload())

    assert response.status_code == 200 and rig.wa.messaging.messages == []


def test_ac_002_04_duplicate_message_id_produces_one_reply(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        post_meta(rig.client, text_payload(wamid="wamid.X"))
        again = post_meta(rig.client, text_payload(wamid="wamid.X"))

    assert again.status_code == 200
    assert len(rig.wa.messaging.messages) == 1


def test_echo_extends_a_handed_off_conversations_silence(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        old = rig.wa.now - timedelta(hours=5)
        rig.wa.conversations.save(
            Conversation("t1", CALLER, ConversationState.HANDED_OFF, old, old)
        )
        post_meta(rig.client, echo_payload(customer=CALLER.removeprefix("+")))

        assert rig.wa.conversations.get("t1", CALLER).last_activity_at == rig.wa.now
