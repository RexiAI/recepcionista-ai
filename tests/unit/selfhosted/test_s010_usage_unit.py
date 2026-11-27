"""Unit tests for spec 010 Task 7 edges."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlmodel import Session

from app.repositories.voice_usage import SqliteVoiceUsageStore
from tests.support.db import make_engine


@pytest.fixture
def store(tmp_path: Path) -> Iterator[SqliteVoiceUsageStore]:
    engine = make_engine(f"sqlite:///{tmp_path / 'u.db'}")
    with Session(engine) as session:
        yield SqliteVoiceUsageStore(session)
    engine.dispose()


def test_s010_unused_month_is_zero(store: SqliteVoiceUsageStore) -> None:
    assert store.used_seconds("t", "2026-11") == 0


def test_s010_record_returns_false_for_a_repeated_call(store: SqliteVoiceUsageStore) -> None:
    assert store.record_call("t", "2026-11", "c1", 10) is True
    assert store.record_call("t", "2026-11", "c1", 10) is False


def test_s010_tenants_and_months_are_isolated(store: SqliteVoiceUsageStore) -> None:
    store.record_call("a", "2026-11", "c1", 10)
    store.record_call("b", "2026-11", "c2", 20)
    store.record_call("a", "2026-12", "c3", 30)

    assert [store.used_seconds("a", "2026-11"), store.used_seconds("b", "2026-11")] == [10, 20]
    assert store.used_seconds("a", "2026-12") == 30


def test_s010_same_call_id_for_two_tenants_counts_for_both(store: SqliteVoiceUsageStore) -> None:
    assert store.record_call("a", "2026-11", "c1", 10) is True
    assert store.record_call("b", "2026-11", "c1", 10) is True
