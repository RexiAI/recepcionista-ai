"""Spec 011 Task 6: per-stage and first-response latency (AC-011-23 .. 26)."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from app.repositories.sqlite_call_log import SqliteCallLogStore
from tests.support.media import MediaRig, Wire, disclosure_done, media_app, open_call, reply
from tests.support.selfhosted import SECRET_ENV

SETTLE = 0.05


def timed_turn(rig: MediaRig, wire: Wire, final: float, text: float, audio: float) -> None:
    """One turn on the injected clock: speech end t=0, transcript, reply text, first TTS frame."""
    assert wire.wait_for(lambda: disclosure_done(rig))
    original: Callable[..., Any] = rig.llm.complete

    def complete(messages: Any) -> Any:
        rig.clock.now = text
        return original(messages)

    rig.llm.complete = complete  # type: ignore[method-assign]
    rig.tts.on_first_audio = lambda: setattr(rig.clock, "now", audio)
    rig.clock.now = 0.0
    rig.stt.vad_start()
    rig.stt.vad_stop()
    time.sleep(SETTLE)
    rig.clock.now = final
    rig.stt.say("quiero cita")
    assert wire.wait_for(lambda: rig.tts.bot_stopped >= 2)


def fields_of(caplog: pytest.LogCaptureFixture, key: str) -> list[dict[str, Any]]:
    return [r.fields for r in caplog.records if key in getattr(r, "fields", {})]  # type: ignore[attr-defined]


def end_call(rig: MediaRig, wire: Wire) -> None:
    wire.send({"event": "stop", "streamSid": "MZ1"})
    assert wire.wait_for(lambda: SqliteCallLogStore(rig.sh.session).list_all() != [])


def test_s011_ac_011_23_per_stage_latency_logged(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO), media_app(tmp_path, replies=[reply("¿Qué día?")]) as rig:
        with open_call(rig) as wire:
            timed_turn(rig, wire, final=0.2, text=0.7, audio=0.9)
    [turn] = fields_of(caplog, "stt_ms")
    assert turn == {
        "stt_ms": 200,
        "llm_ms": 500,
        "tts_ms": 200,
        "tenant_id": "t1",
        "call_id": "CA1",
    }


def test_s011_ac_011_24_first_response_reported_at_call_end(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO), media_app(tmp_path, replies=[reply("¿Qué día?")]) as rig:
        with open_call(rig) as wire:
            timed_turn(rig, wire, final=0.2, text=0.7, audio=0.9)
            end_call(rig, wire)
    [first] = fields_of(caplog, "first_response_ms")
    assert first == {"first_response_ms": 900, "tenant_id": "t1", "call_id": "CA1"}


def test_s011_ac_011_25_over_budget_first_response_warns(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO), media_app(tmp_path, replies=[reply("¿Qué día?")]) as rig:
        with open_call(rig) as wire:
            timed_turn(rig, wire, final=0.2, text=1.0, audio=1.6)
            end_call(rig, wire)
    [warning] = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert "t1" in warning.getMessage() and "CA1" in warning.getMessage()
    assert "first_response_ms=1600" in warning.getMessage()


def test_s011_ac_011_26_no_secrets_in_logs(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG), media_app(tmp_path, replies=[reply("Hola.")]) as rig:
        with open_call(rig) as wire:
            timed_turn(rig, wire, final=0.2, text=0.7, audio=0.9)
            end_call(rig, wire)
    assert caplog.records
    text = "\n".join(r.getMessage() + str(getattr(r, "fields", "")) for r in caplog.records)
    assert not [value for value in SECRET_ENV.values() if value in text]
