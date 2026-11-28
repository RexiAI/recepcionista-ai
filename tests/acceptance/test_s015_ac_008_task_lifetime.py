"""Spec 015 Task 4: turn task lifetime (AC-015-14, AC-015-15)."""

from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Any

import pytest

from app.domain.message_catalog import messages_for
from app.repositories.sqlite_call_log import SqliteCallLogStore
from tests.support.media import WAIT_SECONDS, disclosure_done, media_app, open_call, reply
from tests.support.selfhosted import ScriptedLlm

DESTROYED = "Task was destroyed but it is pending"
NEVER_RETRIEVED = "exception was never retrieved"
GENERIC_ERROR = messages_for("es-ES").generic_error


class FlakyLlm(ScriptedLlm):
    """Raises once, then replays its scripted replies like the plain fake."""

    def __init__(self, replies: list[Any]) -> None:
        super().__init__(replies)
        self._raised = False

    def complete(self, messages: list[dict[str, Any]]) -> Any:
        if self._raised:
            return super().complete(messages)
        self._raised = True
        self.seen.append(list(messages))
        self.started.set()
        raise RuntimeError("model went down")


def entries(rig: Any) -> list[str]:
    return [e.call_id for e in SqliteCallLogStore(rig.sh.session).list_all()]


def noisy(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if DESTROYED in r.getMessage() or NEVER_RETRIEVED in r.getMessage()
    ]


def test_s015_ac_015_14_call_ending_while_generating_ends_cleanly(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    gate = threading.Event()
    llm = ScriptedLlm([reply("Claro.")], gate=gate)
    with caplog.at_level(logging.INFO), media_app(tmp_path, llm=llm) as rig:
        with open_call(rig) as wire:
            assert wire.wait_for(lambda: disclosure_done(rig))
            rig.stt.say("quiero cita")
            assert llm.started.wait(WAIT_SECONDS)
            wire.send({"event": "stop", "streamSid": "MZ1"})
            assert wire.wait_for(lambda: entries(rig) == ["CA1"])
        gate.set()
        time.sleep(0.3)
        assert entries(rig) == ["CA1"]
        assert [text for text, _, _ in rig.tts.calls][1:] == []

    assert noisy(caplog) == []
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]


def test_s015_ac_015_15_raising_turn_does_not_escape_its_task(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    llm = FlakyLlm([reply("Hola.")])
    with caplog.at_level(logging.INFO), media_app(tmp_path, llm=llm) as rig:
        with open_call(rig) as wire:
            assert wire.wait_for(lambda: disclosure_done(rig))
            rig.stt.say("quiero cita")
            assert wire.wait_for(lambda: len(rig.tts.calls) >= 2)
            assert rig.tts.calls[1][0] == GENERIC_ERROR
            rig.stt.say("hola")
            assert wire.wait_for(lambda: len(rig.tts.calls) >= 3)
            assert rig.tts.calls[2][0] == "Hola."
            assert wire.close_code is None

    assert len([r for r in caplog.records if "turn failed" in r.getMessage()]) == 1
    assert noisy(caplog) == []
    assert [r for r in caplog.records if r.name == "asyncio"] == []
