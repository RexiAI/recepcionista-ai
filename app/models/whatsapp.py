"""SQLModel tables behind the missed-call WhatsApp follow-up (spec 006)."""

from __future__ import annotations

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


class FollowUpRow(SQLModel, table=True):
    """One processed missed call; ``sent`` rows count toward the monthly quota."""

    __tablename__ = "whatsapp_followup"
    __table_args__ = (UniqueConstraint("tenant_id", "call_id"),)

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: str = Field(index=True)
    call_id: str
    month: str
    sent: bool


class QuotaNoticeRow(SQLModel, table=True):
    """The owner was told the quota ran out in ``month`` (at most one per tenant per month)."""

    __tablename__ = "whatsapp_quota_notice"
    __table_args__ = (UniqueConstraint("tenant_id", "month"),)

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: str
    month: str


class InboundMessageRow(SQLModel, table=True):
    """An inbound WhatsApp message id already handled (redelivery guard)."""

    __tablename__ = "whatsapp_inbound"
    __table_args__ = (UniqueConstraint("tenant_id", "wamid"),)

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: str
    wamid: str


class SlotTokenRow(SQLModel, table=True):
    """An opaque token for an offered (staff, start); also the confirmation token."""

    __tablename__ = "whatsapp_slot_token"

    token: str = Field(primary_key=True)
    tenant_id: str
    phone: str
    staff_id: str
    start_iso: str
    booked: bool = Field(default=False)
