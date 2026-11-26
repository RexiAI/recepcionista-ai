"""Acceptance tests for spec 007 AC-010-02, -03, -06, -07 and the 24 h purge cadence."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.domain.conversation import Conversation, ConversationState, MessageDirection
from app.services.retention import PURGE_INTERVAL_SECONDS, RetentionService, purge_loop
from tests.support.whatsapp import CALLER, wa_app, wa_rig

DAYS = 90


def log_at(rig, age: timedelta, text: str) -> None:  # type: ignore[no-untyped-def]
    rig.conversations.log_message(
        "t1", CALLER, MessageDirection.CUSTOMER, text, rig.now - age, text
    )


def texts(rig) -> list[str]:  # type: ignore[no-untyped-def]
    return [m.text for m in rig.conversations.messages("t1", CALLER)]


def test_ac_010_02_entry_older_than_retention_is_purged(tmp_path: Path) -> None:
    with wa_rig(tmp_path) as rig:
        log_at(rig, timedelta(days=DAYS, seconds=1), "old")

        removed = RetentionService(rig.conversations, DAYS, rig.clock).purge()

        assert removed == 1 and texts(rig) == []


def test_ac_010_03_entry_at_the_boundary_is_kept(tmp_path: Path) -> None:
    with wa_rig(tmp_path) as rig:
        log_at(rig, timedelta(days=DAYS) - timedelta(seconds=1), "recent")
        log_at(rig, timedelta(days=DAYS), "exact")

        RetentionService(rig.conversations, DAYS, rig.clock).purge()

        assert texts(rig) == ["exact", "recent"]


def test_ac_010_06_purge_does_not_change_conversation_state(tmp_path: Path) -> None:
    with wa_rig(tmp_path) as rig:
        rig.conversations.save(
            Conversation("t1", CALLER, ConversationState.HANDED_OFF, rig.now, rig.now)
        )
        log_at(rig, timedelta(days=200), "ancient")

        RetentionService(rig.conversations, DAYS, rig.clock).purge()

        assert texts(rig) == []
        assert rig.conversations.get("t1", CALLER).state is ConversationState.HANDED_OFF


def test_ac_010_07_purge_runs_at_startup(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        log_at(rig.wa, timedelta(days=100), "old")
        log_at(rig.wa, timedelta(days=1), "fresh")
        assert texts(rig.wa) == ["old", "fresh"]

        with TestClient(rig.client.app):
            assert texts(rig.wa) == ["fresh"]


def test_purge_repeats_every_24_hours() -> None:
    runs: list[int] = []
    sleeps: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        if len(sleeps) == 3:
            raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(purge_loop(lambda: runs.append(1), PURGE_INTERVAL_SECONDS, fake_sleep))

    assert PURGE_INTERVAL_SECONDS == 24 * 3600
    assert sleeps == [PURGE_INTERVAL_SECONDS] * 3 and len(runs) == 2
