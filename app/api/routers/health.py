"""Liveness and deep health endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import SettingsDep
from app.core.db import engine_for

router = APIRouter(tags=["ops"])

_OK = "ok"
_ERROR = "error"


def _database_status(database_url: str) -> str:
    try:
        with engine_for(database_url).connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return _ERROR
    return _OK


@router.get("/")
def root() -> dict[str, str]:
    """Simple ping."""
    return {"status": _OK}


@router.get("/health")
def health(settings: SettingsDep) -> dict[str, Any]:
    """Deep check of every external dependency."""
    dependencies = {"database": _database_status(settings.database_url)}
    status = _OK if all(value == _OK for value in dependencies.values()) else "degraded"
    return {"status": status, "dependencies": dependencies}
