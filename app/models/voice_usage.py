"""SQLModel tables behind the monthly AI-voice minute usage (spec 010)."""

from __future__ import annotations

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


class VoiceUsageRow(SQLModel, table=True):
    """Total used seconds of one tenant in one calendar month (``YYYY-MM``)."""

    __tablename__ = "voice_usage"
    __table_args__ = (UniqueConstraint("tenant_id", "month"),)

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: str = Field(index=True)
    month: str
    seconds: int = 0


class VoiceUsageCallRow(SQLModel, table=True):
    """A call already counted, so a redelivered end-of-call never counts twice."""

    __tablename__ = "voice_usage_call"
    __table_args__ = (UniqueConstraint("tenant_id", "call_id"),)

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: str
    call_id: str
