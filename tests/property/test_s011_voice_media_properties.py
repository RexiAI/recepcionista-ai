"""Property tests for spec 011: provider registries, latency report, end-of-call, handshake."""

from __future__ import annotations

import itertools
import tempfile
from pathlib import Path

from hypothesis import HealthCheck, assume, given, settings
from hypothesis import strategies as st
from pipecat.processors.frame_processor import FrameProcessor

from app.adapters.voice.selfhosted.processors import TurnClock
from app.adapters.voice.selfhosted.providers import SttProviderRegistry, TtsProviderRegistry
from app.core.tenant_config import TenantConfig
from app.domain.errors import TenantConfigError
from app.repositories.sqlite_call_log import SqliteCallLogStore
from app.repositories.voice_usage import SqliteVoiceUsageStore
from app.services.media_call import CallEnd, EndOfCallPorts
from app.services.voice_session import CallSession
from app.services.voice_usage import VoiceUsageService
from tests.support.media import media_app, open_call, signed_headers
from tests.support.selfhosted import (
    FakeClock,
    clone,
    secret_env,
    sh_app,
    sh_config,
    sh_data,
)

NAMES = st.from_regex(r"[a-z][a-z0-9_]{0,10}", fullmatch=True)
ROLES = st.sampled_from([("stt", SttProviderRegistry), ("tts", TtsProviderRegistry)])
NO_FIXTURE_CHECK = [HealthCheck.function_scoped_fixture]


def _config_with_provider(role: str, name: str) -> TenantConfig:
    data = clone(sh_data())
    data["voice"]["selfhosted"][role]["provider"] = name
    return TenantConfig.model_validate(data)


@settings(max_examples=40, deadline=None)
@given(role=ROLES, registered=st.sets(NAMES, min_size=1, max_size=4), probe=NAMES)
def test_s011_registry_resolves_exactly_the_registered_names(
    role: tuple[str, type[SttProviderRegistry]], registered: set[str], probe: str
) -> None:
    role_name, registry_type = role
    registry = registry_type()
    sentinel = FrameProcessor()
    for name in registered:
        registry.register(name, lambda block, secret: sentinel)
    assert registry.names() == frozenset(registered)
    with secret_env():
        outcome = _build(registry, role_name, probe)
    assert (outcome is sentinel) == (probe in registered)
    assert registry.is_registered(probe) == (probe in registered)


def _build(registry: SttProviderRegistry, role: str, name: str) -> object:
    try:
        return registry.build(_config_with_provider(role, name))
    except TenantConfigError as exc:
        assert "not registered" in str(exc)
        return None


SECONDS = st.floats(min_value=0.0, max_value=600.0, allow_nan=False)


@settings(max_examples=100, deadline=None)
@given(
    start=SECONDS,
    gaps=st.lists(
        st.floats(min_value=0.0, max_value=30.0, allow_nan=False), min_size=3, max_size=3
    ),
    with_speech_end=st.booleans(),
)
def test_s011_latency_report_is_never_negative_and_sums_per_stage(
    start: float, gaps: list[float], with_speech_end: bool
) -> None:
    final = start + gaps[0]
    reply = final + gaps[1]
    first_audio = reply + gaps[2]
    clock = TurnClock(
        speech_end=start if with_speech_end else None,
        final_transcript=final,
        reply_text=reply,
    )
    stages = clock.stage_ms(first_audio)
    assert stages is not None
    assert all(value >= 0 for value in stages.values())
    begin = start if with_speech_end else final
    assert abs(sum(stages.values()) - (first_audio - begin) * 1000) <= 2


@settings(max_examples=25, deadline=None, suppress_health_check=NO_FIXTURE_CHECK)
@given(events=st.lists(st.sampled_from(["stop", "disconnect"]), min_size=1, max_size=8))
def test_s011_end_of_call_runs_exactly_once_for_any_event_interleaving(
    events: list[str],
) -> None:
    call_id = f"CA-prop-{next(_CALLS)}"
    with tempfile.TemporaryDirectory() as tmp, sh_app(Path(tmp)) as rig:
        ports = EndOfCallPorts(
            rig.sessions,
            SqliteCallLogStore(rig.session),
            VoiceUsageService(SqliteVoiceUsageStore(rig.session)),
            FakeClock(),
            lambda: rig.now,
        )
        session = CallSession(call_id, sh_config(), rig.calendar, None, ports.clock)
        end = CallEnd(rig.tenant, session, call_id, 0.0, ports)
        outcomes = [end.run(()) for _ in events]
        logged = [e.call_id for e in SqliteCallLogStore(rig.session).list_all()]
    assert outcomes.count(True) == 1
    assert outcomes[0] is True
    assert logged == [call_id]


_CALLS = itertools.count()


SIGNATURES = st.from_regex(r"[A-Za-z0-9+/=]{0,44}", fullmatch=True)


def test_s011_handshake_closes_1008_for_any_tampered_signature(tmp_path: Path) -> None:
    valid = signed_headers()["x-twilio-signature"]
    with media_app(tmp_path) as rig:

        @settings(max_examples=12, deadline=None)
        @given(signature=SIGNATURES)
        def check(signature: str) -> None:
            assume(signature != valid)
            with open_call(rig, headers={"x-twilio-signature": signature}) as wire:
                assert wire.wait_for(lambda: wire.close_code is not None)
                assert wire.close_code == 1008

        check()
    assert rig.built == []
