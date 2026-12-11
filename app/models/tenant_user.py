"""SQLModel table of the admin-created users (spec 018)."""

from __future__ import annotations

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


class TenantUserRow(SQLModel, table=True):
    __tablename__ = "tenant_user"
    __table_args__ = (UniqueConstraint("tenant_id", "phone"),)

    id: int | None = Field(default=None, primary_key=True)
    tenant_id: str = Field(index=True)
    name: str
    phone: str
    menu_body: str
    menu_options: str
    calendly_event_type_uri: str | None = None
    calendly_scheduling_url: str | None = None
    page_token_sha256: str
