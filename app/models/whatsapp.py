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


class ConversationRow(SQLModel, table=True):
    """Where one customer is in the inbound menu / handoff flow (spec 007)."""

    __tablename__ = "whatsapp_conversation"
    __table_args__ = (UniqueConstraint("tenant_id", "phone"),)

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: str = Field(index=True)
    phone: str
    state: str
    handed_off_at: str | None = None
    last_activity_at: str | None = None


class MessageLogRow(SQLModel, table=True):
    """Customer text, owner echoes and inbox replies; purged after the retention window."""

    __tablename__ = "whatsapp_message_log"

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: str = Field(index=True)
    phone: str
    direction: str
    text: str
    timestamp: str = Field(index=True)
    wamid: str = ""


class OnboardingRow(SQLModel, table=True):
    """The latest coexistence onboarding result of a tenant."""

    __tablename__ = "whatsapp_onboarding"

    tenant_id: str = Field(primary_key=True)
    success: bool
    error_code: str | None = None
    recorded_at: str
