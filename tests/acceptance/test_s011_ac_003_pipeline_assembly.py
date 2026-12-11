"""Spec 011 Task 3: pipeline assembly from tenant config (AC-011-10 .. 13, 36 .. 38)."""

from __future__ import annotations

import asyncio
import dataclasses
import logging
import os
from pathlib import Path
from typing import Any

import pytest
import yaml
from pipecat.serializers.twilio import TwilioFrameSerializer
from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.google.tts import GoogleTTSService

from app.adapters.voice.selfhosted import providers
from app.adapters.voice.selfhosted.llm import default_llm_registry
from app.adapters.voice.selfhosted.media_pipeline import (
    CallContext,
    MediaDeps,
    build_call_services,
    default_media_deps,
)
from app.adapters.voice.selfhosted.providers import SttProviderRegistry, TtsProviderRegistry
from app.core.tenant_loader import load_tenants
from app.domain.errors import TenantConfigError
from app.domain.events import Slot
from app.domain.llm import LlmReply, ToolCall
from app.domain.result import Ok
from tests.support.dates import future_day
from tests.support.media import FakeStt, FakeTts, NullVad, media_app, open_call
from tests.support.selfhosted import (
    FakeClock,
    secret_env,
    sh_app,
    sh_data,
    slot_fixture,
)


def real_deps() -> MediaDeps:
    return dataclasses.replace(
        default_media_deps(), vad=lambda: NullVad(sample_rate=8000), clock=FakeClock()
    )


class RecordingDeepgram(DeepgramSTTService):
    captured: dict[str, Any] = {}

    def __init__(self, **kwargs: Any) -> None:
        RecordingDeepgram.captured = kwargs
        super().__init__(**kwargs)


class RecordingGoogle(GoogleTTSService):
    captured: dict[str, Any] = {}

    def __init__(self, **kwargs: Any) -> None:
        RecordingGoogle.captured = kwargs  # no super(): Google rejects a fake credential offline


def test_s011_ac_011_10_providers_configured_from_tenant_settings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(providers, "DeepgramSTTService", RecordingDeepgram)
    monkeypatch.setattr(providers, "GoogleTTSService", RecordingGoogle)
    with sh_app(tmp_path) as rig:
        services = build_call_services(CallContext(rig.tenant, "CA1", "MZ1"), real_deps())

    assert isinstance(services.stt, RecordingDeepgram)
    assert RecordingDeepgram.captured["settings"].model == "nova-3"
    assert RecordingDeepgram.captured["settings"].language == "multi"
    assert services.llm.build_request([])["thinking"] == {"type": "disabled"}
    assert isinstance(services.tts, RecordingGoogle)
    assert isinstance(services.serializer, TwilioFrameSerializer)
    assert services.serializer._params.audio_in_sample_rate == 8000  # noqa: SLF001
    assert services.serializer._params.audio_out_sample_rate == 8000  # noqa: SLF001
    assert services.serializer._params.auto_hang_up is False  # noqa: SLF001


def test_s011_ac_011_10b_real_deepgram_service_builds_offline(tmp_path: Path) -> None:
    with sh_app(tmp_path) as rig:
        services = build_call_services(CallContext(rig.tenant, "CA1", "MZ1"), real_deps_google())
    assert isinstance(services.stt, DeepgramSTTService)


def real_deps_google() -> MediaDeps:
    """Real Deepgram, a recording Google (a fake credential cannot build the real client)."""
    registry = TtsProviderRegistry()
    registry.register("google", lambda block, creds: FakeTts())
    return dataclasses.replace(real_deps(), tts=registry)


def test_s011_ac_011_11_secrets_read_from_named_env_vars(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(providers, "DeepgramSTTService", RecordingDeepgram)
    monkeypatch.setattr(providers, "GoogleTTSService", RecordingGoogle)
    with sh_app(tmp_path) as rig:
        build_call_services(CallContext(rig.tenant, "CA1", "MZ1"), real_deps())

    assert RecordingDeepgram.captured["api_key"] == "deepgram-secret-value"
    assert RecordingGoogle.captured["credentials"] == "google-secret-value"


def test_s011_ac_011_12_missing_secret_env_closes_the_call(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    with caplog.at_level(logging.INFO), media_app(tmp_path) as rig:
        monkeypatch.delenv("S010_STT_API_KEY")
        with open_call(rig) as wire:
            assert wire.wait_for(lambda: wire.close_code is not None)
        secrets = [v for k, v in os.environ.items() if k.startswith("S010_")]

    assert wire.close_code == 1008
    assert rig.built == []
    errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert any("S010_STT_API_KEY" in r.getMessage() for r in errors)
    text = "\n".join(r.getMessage() for r in caplog.records)
    assert not [s for s in secrets if s in text]


FIND = ToolCall(
    "t1", "find_slots", f'{{"date_from": "{future_day(1)}", "date_to": "{future_day(2)}"}}'
)


def test_s011_ac_011_13_tools_are_the_spec_010_booking_tools(tmp_path: Path) -> None:
    replies = [Ok(LlmReply("", (FIND,))), Ok(LlmReply("Tengo un hueco.", ()))]
    with media_app(tmp_path, replies=replies) as rig, open_call(rig) as wire:
        slot: Slot = slot_fixture(1, 9)
        rig.sh.calendar.slots = [slot]
        assert wire.wait_for(lambda: rig.tts.bot_stopped >= 1)
        rig.stt.say("quiero cita")
        assert wire.wait_for(lambda: len(rig.llm.seen) >= 2)
    tool_messages = [m for m in rig.llm.seen[1] if m["role"] == "tool"]
    assert tool_messages and future_day(1) in tool_messages[0]["content"]


def test_s011_ac_011_36_stt_and_tts_built_through_registries(tmp_path: Path) -> None:
    stt, tts = FakeStt(), FakeTts()
    stt_registry, tts_registry = SttProviderRegistry(), TtsProviderRegistry()
    stt_registry.register("deepgram", lambda block, key: stt)
    tts_registry.register("google", lambda block, key: tts)
    deps = dataclasses.replace(real_deps(), stt=stt_registry, tts=tts_registry)
    with sh_app(tmp_path) as rig:
        services = build_call_services(CallContext(rig.tenant, "CA1", "MZ1"), deps)

    assert services.stt is stt
    assert services.tts is tts
    assert stt_registry.is_registered("deepgram") and not stt_registry.is_registered("x")


def test_s011_ac_011_37_new_vendor_needs_one_registration_only(tmp_path: Path) -> None:
    data = sh_data(tenant_id="t1")
    data["voice"]["selfhosted"]["stt"]["provider"] = "fake-stt"
    data["voice"]["selfhosted"]["tts"]["provider"] = "fake-tts"
    stt, tts = FakeStt(), FakeTts()
    with media_app(
        tmp_path, voice=data["voice"], extra_stt={"fake-stt": stt}, extra_tts={"fake-tts": tts}
    ) as rig:
        with open_call(rig) as wire:
            assert wire.wait_for(lambda: wire.count("media") >= 1)
    assert rig.built.count("stt") == 1 and rig.built.count("tts") == 1
    assert len(tts.calls) >= 1 and rig.tts.calls == []


def write_tenant(tmp_path: Path, **provider: str) -> Path:
    data = sh_data(tenant_id="t1")
    data["voice"]["selfhosted"]["stt"]["provider"] = provider.get("stt", "deepgram")
    data["voice"]["selfhosted"]["tts"]["provider"] = provider.get("tts", "google")
    (tmp_path / "t1.yml").write_text(yaml.safe_dump(data), encoding="utf-8")
    return tmp_path


@pytest.mark.parametrize("role", ["stt", "tts"])
def test_s011_ac_011_38_unregistered_provider_rejected_at_load(tmp_path: Path, role: str) -> None:
    directory = write_tenant(tmp_path, **{role: "nosuch"})
    with secret_env(), pytest.raises(TenantConfigError) as caught:
        load_tenants(directory)
    assert role in str(caught.value) and "nosuch" in str(caught.value)


def test_s011_ac_011_38b_registered_providers_load(tmp_path: Path) -> None:
    with secret_env():
        assert "t1" in load_tenants(write_tenant(tmp_path))


def test_s011_default_registries_know_deepgram_and_google() -> None:
    deps = default_media_deps()
    assert deps.stt.is_registered("deepgram") and deps.tts.is_registered("google")
    assert default_llm_registry().is_registered("deepseek")
    assert asyncio.iscoroutinefunction(deps.sleep)
