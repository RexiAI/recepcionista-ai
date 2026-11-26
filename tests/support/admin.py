"""Fixtures for the tenant admin page (spec 005): tenant files on disk, an app, a login helper."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from httpx import Response

from app.core.config import Settings
from app.core.container import build_container
from app.core.tenant_config import TenantConfig
from app.core.tenant_loader import load_tenants
from app.main import create_app

ADMIN_PASSWORD = "s3cret"
SESSION_SECRET = "session-secret-for-tests"
ORIGIN = "https://testserver"
NOW = datetime(2026, 11, 26, 10, 0, tzinfo=timezone.utc)
STAFF_DEFAULT: tuple[tuple[str, str, bool], ...] = (("Juan", "juan", True), ("Ana", "ana", False))
CSRF_FIELD = re.compile(r'name="csrf" value="([^"]+)"')


def tenant_yaml(
    tenant_id: str = "acme",
    *,
    n: int = 1,
    locale: str = "en-US",
    staff: Sequence[tuple[str, str, bool]] = STAFF_DEFAULT,
    max_options: int = 5,
    display_format: str = "preset:es",
    voice_minutes: int = 0,
    with_voice: bool = False,
    admin: bool = True,
    contact_mode: str = "whatsapp_followup",
) -> str:
    """A valid tenant file with comments (so round-trip preservation is observable)."""
    rows = "".join(
        f"  - name: {json.dumps(name)}\n    provider_id: {pid}\n    visible: {str(vis).lower()}\n"
        for name, pid, vis in staff
    )
    admin_block = f"admin:\n  password_hash_env: {tenant_id.upper()}_ADMIN_HASH\n" if admin else ""
    voice_block = (
        f'voice:\n  provider: in_memory\n  phone_number: "+3491100000{n}"\n' if with_voice else ""
    )
    return (
        f"# {tenant_id} tenant file\n"
        f"tenant_id: {tenant_id}\ndisplay_name: Acme Peluqueria\n"
        f"timezone: Europe/Madrid\nlocale: {locale}\ncountry: ES\n"
        f"contact_mode: {contact_mode}\n"
        f'# owner contact\nowner_phone: "+3460000000{n}"\n'
        f"calendar:\n  provider: in_memory\n"
        f'whatsapp:\n  provider: in_memory\n  phone_number_id: "90{n}"\n  templates: {{}}\n'
        f'telephony:\n  phone_number: "+3491000000{n}"\n'
        f"{voice_block}{admin_block}"
        f"staff:\n{rows}"
        f"slots:\n  max_options: {max_options}  # keep small\n  slot_length_minutes: 60\n"
        f"  booking_horizon_days: 7\n  display_format: {json.dumps(display_format)}\n"
        f"plan:\n  id: es_whatsapp_30\n  voice_minutes_per_month: {voice_minutes}\n"
        f"  whatsapp_followups_per_month: 30\n"
    )


class Clock:
    """A movable clock the app reads through its container."""

    def __init__(self) -> None:
        self.now = NOW

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **delta: float) -> None:
        self.now += timedelta(**delta)


@dataclass
class AdminRig:
    client: TestClient
    directory: Path
    clock: Clock
    loaded: dict[str, TenantConfig]

    def file(self, tenant_id: str = "acme") -> Path:
        return self.directory / f"{tenant_id}.yml"

    def text(self, tenant_id: str = "acme") -> str:
        return self.file(tenant_id).read_text(encoding="utf-8")

    def login(self, tenant_id: str = "acme", password: str = ADMIN_PASSWORD) -> Response:
        response: Response = self.client.post(
            f"/v1/admin/{tenant_id}/login", data={"password": password}
        )
        return response

    def csrf(self, tenant_id: str = "acme") -> str:
        found = CSRF_FIELD.search(self.client.get(f"/v1/admin/{tenant_id}").text)
        assert found is not None
        return found.group(1)

    def save(
        self,
        data: dict[str, Any],
        tenant_id: str = "acme",
        *,
        csrf: str | None = None,
        origin: str | None = ORIGIN,
    ) -> Response:
        """POST the form; the session's CSRF token is added unless ``csrf`` is given."""
        form = {"csrf": csrf if csrf is not None else self.csrf(tenant_id), **data}
        headers = {"origin": origin} if origin else {}
        response: Response = self.client.post(f"/v1/admin/{tenant_id}", data=form, headers=headers)
        return response


@contextmanager
def admin_rig(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    texts: dict[str, str] | None = None,
    *,
    secret: str | None = SESSION_SECRET,
) -> Iterator[AdminRig]:
    directory = tmp_path / "tenants"
    directory.mkdir()
    files = texts or {"acme": tenant_yaml(), "noadm": tenant_yaml("noadm", n=2, admin=False)}
    hashed = PasswordHasher().hash(ADMIN_PASSWORD)
    for tenant_id, text in files.items():
        (directory / f"{tenant_id}.yml").write_text(text, encoding="utf-8")
        monkeypatch.setenv(f"{tenant_id.upper()}_ADMIN_HASH", hashed)
    clock = Clock()
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'app.db'}",
        tenants_dir=str(directory),
        admin_session_secret=secret,
    )
    loaded = load_tenants(directory)
    container = replace(build_container(settings, loaded), clock=clock)
    app = create_app(settings=settings, container=container)
    with TestClient(app, base_url=ORIGIN, follow_redirects=False) as client:
        yield AdminRig(client, directory, clock, loaded)
