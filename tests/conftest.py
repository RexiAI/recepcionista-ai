"""Shared pytest fixtures."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlmodel import Session

from app.repositories.sqlite_call_log import SqliteCallLogStore
from tests.support.db import make_engine


@pytest.fixture
def log_store(tmp_path: Path) -> Iterator[SqliteCallLogStore]:
    """A real SQLite-backed call-log store, isolated per test."""
    engine = make_engine(f"sqlite:///{tmp_path / 'calls.db'}")
    with Session(engine) as session:
        yield SqliteCallLogStore(session)
    engine.dispose()
