"""SQLite-backed ``CallLogStore`` (SQLModel over SQLAlchemy)."""

from __future__ import annotations

import json

from sqlmodel import Session, col, select

from app.domain.call_log import CallLogEntry
from app.domain.enums import CallOutcome, Language
from app.domain.timestamps import ensure_utc
from app.models.call_log import CallLogRow


def _to_row(entry: CallLogEntry) -> CallLogRow:
    return CallLogRow(
        call_id=entry.call_id,
        duration_seconds=entry.duration_seconds,
        detected_languages=json.dumps([language.value for language in entry.detected_languages]),
        outcome=entry.outcome.value,
        cost_minor_units=entry.cost_minor_units,
        # SQLModel's datetime column rejects naive values on write.
        recorded_at=ensure_utc(entry.recorded_at),
        backend_outcome=entry.backend_outcome.value if entry.backend_outcome else None,
    )


def _to_entry(row: CallLogRow) -> CallLogEntry:
    codes: list[str] = json.loads(row.detected_languages)
    return CallLogEntry(
        call_id=row.call_id,
        duration_seconds=row.duration_seconds,
        detected_languages=tuple(Language(code) for code in codes),
        outcome=CallOutcome(row.outcome),
        cost_minor_units=row.cost_minor_units,
        recorded_at=ensure_utc(row.recorded_at),
        backend_outcome=CallOutcome(row.backend_outcome) if row.backend_outcome else None,
    )


class SqliteCallLogStore:
    """Writes and reads the call log through a SQLModel session."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, entry: CallLogEntry) -> None:
        self._session.add(_to_row(entry))
        self._session.commit()

    def list_all(self) -> list[CallLogEntry]:
        statement = select(CallLogRow).order_by(col(CallLogRow.recorded_at), col(CallLogRow.id))
        return [_to_entry(row) for row in self._session.exec(statement).all()]
