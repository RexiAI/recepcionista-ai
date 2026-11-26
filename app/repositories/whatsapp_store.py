"""SQLite-backed state of the WhatsApp follow-up: idempotency, quota, tokens."""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, func, select

from app.models.whatsapp import FollowUpRow, InboundMessageRow, QuotaNoticeRow, SlotTokenRow


@dataclass(frozen=True)
class SlotChoice:
    """What an offered-slot token stands for."""

    staff_id: str
    start: datetime


class WhatsappStore:
    """Persists follow-up state through a SQLModel session."""

    def __init__(self, session: Session) -> None:
        self._session = session

    # --- follow-up idempotency and quota ---------------------------------------

    def followup_seen(self, tenant_id: str, call_id: str) -> bool:
        statement = select(FollowUpRow.id).where(
            FollowUpRow.tenant_id == tenant_id, FollowUpRow.call_id == call_id
        )
        return self._session.exec(statement).first() is not None

    def record_followup(self, tenant_id: str, call_id: str, month: str, *, sent: bool) -> None:
        self._session.add(FollowUpRow(tenant_id=tenant_id, call_id=call_id, month=month, sent=sent))
        self._session.commit()

    def count_sent(self, tenant_id: str, month: str) -> int:
        statement = select(func.count(col(FollowUpRow.id))).where(
            FollowUpRow.tenant_id == tenant_id,
            FollowUpRow.month == month,
            col(FollowUpRow.sent).is_(True),
        )
        return int(self._session.exec(statement).one())

    def claim_quota_notice(self, tenant_id: str, month: str) -> bool:
        """True exactly once per tenant and month."""
        return self._claim(QuotaNoticeRow(tenant_id=tenant_id, month=month))

    # --- inbound idempotency ---------------------------------------------------

    def claim_message(self, tenant_id: str, wamid: str) -> bool:
        """True the first time ``wamid`` is seen for the tenant."""
        return self._claim(InboundMessageRow(tenant_id=tenant_id, wamid=wamid))

    def _claim(self, row: QuotaNoticeRow | InboundMessageRow) -> bool:
        self._session.add(row)
        try:
            self._session.commit()
        except IntegrityError:
            self._session.rollback()
            return False
        return True

    # --- slot tokens -----------------------------------------------------------

    def create_token(self, tenant_id: str, phone: str, staff_id: str, start: datetime) -> str:
        token = secrets.token_urlsafe(9)
        row = SlotTokenRow(
            token=token,
            tenant_id=tenant_id,
            phone=phone,
            staff_id=staff_id,
            start_iso=start.isoformat(),
        )
        self._session.add(row)
        self._session.commit()
        return token

    def get_choice(self, tenant_id: str, phone: str, token: str) -> SlotChoice | None:
        row = self._session.get(SlotTokenRow, token)
        if row is None or row.tenant_id != tenant_id or row.phone != phone:
            return None
        return SlotChoice(row.staff_id, datetime.fromisoformat(row.start_iso))

    def claim_booking(self, token: str) -> bool:
        """Atomically mark the token booked; False when it already was (or is unknown)."""
        return self._set_booked(token, expected=False, value=True)

    def release_booking(self, token: str) -> None:
        """Undo a claim after the calendar refused the booking."""
        self._set_booked(token, expected=True, value=False)

    def _set_booked(self, token: str, *, expected: bool, value: bool) -> bool:
        statement = (
            update(SlotTokenRow)
            .where(col(SlotTokenRow.token) == token, col(SlotTokenRow.booked) == expected)
            .values(booked=value)
        )
        changed = self._session.execute(statement).rowcount  # type: ignore[attr-defined]
        self._session.commit()
        return bool(changed == 1)
