"""Spec 011 Task 8: real-provider smoke tests (AC-011-32 .. 35). Excluded by default (``e2e``).

Credentials come only from the role-based env vars; providers come from the example tenant.
"""

from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path

import pytest
from pipecat.frames.frames import TranscriptionFrame

from app.adapters.voice.selfhosted.providers import default_stt_registry, default_tts_registry
from app.core.tenant_config import TenantConfig
from tests.e2e.support import (
    FIXTURES,
    LLM_KEY,
    PHRASES,
    STT_KEY,
    TELEPHONY_SID,
    TELEPHONY_TOKEN,
    TTS_CREDENTIALS,
    Collector,
    audio_frames,
    call_app,
    example_config,
    example_selfhosted,
    read_wav,
    require_env,
    run_frames,
    synthesize,
    transcripts,
    ws_call,
)

pytestmark = pytest.mark.e2e


def tenant_config() -> TenantConfig:
    return example_config()


async def speech(language: str) -> tuple[bytes, int]:
    """The recorded fixture for ``language``, else one synthesized with the configured TTS."""
    fixture = FIXTURES / f"{language}.wav"
    if fixture.exists():
        return read_wav(fixture)
    require_env(TTS_CREDENTIALS)
    config = tenant_config()
    tts = default_tts_registry().build(config)
    voice = example_selfhosted().tts.voices[language]
    return await synthesize(tts, voice, PHRASES[language]), 16000


@pytest.mark.parametrize("language", ["es", "en"])
def test_s011_ac_011_32_deepgram_transcribes_fixture(language: str) -> None:
    require_env(STT_KEY)

    async def transcribe() -> list[TranscriptionFrame]:
        pcm, rate = await speech(language)
        stt = default_stt_registry().build(tenant_config())
        sink = Collector(TranscriptionFrame)
        await run_frames([stt, sink], audio_frames(pcm, rate), rate)
        return transcripts(sink)

    frames = asyncio.run(transcribe())
    assert frames and frames[0].text.strip()
    assert str(frames[0].language).lower().startswith(language)


@pytest.mark.parametrize("language", ["es", "en"])
def test_s011_ac_011_33_google_tts_speaks_both_voices(language: str) -> None:
    require_env(TTS_CREDENTIALS)
    tts = default_tts_registry().build(tenant_config())
    voice = example_selfhosted().tts.voices[language]
    audio = asyncio.run(synthesize(tts, voice, PHRASES[language]))
    assert len(audio) > 0


def test_s011_ac_011_34_full_turn_with_real_providers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    require_env(STT_KEY, TTS_CREDENTIALS, LLM_KEY)
    # Local stand-ins: the route verifies the handshake signature with the tenant token; no
    # telephony provider is contacted by this test.
    monkeypatch.setenv(TELEPHONY_TOKEN, os.environ.get(TELEPHONY_TOKEN) or "e2e-local-token")
    monkeypatch.setenv(TELEPHONY_SID, os.environ.get(TELEPHONY_SID) or "e2e-local-sid")
    pcm, rate = asyncio.run(speech("es"))
    with caplog.at_level(logging.INFO), call_app(tmp_path) as client:
        wire = ws_call(client, pcm, rate)
    assert wire.count("media") > 0
    assert any("first_response_ms" in r.getMessage() for r in caplog.records)
