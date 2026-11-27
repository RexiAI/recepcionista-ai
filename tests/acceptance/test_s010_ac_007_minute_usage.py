"""Acceptance tests for spec 010 AC-007-01 .. AC-007-05 — monthly voice minute usage."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlmodel import Session

from app.domain.events import EndOfCallEvent
from app.repositories.voice_usage import SqliteVoiceUsageStore
from app.services.voice_usage import VoiceUsageService
from tests.support.builders import make_event
from tests.support.db import make_engine
from tests.support.selfhosted import sh_config


@pytest.fixture
def usage(tmp_path: Path) -> Iterator[VoiceUsageService]:
    engine = make_engine(f"sqlite:///{tmp_path / 'u.db'}")
    with Session(engine) as session:
        yield VoiceUsageService(SqliteVoiceUsageStore(session))
    engine.dispose()


NOV = datetime(2026, 11, 15, 12, 0, tzinfo=timezone.utc)


def ended(call_id: str, seconds: int, at: datetime = NOV) -> EndOfCallEvent:
    return make_event(
        call_id=call_id, duration_seconds=seconds, ended_at=at + timedelta(seconds=seconds)
    )


def test_s010_ac_007_01_duration_accumulates(usage: VoiceUsageService) -> None:
    config = sh_config()
    usage.record_call(config, ended("c0", 600))

    usage.record_call(config, ended("c1", 125))

    assert usage.used_seconds(config, NOV) == 725


def test_s010_ac_007_02_same_call_counted_once(usage: VoiceUsageService) -> None:
    config = sh_config()
    usage.record_call(config, ended("c1", 60))

    usage.record_call(config, ended("c1", 60))

    assert usage.used_seconds(config, NOV) == 60


def test_s010_ac_007_03_month_in_tenant_timezone(usage: VoiceUsageService) -> None:
    config = sh_config()
    start = datetime(2026, 11, 30, 23, 30, tzinfo=timezone.utc)

    usage.record_call(config, ended("c1", 120, start))

    assert usage.used_seconds(config, NOV) == 0
    assert usage.used_seconds(config, datetime(2026, 12, 5, tzinfo=timezone.utc)) == 120


def test_s010_ac_007_04_remaining_seconds(usage: VoiceUsageService) -> None:
    config = sh_config()
    usage.record_call(config, ended("c1", 5000))

    assert usage.remaining_seconds(config, NOV) == 400


def test_s010_ac_007_05_remaining_floored_at_zero(usage: VoiceUsageService) -> None:
    config = sh_config()
    usage.record_call(config, ended("c1", 5500))

    assert usage.remaining_seconds(config, NOV) == 0
