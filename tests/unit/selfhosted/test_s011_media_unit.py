"""Unit tests for spec 011: latency maths, registries, stop detection, end-of-call idempotence."""

from __future__ import annotations

from pathlib import Path

import pytest
from pipecat.audio.vad.vad_analyzer import VADParams

from app.adapters.voice.selfhosted.media_session import _is_stop
from app.adapters.voice.selfhosted.processors import TurnClock
from app.adapters.voice.selfhosted.providers import SttProviderRegistry, TtsProviderRegistry
from app.domain.errors import TenantConfigError
from app.domain.message_catalog import messages_for
from app.repositories.sqlite_call_log import SqliteCallLogStore
from app.repositories.voice_usage import SqliteVoiceUsageStore
from app.services.media_call import CallEnd, EndOfCallPorts
from app.services.voice_session import CallSession
from app.services.voice_usage import VoiceUsageService
from tests.support.media import (
    LOUD_ULAW,
    SILENT_ULAW,
    FakeStt,
    FakeTts,
    LoudVad,
    disclosure_done,
    media_app,
    open_call,
    reply,
)
from tests.support.selfhosted import FakeClock, ShRig, sh_app, sh_config


def test_s011_stage_ms_splits_the_turn() -> None:
    clock = TurnClock(speech_end=0.0, final_transcript=0.2, reply_text=0.7)
    assert clock.stage_ms(0.9) == {"stt_ms": 200, "llm_ms": 500, "tts_ms": 200}


def test_s011_stage_ms_without_speech_end_counts_stt_as_zero() -> None:
    clock = TurnClock(final_transcript=1.0, reply_text=1.5)
    assert clock.stage_ms(1.5) == {"stt_ms": 0, "llm_ms": 500, "tts_ms": 0}


@pytest.mark.parametrize("missing", ["final_transcript", "reply_text"])
def test_s011_stage_ms_is_none_while_the_turn_is_incomplete(missing: str) -> None:
    clock = TurnClock(speech_end=0.0, final_transcript=0.2, reply_text=0.7)
    setattr(clock, missing, None)
    assert clock.stage_ms(0.9) is None


def test_s011_registry_rejects_a_duplicate_name() -> None:
    registry = SttProviderRegistry()
    registry.register("a", lambda block, key: FakeStt())
    with pytest.raises(ValueError, match="already registered"):
        registry.register("a", lambda block, key: FakeStt())
    assert registry.names() == frozenset({"a"})


def test_s011_registry_names_the_env_var_when_unset(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    registry = TtsProviderRegistry()
    registry.register("google", lambda block, key: FakeStt())
    with sh_app(tmp_path) as rig:
        monkeypatch.delenv("S010_TTS_CREDENTIALS")
        with pytest.raises(TenantConfigError, match="S010_TTS_CREDENTIALS"):
            registry.build(rig.tenant.config)


def test_s011_registry_rejects_an_unregistered_provider(tmp_path: Path) -> None:
    with sh_app(tmp_path) as rig, pytest.raises(TenantConfigError, match="not registered"):
        SttProviderRegistry().build(rig.tenant.config)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('{"event": "stop"}', True),
        ('{"event": "media", "media": {"payload": "stop"}}', False),
        ("not json but stop", False),
        ('["stop"]', False),
        (None, False),
    ],
)
def test_s011_is_stop_only_for_the_stop_event(text: str | None, expected: bool) -> None:
    assert _is_stop(text) is expected


def end_ports(rig: ShRig) -> EndOfCallPorts:
    return EndOfCallPorts(
        rig.sessions,
        SqliteCallLogStore(rig.session),
        VoiceUsageService(SqliteVoiceUsageStore(rig.session)),
        FakeClock(),
        lambda: rig.now,
    )


def test_s011_call_end_runs_once_and_ignores_unsupported_languages(tmp_path: Path) -> None:
    with sh_app(tmp_path) as rig:
        ports = end_ports(rig)
        session = CallSession("CA7", sh_config(), rig.calendar, None, ports.clock)
        end = CallEnd(rig.tenant, session, "CA7", 0.0, ports)
        first, second = end.run(("fr-FR",)), end.run(("es-ES",))
        entries = SqliteCallLogStore(rig.session).list_all()

    assert (first, second) == (True, False)
    assert [e.call_id for e in entries] == ["CA7"]


def test_s011_model_failure_is_spoken_as_generic_error_and_call_continues(tmp_path: Path) -> None:
    with media_app(tmp_path, replies=[]) as rig, open_call(rig) as wire:
        assert wire.wait_for(lambda: disclosure_done(rig))
        rig.stt.say("quiero cita")
        assert wire.wait_for(lambda: len(rig.tts.calls) >= 2)
        assert wire.close_code is None
    assert rig.tts.calls[1][0] == messages_for("es-ES").generic_error


def test_s011_loud_audio_through_the_vad_processor_interrupts_the_bot(tmp_path: Path) -> None:
    vad = LoudVad(sample_rate=8000, params=VADParams(start_secs=0.04, stop_secs=0.04))
    tts = FakeTts(chunks=400, chunk_delay=0.02)
    with media_app(tmp_path, tts=tts, vad=vad, replies=[reply("Hola.")]) as rig:
        tts.chunks, tts.chunk_delay = 3, 0.0
        with open_call(rig) as wire:
            assert wire.wait_for(lambda: disclosure_done(rig))
            tts.chunks, tts.chunk_delay = 400, 0.02
            rig.stt.say("hola")
            assert wire.wait_for(lambda: tts.bot_started >= 2)
            for _ in range(5):
                wire.send_audio(SILENT_ULAW)
            for _ in range(45):  # the VAD needs ~0.5 s of loud audio before it calls it speech
                wire.send_audio(LOUD_ULAW)
            assert wire.wait_for(lambda: wire.count("clear") >= 1)
