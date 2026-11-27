"""Spec 011 Task 4: disclosure first, not interruptible (AC-011-14 .. 16)."""

from __future__ import annotations

from pathlib import Path

from app.domain.disclosure import DISCLOSURE_EN, DISCLOSURE_ES
from tests.support.media import FakeTts, disclosure_done, media_app, open_call, reply

ES_VOICE = "es-ES-Neural2-A"
EN_VOICE = "en-US-Neural2-C"


def test_s011_ac_011_14_first_audio_is_disclosure_in_tenant_language(tmp_path: Path) -> None:
    with media_app(tmp_path) as rig, open_call(rig) as wire:
        assert wire.wait_for(lambda: wire.count("media") >= 1)
    assert rig.tts.calls[0] == (DISCLOSURE_ES, ES_VOICE, False)
    assert wire.messages[0]["event"] == "media"


def test_s011_ac_011_15_english_tenant_disclosure(tmp_path: Path) -> None:
    with media_app(tmp_path, locale="en-US") as rig, open_call(rig) as wire:
        assert wire.wait_for(lambda: wire.count("media") >= 1)
    assert rig.tts.calls[0] == (DISCLOSURE_EN, EN_VOICE, False)


def test_s011_ac_011_16_disclosure_is_not_interruptible(tmp_path: Path) -> None:
    with media_app(
        tmp_path, tts=FakeTts(chunks=60, chunk_delay=0.02), replies=[reply("no")]
    ) as rig:
        with open_call(rig) as wire:
            assert wire.wait_for(lambda: rig.tts.bot_started >= 1)
            rig.stt.vad_start()
            rig.stt.say("hola")
            assert wire.wait_for(lambda: False, timeout=0.3) is False
            assert wire.count("clear") == 0 and rig.llm.seen == []
            assert wire.wait_for(lambda: disclosure_done(rig))
    assert wire.count("clear") == 0
    assert wire.count("media") >= 30
    assert rig.llm.seen == [] and len(rig.tts.calls) == 1
