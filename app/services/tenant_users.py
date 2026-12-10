"""What the admin and the user page do with a tenant user: create, edit the menu, send it."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass

from app.core.tenants import TenantContainer
from app.domain.message_catalog import messages_for
from app.domain.result import Err, Ok
from app.domain.tenant_user import TenantUser, UserError
from app.domain.user_menu import MenuError, MenuOption, build_menu, default_menu
from app.repositories.tenant_users import SqliteTenantUserStore
from app.services.outbound import log_failed_send

TOKEN_BYTES = 24


def token_sha256(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@dataclass(frozen=True)
class CreatedUser:
    """The new user and the raw page token, which exists only in this value."""

    user: TenantUser
    token: str


def send_menu(tenant: TenantContainer, user: TenantUser) -> bool:
    """Send the user's stored menu to their own phone as reply buttons; True when delivered."""
    sent = tenant.messaging.send_buttons(user.phone, user.menu.body, user.menu.buttons())
    return log_failed_send(sent, "user menu")


class TenantUserService:
    def __init__(self, store: SqliteTenantUserStore) -> None:
        self._store = store

    def create(
        self, tenant: TenantContainer, name: str, phone: str
    ) -> Ok[CreatedUser] | Err[UserError]:
        """Create with the catalogue menu, then send that menu to the user's phone."""
        token = secrets.token_urlsafe(TOKEN_BYTES)
        menu = default_menu(messages_for(tenant.config.locale))
        created = self._store.create(
            tenant.config.tenant_id, name, phone, menu, token_sha256(token)
        )
        if isinstance(created, Err):
            return created
        send_menu(tenant, created.value)
        return Ok(CreatedUser(created.value, token))

    def open_page(self, tenant_id: str, user_id: int, token: str | None) -> TenantUser | None:
        """The user when ``token`` matches the stored hash (constant-time), else ``None``."""
        user = self._store.get(tenant_id, user_id)
        if user is None or not token:
            return None
        if not hmac.compare_digest(user.page_token_sha256, token_sha256(token)):
            return None
        return user

    def save_menu(self, user: TenantUser, body: str, options: list[MenuOption]) -> MenuError | None:
        built = build_menu(body, options)
        if isinstance(built, Err):
            return built.error
        self._store.update_menu(user.tenant_id, user.id, built.value)
        return None
