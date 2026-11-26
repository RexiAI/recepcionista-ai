"""Admin sessions: password check, signed cookie, CSRF token, login lockout (spec 005)."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from itsdangerous import BadData, URLSafeSerializer

COOKIE_NAME = "admin_session"
SESSION_TTL = timedelta(hours=8)
LOCKOUT_FAILURES = 5
LOCKOUT_WINDOW = timedelta(minutes=15)
MAX_TRACKED_TENANTS = 1000
SESSION_KEY_VAR = "RECEPTIONIST_ADMIN_SESSION_SECRET"


@dataclass(frozen=True)
class AdminSession:
    tenant_id: str
    nonce: str
    issued_at: datetime


class AdminAuth:
    """Process-local auth state: the signing secret, the hasher and the failed-login ledger."""

    def __init__(self, secret: str, clock: Callable[[], datetime]) -> None:
        self._secret = secret
        self._clock = clock
        self._signer = URLSafeSerializer(secret, salt="admin-session")
        self._hasher = PasswordHasher()
        self._dummy_hash = self._hasher.hash(secrets.token_hex(8))
        self._failures: dict[str, list[datetime]] = defaultdict(list)

    def password_ok(self, stored_hash: str | None, password: str) -> bool:
        """Constant-time Argon2id verify; an absent hash still costs one verify."""
        try:
            return self._hasher.verify(stored_hash or self._dummy_hash, password) and bool(
                stored_hash
            )
        except (VerificationError, InvalidHashError):
            return False

    def issue(self, tenant_id: str) -> str:
        payload = {"t": tenant_id, "n": secrets.token_hex(16), "i": self._clock().timestamp()}
        return str(self._signer.dumps(payload))

    def read(self, cookie: str | None) -> AdminSession | None:
        """The session in ``cookie`` when signed by us and younger than 8 h, else ``None``."""
        if not cookie:
            return None
        try:
            data: Any = self._signer.loads(cookie)
            session = AdminSession(
                str(data["t"]),
                str(data["n"]),
                datetime.fromtimestamp(data["i"], self._clock().tzinfo),
            )
        except (BadData, KeyError, TypeError, ValueError):
            return None
        fresh = timedelta(0) <= self._clock() - session.issued_at <= SESSION_TTL
        return session if fresh else None

    def csrf_token(self, session: AdminSession) -> str:
        message = f"csrf:{session.tenant_id}:{session.nonce}".encode()
        return hmac.new(self._secret.encode(), message, hashlib.sha256).hexdigest()

    def valid_csrf(self, session: AdminSession, provided: str | None) -> bool:
        expected = self.csrf_token(session).encode()
        return bool(provided) and hmac.compare_digest(expected, (provided or "").encode())

    def _recent(self, tenant_id: str) -> list[datetime]:
        cutoff = self._clock() - LOCKOUT_WINDOW
        recent = [t for t in self._failures[tenant_id] if t > cutoff]
        self._failures[tenant_id] = recent
        return recent

    def locked(self, tenant_id: str) -> bool:
        return len(self._recent(tenant_id)) >= LOCKOUT_FAILURES

    def record_failure(self, tenant_id: str) -> None:
        if len(self._failures) > MAX_TRACKED_TENANTS:
            self._failures.clear()
        self._recent(tenant_id).append(self._clock())

    def clear_failures(self, tenant_id: str) -> None:
        self._failures.pop(tenant_id, None)
