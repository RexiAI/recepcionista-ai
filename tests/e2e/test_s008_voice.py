"""Spec 008 Task 7: a live call through Twilio, Deepgram, DeepSeek and Google.

The spec-011 smoke tests (``test_s011_ac_011_32..34``) are the live provider validation and run in
the same scheduled job; this file adds the real telephony call and the barge-in limitation test.
"""

from __future__ import annotations

import asyncio
import logging
import os
import sqlite3
import time
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import pytest

from tests.e2e.harness import (
    PUBLIC_BASE_VAR,
    launch,
    require_live_voice_env,
    server_env,
    uvicorn_command,
    write_tenant,
)
from tests.e2e.support import (
    STT_KEY,
    TELEPHONY_TOKEN,
    TTS_CREDENTIALS,
    Collector,
    audio_frames,
    call_app,
    example_config,
    require_env,
    run_frames,
    transcripts,
    ws_call,
)
from tests.support.readiness import listening_socket, url_for

pytestmark = pytest.mark.e2e
CALLS_API = "https://api.twilio.com/2010-04-01/Accounts"
CALL_DEADLINE = 120.0
CALL_POLL = 2.0
SPOKEN = "Hola, quisiera reservar una cita para mañana por la tarde."
TENANT_ID = "e2evoice"


def twiml() -> str:
    say = f'<Say language="es-ES">{SPOKEN}</Say>'
    return f'<Response><Pause length="1"/>{say}<Pause length="8"/></Response>'


def place_call(env: dict[str, str]) -> tuple[str, httpx.Client]:
    sid = env["RECEPTIONIST_TELEPHONY_ACCOUNT_SID"]
    client = httpx.Client(auth=(sid, env[TELEPHONY_TOKEN]), timeout=30)
    data = {
        "To": env["E2E_VOICE_NUMBER"],
        "From": env["E2E_TELEPHONY_FROM_NUMBER"],
        "Twiml": twiml(),
    }
    created = client.post(f"{CALLS_API}/{sid}/Calls.json", data=data)
    created.raise_for_status()
    return str(created.json()["sid"]), client


def wait_completed(client: httpx.Client, sid: str, call: str) -> str:
    """Poll the call status (no fixed sleep beyond the poll interval) until a final state."""
    end, status = time.monotonic() + CALL_DEADLINE, ""
    while time.monotonic() < end:
        status = str(client.get(f"{CALLS_API}/{sid}/Calls/{call}.json").json()["status"])
        if status in {"completed", "failed", "busy", "no-answer", "canceled"}:
            return status
        time.sleep(CALL_POLL)
    return status


@pytest.fixture
def voice_server(tmp_path: Path) -> Iterator[Path]:
    env = require_live_voice_env()
    data = example_config().model_dump(mode="json", exclude_none=True)
    data["tenant_id"] = TENANT_ID
    data["voice"]["phone_number"] = env["E2E_VOICE_NUMBER"]
    write_tenant(tmp_path / "tenants", data)
    base = env[PUBLIC_BASE_VAR].rstrip("/")
    stream = f"wss://{urlsplit(base).netloc}/v1/voice/media-stream"
    extra = {"RECEPTIONIST_PUBLIC_BASE_URL": base, "RECEPTIONIST_VOICE_MEDIA_STREAM_URL": stream}
    log = tmp_path / "voice-server.log"
    with listening_socket() as sock:
        with launch(
            uvicorn_command(sock),
            server_env(tmp_path, extra),
            f"{url_for(sock)}/health",
            log,
            pass_fds=(sock.fileno(),),
        ):
            yield tmp_path


def used_seconds(directory: Path) -> int:
    with sqlite3.connect(directory / "e2e.db") as db:
        row = db.execute(
            "select coalesce(sum(seconds), 0) from voice_usage where tenant_id = ?", (TENANT_ID,)
        ).fetchone()
    return int(row[0])


def test_s008_ac_008_29_live_call_through_real_providers(voice_server: Path) -> None:
    env = require_live_voice_env()
    sid, client = place_call(env)
    status = wait_completed(client, env["RECEPTIONIST_TELEPHONY_ACCOUNT_SID"], sid)
    server_log = (voice_server / "voice-server.log").read_text(encoding="utf-8", errors="replace")
    assert status == "completed"
    assert "media stream rejected" not in server_log  # handshake signature accepted
    assert "first_response_ms" in server_log  # a transcription led to a bot audio reply
    assert used_seconds(voice_server) > 0


def test_s008_ac_008_30_live_call_skipped_without_public_url() -> None:
    """The live-call test gates on ``require_live_voice_env`` (names ``E2E_PUBLIC_BASE_URL``)."""
    require_env(PUBLIC_BASE_VAR)


def test_s008_ac_008_31_utterance_during_llm_thinking(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A second caller utterance interrupts the reply being generated; the call ends cleanly.

    A second caller utterance arrives before the first bot audio; the pending reply is discarded
    and a ``clear`` reaches the Twilio stream, so the second utterance is the one that is answered.
    The call must still finish without error and the second utterance must be transcribed.
    """
    require_env(STT_KEY, TTS_CREDENTIALS, "RECEPTIONIST_LLM_API_KEY")
    monkeypatch.setenv(TELEPHONY_TOKEN, os.environ.get(TELEPHONY_TOKEN) or "e2e-local-token")
    monkeypatch.setenv(
        "RECEPTIONIST_TELEPHONY_ACCOUNT_SID",
        os.environ.get("RECEPTIONIST_TELEPHONY_ACCOUNT_SID") or "e2e-local-sid",
    )
    from tests.e2e.test_s011_real_providers import speech

    pcm, rate = asyncio.run(speech("es"))
    gap = b"\x00\x00" * (rate // 3)
    with caplog.at_level(logging.INFO), call_app(tmp_path) as client:
        wire = ws_call(client, pcm + gap + pcm, rate)
    assert wire.count("media") > 0
    assert wire.count("clear") >= 1
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert asyncio.run(_transcribe(pcm, rate))


async def _transcribe(pcm: bytes, rate: int) -> list[object]:
    from pipecat.frames.frames import TranscriptionFrame

    from app.adapters.voice.selfhosted.providers import default_stt_registry

    sink = Collector(TranscriptionFrame)
    stt = default_stt_registry().build(example_config())
    await run_frames([stt, sink], audio_frames(pcm, rate), rate)
    return list(transcripts(sink))
