"""Database engine and schema lifecycle."""

from __future__ import annotations

from functools import lru_cache

from sqlalchemy.engine import Engine
from sqlmodel import SQLModel, create_engine

import app.models.call_log  # noqa: F401  (registers the table on SQLModel.metadata)
import app.models.tenant_user  # noqa: F401
import app.models.voice_usage  # noqa: F401
import app.models.whatsapp  # noqa: F401


def _connect_args(database_url: str) -> dict[str, object]:
    # FastAPI runs sync handlers in a threadpool, so SQLite needs to allow it.
    return {"check_same_thread": False} if database_url.startswith("sqlite") else {}


@lru_cache(maxsize=16)
def engine_for(database_url: str) -> Engine:
    """Return a cached engine for ``database_url``, with the schema created."""
    engine = create_engine(database_url, connect_args=_connect_args(database_url))
    init_db(engine)
    return engine


def init_db(engine: Engine) -> None:
    """Create the schema. Idempotent."""
    SQLModel.metadata.create_all(engine)
