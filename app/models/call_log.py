"""The SQLModel table behind ``CallLogEntry``."""

from __future__ import annotations

from datetime import datetime

from sqlmodel import Field, SQLModel


class CallLogRow(SQLModel, table=True):
    """One row per finished call."""

    __tablename__ = "call_log"

    id: int | None = Field(default=None, primary_key=True)
    call_id: str = Field(index=True, unique=True)
    duration_seconds: int
    # JSON array of language codes ("EN"/"ES") — a tuple cannot be a column.
    detected_languages: str
    outcome: str
    cost_minor_units: int | None = Field(default=None)
    recorded_at: datetime
    # Outcome the backend itself produced; NULL when no /outcome call preceded the webhook.
    backend_outcome: str | None = Field(default=None)
