"""SQLite store of the admin-created users."""

from __future__ import annotations

import json
import re

from sqlalchemy import ColumnElement
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from app.domain.e164 import E164_PATTERN
from app.domain.result import Err, Ok
from app.domain.tenant_user import TenantUser, UserError
from app.domain.user_menu import Menu, MenuOption
from app.models.tenant_user import TenantUserRow

CreateResult = Ok[TenantUser] | Err[UserError]


def _dump(menu: Menu) -> str:
    return json.dumps([[o.id, o.label] for o in menu.options])


def _to_user(row: TenantUserRow) -> TenantUser:
    options = tuple(MenuOption(i, label) for i, label in json.loads(row.menu_options))
    return TenantUser(
        id=int(row.id or 0),
        tenant_id=row.tenant_id,
        name=row.name,
        phone=row.phone,
        menu=Menu(row.menu_body, options),
        page_token_sha256=row.page_token_sha256,
        calendly_event_type_uri=row.calendly_event_type_uri,
        calendly_scheduling_url=row.calendly_scheduling_url,
    )


class SqliteTenantUserStore:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(
        self, tenant_id: str, name: str, phone: str, menu: Menu, token_sha256: str
    ) -> CreateResult:
        clean = name.strip()
        if not clean:
            return Err(UserError.EMPTY_NAME)
        if not re.fullmatch(E164_PATTERN, phone):
            return Err(UserError.INVALID_PHONE)
        if self.get_by_phone(tenant_id, phone) is not None:
            return Err(UserError.DUPLICATE_PHONE)
        row = TenantUserRow(
            tenant_id=tenant_id,
            name=clean,
            phone=phone,
            menu_body=menu.body,
            menu_options=_dump(menu),
            page_token_sha256=token_sha256,
        )
        self._session.add(row)
        try:
            self._session.commit()
        except IntegrityError:
            self._session.rollback()
            return Err(UserError.DUPLICATE_PHONE)
        self._session.refresh(row)
        return Ok(_to_user(row))

    def list_by_tenant(self, tenant_id: str) -> list[TenantUser]:
        statement = select(TenantUserRow).where(TenantUserRow.tenant_id == tenant_id)
        return [_to_user(r) for r in self._session.exec(statement.order_by(col(TenantUserRow.id)))]

    def get(self, tenant_id: str, user_id: int) -> TenantUser | None:
        row = self._row(tenant_id, col(TenantUserRow.id) == user_id)
        return _to_user(row) if row else None

    def get_by_phone(self, tenant_id: str, phone: str) -> TenantUser | None:
        row = self._row(tenant_id, col(TenantUserRow.phone) == phone)
        return _to_user(row) if row else None

    def update_menu(self, tenant_id: str, user_id: int, menu: Menu) -> bool:
        row = self._row(tenant_id, col(TenantUserRow.id) == user_id)
        if row is None:
            return False
        row.menu_body, row.menu_options = menu.body, _dump(menu)
        return self._save(row)

    def update_calendly(self, tenant_id: str, user_id: int, uri: str, scheduling_url: str) -> bool:
        row = self._row(tenant_id, col(TenantUserRow.id) == user_id)
        if row is None:
            return False
        row.calendly_event_type_uri, row.calendly_scheduling_url = uri, scheduling_url
        return self._save(row)

    def _row(self, tenant_id: str, condition: ColumnElement[bool]) -> TenantUserRow | None:
        statement = select(TenantUserRow).where(TenantUserRow.tenant_id == tenant_id, condition)
        return self._session.exec(statement).first()

    def _save(self, row: TenantUserRow) -> bool:
        self._session.add(row)
        self._session.commit()
        return True
