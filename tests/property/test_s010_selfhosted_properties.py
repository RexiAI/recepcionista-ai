"""Property tests: self-hosted voice usage, routing, LLM request and log hygiene (010)."""

from __future__ import annotations

import logging
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from zoneinfo import ZoneInfo

import httpx
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from sqlmodel import Session

from app.adapters.voice.selfhosted.llm import DeepSeekClient, GroqClient
from app.domain.enums import CallOutcome
from app.domain.events import EndOfCallEvent
from app.repositories.voice_usage import SqliteVoiceUsageStore
from app.services.outbound import month_key
from app.services.selfhosted_inbound import SelfHostedInboundRouter
from app.services.voice_usage import VoiceUsageService
from tests.support.builders import make_tenant
from tests.support.db import make_engine
from tests.support.selfhosted import sh_config

DB_SETTINGS = settings(
    max_examples=25, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture]
)
CALL_IDS = st.sampled_from(["c1", "c2", "c3", "c4"])
DURATIONS = st.integers(min_value=0, max_value=7200)
ZONES = st.sampled_from(["Europe/Madrid", "America/New_York", "Asia/Tokyo", "Pacific/Auckland"])


def _event(call_id: str, seconds: int, ended: datetime) -> EndOfCallEvent:
    return EndOfCallEvent(
        call_id=call_id,
        duration_seconds=seconds,
        detected_languages=(),
        outcome=CallOutcome.NOT_BOOKED,
        ended_at=ended,
        called_number="+34900000000",
    )


def _service(db_dir: str) -> tuple[VoiceUsageService, Session, Any]:
    engine = make_engine(f"sqlite:///{Path(db_dir) / 'u.db'}")
    session = Session(engine)
    return VoiceUsageService(SqliteVoiceUsageStore(session)), session, engine


@DB_SETTINGS
@given(calls=st.lists(st.tuples(CALL_IDS, DURATIONS), max_size=12))
def test_s010_usage_never_double_counts_a_call_id_and_sums_exact_seconds(
    calls: list[tuple[str, int]],
) -> None:
    config = make_tenant()
    ended = datetime(2026, 11, 15, 12, 0, tzinfo=timezone.utc)
    with tempfile.TemporaryDirectory() as tmp:
        service, session, engine = _service(tmp)
        first_seen: dict[str, int] = {}
        for call_id, seconds in calls:
            counted = service.record_call(config, _event(call_id, seconds, ended))
            assert counted == (call_id not in first_seen)
            first_seen.setdefault(call_id, seconds)
        assert service.used_seconds(config, ended) == sum(first_seen.values())
        session.close()
        engine.dispose()


@given(
    zone=ZONES,
    local=st.datetimes(min_value=datetime(2026, 1, 1), max_value=datetime(2027, 12, 31)),
    seconds=st.integers(min_value=0, max_value=3600),
)
def test_s010_usage_month_is_the_tenant_timezone_month_of_call_start(
    zone: str, local: datetime, seconds: int
) -> None:
    started = local.replace(tzinfo=ZoneInfo(zone))
    ended = started + timedelta(seconds=seconds)
    store = _RecordingStore()
    service = VoiceUsageService(store)  # type: ignore[arg-type]

    service.record_call(make_tenant(timezone=zone), _event("c", seconds, ended))

    assert store.months == [f"{started.year}-{started.month:02d}"]
    assert store.months == [month_key(started.astimezone(timezone.utc), zone)]


class _RecordingStore:
    def __init__(self) -> None:
        self.months: list[str] = []

    def record_call(self, tenant_id: str, month: str, call_id: str, seconds: int) -> bool:
        self.months.append(month)
        return True


class _FixedUsage:
    def __init__(self, used: int) -> None:
        self._used = used

    def remaining_seconds(self, config: Any, now: datetime) -> int:
        quota = config.plan.voice_minutes_per_month * 60
        return int(max(0, quota - self._used))


class _Collector(logging.Handler):
    def __init__(self, sink: list[logging.LogRecord]) -> None:
        super().__init__()
        self._sink = sink

    def emit(self, record: logging.LogRecord) -> None:
        self._sink.append(record)


class _Followups:
    def __init__(self) -> None:
        self.calls = 0

    def handle(self, *args: Any) -> None:
        self.calls += 1


@given(minutes=st.integers(min_value=1, max_value=1000), used=st.integers(0, 100_000))
def test_s010_call_connects_iff_seconds_remain_at_call_start(minutes: int, used: int) -> None:
    config = make_tenant(
        plan={**make_tenant().plan.model_dump(), "voice_minutes_per_month": minutes}
    )
    followups = _Followups()
    router = SelfHostedInboundRouter(
        _FixedUsage(used),  # type: ignore[arg-type]
        followups,  # type: ignore[arg-type]
        lambda: datetime(2026, 11, 15, tzinfo=timezone.utc),
    )

    connected = router.should_connect(SimpleNamespace(config=config), "CA1", "+34600000000")  # type: ignore[arg-type]

    assert connected == (minutes * 60 - used > 0)
    assert followups.calls == (0 if connected else 1)


@given(
    key=st.text(alphabet="abcdef0123456789", min_size=12, max_size=40),
    cls=st.sampled_from([DeepSeekClient, GroqClient]),
    text=st.text(max_size=50),
)
def test_s010_deepseek_always_disables_thinking(key: str, cls: type, text: str) -> None:
    sent: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        sent.append(json.loads(request.content))
        return httpx.Response(500)

    config = sh_config()
    http = httpx.Client(transport=httpx.MockTransport(handler))
    client = cls(config.voice.selfhosted.llm, key, http)  # type: ignore[union-attr]

    client.complete([{"role": "user", "content": text}])

    assert ("thinking" in sent[0]) == (cls is DeepSeekClient)
    if cls is DeepSeekClient:
        assert sent[0]["thinking"] == {"type": "disabled"}


@given(key=st.text(alphabet="abcdef0123456789", min_size=16, max_size=40))
def test_s010_api_key_never_reaches_logs_or_error_values(key: str) -> None:
    records: list[logging.LogRecord] = []
    handler_log = _Collector(records)
    root = logging.getLogger()
    root.addHandler(handler_log)
    previous = root.level
    root.setLevel(logging.DEBUG)

    def failing(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"boom for {request.url}")

    try:
        config = sh_config()
        http = httpx.Client(transport=httpx.MockTransport(failing))
        client = DeepSeekClient(config.voice.selfhosted.llm, key, http)  # type: ignore[union-attr]
        result = client.complete([{"role": "user", "content": "hi"}])
    finally:
        root.removeHandler(handler_log)
        root.setLevel(previous)

    assert key not in repr(result)
    assert all(key not in r.getMessage() for r in records)
