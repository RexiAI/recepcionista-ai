"""Spec 011 Task 7: end of call (AC-011-27 .. 31)."""

from __future__ import annotations

import time
from pathlib import Path

from app.repositories.sqlite_call_log import SqliteCallLogStore
from app.repositories.voice_usage import SqliteVoiceUsageStore
from tests.support.media import (
    FakeStt,
    MediaRig,
    Wire,
    disclosure_done,
    media_app,
    open_call,
    reply,
)

OWNER = "+34612345678"


def entries(rig: MediaRig) -> list[str]:
    return [e.call_id for e in SqliteCallLogStore(rig.sh.session).list_all()]


def used(rig: MediaRig) -> int:
    return SqliteVoiceUsageStore(rig.sh.session).used_seconds("t1", "2026-11")


def stop(wire: Wire) -> None:
    wire.send({"event": "stop", "streamSid": "MZ1"})


def test_s011_ac_011_27_stop_triggers_end_of_call_path(tmp_path: Path) -> None:
    with media_app(tmp_path) as rig:
        with open_call(rig) as wire:
            assert wire.wait_for(lambda: disclosure_done(rig))
            rig.clock.now = 65.4
            stop(wire)
            assert wire.wait_for(lambda: entries(rig) == ["CA1"])
        [entry] = SqliteCallLogStore(rig.sh.session).list_all()
        assert [to for to, _ in rig.sh.sms.messages] == [OWNER]
        assert wire.wait_for(lambda: used(rig) == 65)
    assert entry.call_id == "CA1"


def test_s011_ac_011_28_stop_plus_disconnect_handled_once(tmp_path: Path) -> None:
    with media_app(tmp_path) as rig:
        with open_call(rig) as wire:
            assert wire.wait_for(lambda: disclosure_done(rig))
            stop(wire)
            assert wire.wait_for(lambda: entries(rig) == ["CA1"])
        time.sleep(0.3)
        assert entries(rig) == ["CA1"]
        assert used(rig) == 0 and len(rig.sh.sms.messages) == 1


def test_s011_ac_011_29_disconnect_without_stop_runs_end_of_call_once(tmp_path: Path) -> None:
    with media_app(tmp_path) as rig:
        with open_call(rig) as wire:
            assert wire.wait_for(lambda: disclosure_done(rig))
        assert wire.wait_for(lambda: entries(rig) == ["CA1"])
        time.sleep(0.3)
        assert entries(rig) == ["CA1"] and len(rig.sh.sms.messages) == 1


def test_s011_ac_011_30_provider_failure_mid_call_still_ends_cleanly(tmp_path: Path) -> None:
    with media_app(tmp_path, stt=FakeStt(fail_on_audio=True)) as rig:
        with open_call(rig) as wire:
            assert wire.wait_for(lambda: disclosure_done(rig))
            wire.send_audio()
            time.sleep(0.2)
            stop(wire)
            assert wire.wait_for(lambda: entries(rig) == ["CA1"])
        time.sleep(0.3)
        assert entries(rig) == ["CA1"]


def test_s011_ac_011_31_quota_exhaustion_mid_call_does_not_hang_up(tmp_path: Path) -> None:
    replies = [reply("Uno."), reply("Dos.")]
    with media_app(tmp_path, replies=replies) as rig:
        with open_call(rig) as wire:
            assert wire.wait_for(lambda: disclosure_done(rig))
            SqliteVoiceUsageStore(rig.sh.session).record_call("t1", "2026-11", "OTHER", 90 * 60)
            rig.stt.say("uno")
            rig.stt.say("dos")
            assert wire.wait_for(lambda: len(rig.tts.calls) >= 3)
            assert wire.close_code is None
    assert [c[0] for c in rig.tts.calls[1:]] == ["Uno.", "Dos."]
    assert not [m for m in wire.messages if m["event"] not in {"media", "mark"}]
