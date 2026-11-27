"""Spec 011 Task 5: conversation turns and barge-in (AC-011-17 .. 22)."""

from __future__ import annotations

from pathlib import Path

from app.domain.llm import LlmError, LlmErrorKind
from app.domain.message_catalog import messages_for
from app.domain.result import Err
from tests.support.media import (
    MediaRig,
    Wire,
    disclosure_done,
    last_media_after_clear,
    media_app,
    open_call,
    reply,
)

ES_VOICE = "es-ES-Neural2-A"
EN_VOICE = "en-US-Neural2-C"
QUESTION = "¿Qué día le viene bien?"


def spoken(rig: MediaRig, wire: Wire, utterances: int) -> bool:
    return wire.wait_for(
        lambda: len(rig.tts.calls) >= utterances and rig.tts.bot_stopped >= utterances
    )


def test_s011_ac_011_17_final_transcript_produces_spoken_reply(tmp_path: Path) -> None:
    with media_app(tmp_path, replies=[reply(QUESTION)]) as rig, open_call(rig) as wire:
        assert wire.wait_for(lambda: disclosure_done(rig))
        before = wire.count("media")
        rig.stt.say("quiero cita", "es-ES")
        assert spoken(rig, wire, 2)
    assert rig.tts.calls[1] == (QUESTION, ES_VOICE, True)
    assert wire.count("media") > before
    assert {m["streamSid"] for m in wire.messages if m["event"] == "media"} == {"MZ1"}


def assert_reply_voice(tmp_path: Path, language: str, voice: str) -> None:
    with media_app(tmp_path, replies=[reply("ok")]) as rig, open_call(rig) as wire:
        assert wire.wait_for(lambda: disclosure_done(rig))
        rig.stt.say("hello", language)
        assert spoken(rig, wire, 2)
    assert rig.tts.calls[1][1] == voice


def test_s011_ac_011_18_english_turn_uses_english_voice(tmp_path: Path) -> None:
    assert_reply_voice(tmp_path, "en-US", EN_VOICE)


def test_s011_ac_011_19_unsupported_language_falls_back_to_tenant_locale(tmp_path: Path) -> None:
    assert_reply_voice(tmp_path, "fr-FR", ES_VOICE)


def test_s011_ac_011_20_interim_transcripts_ignored(tmp_path: Path) -> None:
    with media_app(tmp_path, replies=[reply("no")]) as rig, open_call(rig) as wire:
        assert wire.wait_for(lambda: disclosure_done(rig))
        rig.stt.say("quie", final=False)
        assert wire.wait_for(lambda: False, timeout=0.3) is False
    assert rig.llm.seen == [] and len(rig.tts.calls) == 1


def test_s011_ac_011_21_barge_in_stops_bot_audio_and_clears(tmp_path: Path) -> None:
    with media_app(tmp_path, replies=[reply(QUESTION), reply("Perfecto.")]) as rig:
        with open_call(rig) as wire:
            assert wire.wait_for(lambda: disclosure_done(rig))
            rig.tts.chunks, rig.tts.chunk_delay = 400, 0.02
            rig.stt.say("quiero cita")
            assert wire.wait_for(lambda: rig.tts.bot_started >= 2)
            rig.stt.vad_start()
            assert wire.wait_for(lambda: wire.count("clear") >= 1)
            assert wire.wait_for(lambda: False, timeout=0.3) is False
            assert last_media_after_clear(wire) == 0
            cleared = next(m for m in wire.messages if m["event"] == "clear")
            rig.tts.chunks, rig.tts.chunk_delay = 3, 0.0
            rig.stt.say("el martes")
            assert wire.wait_for(lambda: len(rig.tts.calls) >= 3)
    assert cleared == {"event": "clear", "streamSid": "MZ1"}
    assert rig.tts.calls[2][0] == "Perfecto."


def test_s011_ac_011_22_llm_failure_is_spoken_as_generic_error(tmp_path: Path) -> None:
    failure = Err(LlmError(LlmErrorKind.UNAVAILABLE, "ConnectError"))
    with media_app(tmp_path, replies=[failure]) as rig, open_call(rig) as wire:
        assert wire.wait_for(lambda: disclosure_done(rig))
        rig.stt.say("quiero cita")
        assert spoken(rig, wire, 2)
        assert wire.close_code is None
    assert rig.tts.calls[1][0] == messages_for("es-ES").generic_error
