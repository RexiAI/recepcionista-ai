"""Spec 011 Task 2: media-stream WebSocket endpoint and handshake checks (AC-011-04 .. 09)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.repositories.sqlite_call_log import SqliteCallLogStore
from app.repositories.voice_usage import SqliteVoiceUsageStore
from tests.support.media import (
    MediaRig,
    Wire,
    media_app,
    open_call,
    signed_headers,
    start_message,
)
from tests.support.selfhosted import VOICE_NUMBER

PROVIDER_ROLES = {"stt", "tts", "llm"}


def closed_1008(wire: Wire) -> bool:
    return wire.wait_for(lambda: wire.close_code is not None) and wire.close_code == 1008


def test_s011_ac_011_04_valid_handshake_and_start_accepted(tmp_path: Path) -> None:
    with media_app(tmp_path) as rig, open_call(rig) as wire:
        assert wire.wait_for(lambda: set(rig.built) == PROVIDER_ROLES)
        assert wire.wait_for(lambda: wire.count("media") >= 1)
        wire.send({"event": "stop", "streamSid": "MZ1"})
        assert wire.wait_for(lambda: has_call_log(rig, "CA1"))
    assert all(m["streamSid"] == "MZ1" for m in wire.messages if m["event"] == "media")


def has_call_log(rig: MediaRig, call_id: str) -> bool:
    return call_id in [e.call_id for e in SqliteCallLogStore(rig.sh.session).list_all()]


def test_s011_ac_011_05_invalid_signature_rejected_before_side_effects(tmp_path: Path) -> None:
    with media_app(tmp_path) as rig, open_call(rig, headers=signed_headers("wrong")) as wire:
        assert closed_1008(wire)
    assert rig.built == []


def test_s011_ac_011_06_missing_signature_rejected(tmp_path: Path) -> None:
    with media_app(tmp_path) as rig, open_call(rig, headers={}) as wire:
        assert closed_1008(wire)
    assert rig.built == []


def test_s011_ac_011_07_unknown_tenant_rejected(tmp_path: Path) -> None:
    with media_app(tmp_path) as rig, open_call(rig, start=start_message("nope")) as wire:
        assert closed_1008(wire)
    assert rig.built == []


def test_s011_ac_011_08_non_selfhosted_tenant_rejected(tmp_path: Path) -> None:
    voice: dict[str, Any] = {"provider": "in_memory", "phone_number": VOICE_NUMBER}
    with media_app(tmp_path, tenant_id="t2", voice=voice) as rig:
        with open_call(rig, start=start_message("t2")) as wire:
            assert closed_1008(wire)
    assert rig.built == []


async def _instant(_seconds: float) -> None:
    return None


def test_s011_ac_011_09_no_start_within_ten_seconds_closes_and_records_nothing(
    tmp_path: Path,
) -> None:
    with media_app(tmp_path, sleep=_instant) as rig:
        with open_call(rig, send_start=False) as wire:
            assert wire.wait_for(lambda: wire.close_code is not None)
        assert SqliteCallLogStore(rig.sh.session).list_all() == []
        assert SqliteVoiceUsageStore(rig.sh.session).used_seconds("t1", "2026-11") == 0
        assert rig.sh.sessions.get("CA1") is None
    assert rig.built == []
