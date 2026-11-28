"""Spec 015 Task 3: cancelled turns and per-stage latency (AC-015-12, AC-015-13)."""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any

import pytest

from tests.support.media import WAIT_SECONDS, disclosure_done, media_app, open_call, reply
from tests.support.selfhosted import ScriptedLlm

CANCELLED = "turn cancelled"
LATENCY = "turn latency"


def records_with(caplog: pytest.LogCaptureFixture, key: str) -> list[dict[str, Any]]:
    """The ``extra={"fields": ...}`` payload of every record that carries ``key``."""
    payloads = [record.__dict__.get("fields") for record in caplog.records]
    return [p for p in payloads if isinstance(p, dict) and key in p]


def messages_starting(caplog: pytest.LogCaptureFixture, prefix: str) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.getMessage().startswith(prefix)]


def test_s015_ac_015_12_cancelled_turn_logged_as_cancelled(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    gate = threading.Event()
    llm = ScriptedLlm([reply("Claro."), reply("Perfecto.")], gate=gate)
    with caplog.at_level(logging.INFO), media_app(tmp_path, llm=llm) as rig:
        with open_call(rig) as wire:
            assert wire.wait_for(lambda: disclosure_done(rig))
            rig.stt.say("quiero cita")
            assert llm.started.wait(WAIT_SECONDS)
            rig.stt.vad_start()
            assert wire.wait_for(lambda: wire.count("clear") >= 1)
            gate.set()
            rig.stt.say("el martes")
            assert wire.wait_for(lambda: rig.tts.bot_stopped >= 2)

    [cancelled] = messages_starting(caplog, CANCELLED)
    assert cancelled.levelno == logging.INFO
    assert getattr(cancelled, "fields", {}) == {"tenant_id": "t1", "call_id": "CA1"}
    [latency] = records_with(caplog, "stt_ms")
    assert set(latency) == {"stt_ms", "llm_ms", "tts_ms", "tenant_id", "call_id"}


def test_s015_ac_015_13_interrupted_while_speaking_keeps_its_latency(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    replies = [reply("Hola."), reply("Adiós.")]
    with caplog.at_level(logging.INFO), media_app(tmp_path, replies=replies) as rig:
        with open_call(rig) as wire:
            assert wire.wait_for(lambda: disclosure_done(rig))
            rig.tts.chunks, rig.tts.chunk_delay = 400, 0.02
            rig.stt.say("hola")
            assert wire.wait_for(lambda: rig.tts.bot_started >= 2)
            assert len(records_with(caplog, "stt_ms")) == 1
            rig.stt.vad_start()
            assert wire.wait_for(lambda: wire.count("clear") >= 1)

    assert len(records_with(caplog, "stt_ms")) == 1
    assert len(messages_starting(caplog, CANCELLED)) == 1
    assert len(messages_starting(caplog, LATENCY)) == 1
