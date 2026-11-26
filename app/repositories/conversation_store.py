"""SQLite-backed conversation state, message log, onboarding record and retention purge."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete
from sqlmodel import Session, col, select

from app.domain.conversation import Conversation, ConversationState, LoggedMessage, MessageDirection
from app.domain.handoff import OnboardingRecord, OnboardingResult
from app.domain.timestamps import from_wire, to_wire
from app.models.whatsapp import ConversationRow, MessageLogRow, OnboardingRow


def _wire(value: datetime | None) -> str | None:
    return to_wire(value) if value is not None else None


def _parsed(value: str | None) -> datetime | None:
    return from_wire(value) if value is not None else None


def _conversation(row: ConversationRow) -> Conversation:
    return Conversation(
        row.tenant_id,
        row.phone,
        ConversationState(row.state),
        _parsed(row.handed_off_at),
        _parsed(row.last_activity_at),
    )


class ConversationStore:
    """Persists the inbound conversation flow through a SQLModel session."""

    def __init__(self, session: Session) -> None:
        self._session = session

    # --- conversation state ----------------------------------------------------

    def _row(self, tenant_id: str, phone: str) -> ConversationRow | None:
        statement = select(ConversationRow).where(
            ConversationRow.tenant_id == tenant_id, ConversationRow.phone == phone
        )
        row: ConversationRow | None = self._session.exec(statement).first()
        return row

    def get(self, tenant_id: str, phone: str) -> Conversation:
        row = self._row(tenant_id, phone)
        return _conversation(row) if row else Conversation(tenant_id, phone)

    def save(self, conversation: Conversation) -> None:
        row = self._row(conversation.tenant_id, conversation.phone) or ConversationRow(
            tenant_id=conversation.tenant_id, phone=conversation.phone, state=""
        )
        row.state = conversation.state.value
        row.handed_off_at = _wire(conversation.handed_off_at)
        row.last_activity_at = _wire(conversation.last_activity_at)
        self._session.add(row)
        self._session.commit()

    def record_activity(self, tenant_id: str, phone: str, at: datetime) -> None:
        """Move ``last_activity_at`` of an existing conversation; unknown ones stay unknown."""
        row = self._row(tenant_id, phone)
        if row is None:
            return
        row.last_activity_at = to_wire(at)
        self._session.add(row)
        self._session.commit()

    def handed_off(self, tenant_id: str) -> list[Conversation]:
        statement = (
            select(ConversationRow)
            .where(
                ConversationRow.tenant_id == tenant_id,
                ConversationRow.state == ConversationState.HANDED_OFF.value,
            )
            .order_by(col(ConversationRow.last_activity_at).desc())
        )
        return [_conversation(row) for row in self._session.exec(statement)]

    # --- message log -----------------------------------------------------------

    def log_message(
        self,
        tenant_id: str,
        phone: str,
        direction: MessageDirection,
        text: str,
        at: datetime,
        wamid: str,
    ) -> None:
        self._session.add(
            MessageLogRow(
                tenant_id=tenant_id,
                phone=phone,
                direction=direction.value,
                text=text,
                timestamp=to_wire(at),
                wamid=wamid,
            )
        )
        self._session.commit()

    def messages(self, tenant_id: str, phone: str) -> list[LoggedMessage]:
        statement = (
            select(MessageLogRow)
            .where(MessageLogRow.tenant_id == tenant_id, MessageLogRow.phone == phone)
            .order_by(col(MessageLogRow.timestamp), col(MessageLogRow.id))
        )
        return [
            LoggedMessage(MessageDirection(r.direction), r.text, from_wire(r.timestamp), r.wamid)
            for r in self._session.exec(statement)
        ]

    def purge_before(self, cutoff: datetime) -> int:
        """Delete log entries strictly older than ``cutoff``; conversation state is untouched."""
        statement = delete(MessageLogRow).where(col(MessageLogRow.timestamp) < to_wire(cutoff))
        removed = self._session.execute(statement).rowcount  # type: ignore[attr-defined]
        self._session.commit()
        return int(removed)

    # --- coexistence onboarding ------------------------------------------------

    def record_onboarding(self, tenant_id: str, result: OnboardingResult, at: datetime) -> None:
        row = OnboardingRow(
            tenant_id=tenant_id,
            success=result.success,
            error_code=result.error_code,
            recorded_at=to_wire(at),
        )
        self._session.merge(row)
        self._session.commit()

    def get_onboarding(self, tenant_id: str) -> OnboardingRecord | None:
        row = self._session.get(OnboardingRow, tenant_id)
        if row is None:
            return None
        return OnboardingRecord(
            OnboardingResult(row.success, row.error_code), from_wire(row.recorded_at)
        )
