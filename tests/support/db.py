"""SQLite helpers for tests that need the real persistence layer."""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

from app.repositories.sqlite_call_log import SqliteCallLogStore


def make_engine(db_url: str) -> Engine:
    """Create the schema and return an engine bound to ``db_url``."""
    engine = create_engine(db_url)
    SQLModel.metadata.create_all(engine)
    return engine


def seed_calls(db_url: str, entries: Iterable[object]) -> None:
    """Persist ``entries`` through the production store into ``db_url``."""
    engine = make_engine(db_url)
    try:
        with Session(engine) as session:
            store = SqliteCallLogStore(session)
            for entry in entries:
                store.add(entry)  # type: ignore[arg-type]
    finally:
        engine.dispose()
