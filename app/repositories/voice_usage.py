"""SQLite-backed voice usage: one row per tenant and month, one row per counted call."""

from __future__ import annotations

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from app.models.voice_usage import VoiceUsageCallRow, VoiceUsageRow


class SqliteVoiceUsageStore:
    """Persists used voice seconds through a SQLModel session."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def record_call(self, tenant_id: str, month: str, call_id: str, seconds: int) -> bool:
        """Add ``seconds`` to the month; False (and no change) when the call was counted already."""
        self._session.add(VoiceUsageCallRow(tenant_id=tenant_id, call_id=call_id))
        try:
            self._session.flush()
        except IntegrityError:
            self._session.rollback()
            return False
        self._add_seconds(tenant_id, month, seconds)
        self._session.commit()
        return True

    def used_seconds(self, tenant_id: str, month: str) -> int:
        statement = select(VoiceUsageRow.seconds).where(
            VoiceUsageRow.tenant_id == tenant_id, VoiceUsageRow.month == month
        )
        return self._session.exec(statement).first() or 0

    def _add_seconds(self, tenant_id: str, month: str, seconds: int) -> None:
        changed = self._session.execute(
            update(VoiceUsageRow)
            .where(col(VoiceUsageRow.tenant_id) == tenant_id, col(VoiceUsageRow.month) == month)
            .values(seconds=VoiceUsageRow.seconds + seconds)
        ).rowcount  # type: ignore[attr-defined]
        if changed == 0:
            self._session.add(VoiceUsageRow(tenant_id=tenant_id, month=month, seconds=seconds))
