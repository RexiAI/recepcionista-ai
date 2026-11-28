"""Spec 008 E2E harness: run ids, live server, signing, tenant builders, env gates, provider probe.

No phone number, token or credential is written here: every such value comes from the
environment (role-based names, spec 012; ``E2E_*`` names are test-only).
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import secrets
import socket
import subprocess
import time
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
import pytest
import yaml

from app.core.webhook_signatures import twilio_signature
from tests.e2e.support import ROOT, require_env

log = logging.getLogger(__name__)

POLL_INTERVAL = 0.25
READY_DEADLINE = 30.0
LOCALHOST = "127.0.0.1"
REPORTS = ROOT / "reports"
PROVIDER_ACCESS = REPORTS / "e2e-provider-access.txt"
BOOKING_DOMAIN = "e2e.example.test"
PUBLIC_BASE = "https://e2e.example.test"
CALCOM_BASE = "https://api.cal.com/v2"
CALCOM_SLOTS_VERSION = "2024-09-04"
SERVER_LOGS: list[Path] = []

TELEPHONY_TOKEN = "RECEPTIONIST_TELEPHONY_AUTH_TOKEN"
MESSAGING_TOKEN = "RECEPTIONIST_MESSAGING_ACCESS_TOKEN"
MESSAGING_SECRET = "RECEPTIONIST_MESSAGING_APP_SECRET"
CALENDAR_KEY = "RECEPTIONIST_CALENDAR_API_KEY"
CALENDAR_KEY_SECONDARY = "RECEPTIONIST_CALENDAR_API_KEY_SECONDARY"
RECIPIENT = "E2E_RECIPIENT_PHONE"
PHONE_NUMBER_ID = "E2E_MESSAGING_PHONE_NUMBER_ID"
FOLLOWUP_TEMPLATE = "E2E_MESSAGING_FOLLOWUP_TEMPLATE"
CALCOM_EVENT = "E2E_CALCOM_EVENT_TYPE_ID"
CALENDLY_EVENT = "E2E_CALENDLY_EVENT_TYPE_URI"
PUBLIC_BASE_VAR = "E2E_PUBLIC_BASE_URL"

MISSED_CALL_ENV = (
    MESSAGING_TOKEN,
    TELEPHONY_TOKEN,
    MESSAGING_SECRET,
    RECIPIENT,
    PHONE_NUMBER_ID,
    FOLLOWUP_TEMPLATE,
)
VOICE_ENV = (
    "RECEPTIONIST_TELEPHONY_ACCOUNT_SID",
    TELEPHONY_TOKEN,
    "RECEPTIONIST_STT_API_KEY",
    "RECEPTIONIST_TTS_CREDENTIALS",
    "RECEPTIONIST_LLM_API_KEY",
    "E2E_TELEPHONY_FROM_NUMBER",
    "E2E_VOICE_NUMBER",
    PUBLIC_BASE_VAR,
)


def new_run_id() -> str:
    return "e2e-" + secrets.token_hex(6)


def require_missed_call_env() -> dict[str, str]:
    return require_env(*MISSED_CALL_ENV)


def require_live_voice_env() -> dict[str, str]:
    return require_env(*VOICE_ENV)


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind((LOCALHOST, 0))
        return int(sock.getsockname()[1])


# --- live server ---------------------------------------------------------------


def _answers_ok(get: Callable[[str], Any], url: str) -> bool:
    try:
        return bool(get(url).status_code == 200)
    except httpx.HTTPError:
        return False


def wait_ready(
    url: str,
    deadline_s: float = READY_DEADLINE,
    *,
    get: Callable[[str], Any] = httpx.get,
    clock: Callable[[], float] = time.monotonic,
    pause: Callable[[float], None] = time.sleep,
) -> None:
    """Poll ``url`` until it answers 200; ``TimeoutError`` naming the URL on expiry."""
    end = clock() + deadline_s
    while clock() < end:
        if _answers_ok(get, url):
            return
        pause(POLL_INTERVAL)
    raise TimeoutError(f"{url} did not answer 200 within {deadline_s}s")


def _stop(proc: subprocess.Popen[bytes]) -> None:
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


@contextmanager
def launch(
    command: list[str],
    env: Mapping[str, str],
    health_url: str,
    log_path: Path,
    deadline_s: float = READY_DEADLINE,
) -> Iterator[None]:
    """Run ``command`` until the block ends; ready only after ``health_url`` answered 200."""
    SERVER_LOGS.append(log_path)
    with log_path.open("wb") as server_log:
        proc = subprocess.Popen(command, env=dict(env), stdout=server_log, stderr=subprocess.STDOUT)
        try:
            wait_ready(health_url, deadline_s)
            yield
        finally:
            _stop(proc)


def uvicorn_command(port: int) -> list[str]:
    return ["uv", "run", "uvicorn", "app.main:app", "--host", LOCALHOST, "--port", str(port)]


def server_env(tmp: Path, extra: Mapping[str, str]) -> dict[str, str]:
    """The app's environment: its own tmp DB and tenants dir, plus ``extra``."""
    return {
        **os.environ,
        "RECEPTIONIST_DATABASE_URL": f"sqlite:///{tmp / 'e2e.db'}",
        "RECEPTIONIST_TENANTS_DIR": str(tmp / "tenants"),
        **extra,
    }


# --- signing -------------------------------------------------------------------


def sign_twilio(path: str, params: Mapping[str, str], token: str, base: str = PUBLIC_BASE) -> str:
    return twilio_signature(base + path, params, token)


def sign_meta(body: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


# --- tenants -------------------------------------------------------------------


def base_tenant(tenant_id: str, **overrides: Any) -> dict[str, Any]:
    """A Spanish whatsapp_followup tenant on in-memory providers; no real number inside."""
    data: dict[str, Any] = {
        "tenant_id": tenant_id,
        "display_name": "Peluquería E2E",
        "timezone": "Europe/Madrid",
        "locale": "es-ES",
        "country": "ES",
        "contact_mode": "whatsapp_followup",
        "owner_phone": "+34910000009",
        "calendar": {"provider": "in_memory"},
        "whatsapp": {"provider": "in_memory", "phone_number_id": "9001", "templates": {}},
        "telephony": {"phone_number": "+34910000001"},
        "staff": [{"name": "Ana", "provider_id": "ana"}],
        "slots": {
            "max_options": 3,
            "slot_length_minutes": 60,
            "booking_horizon_days": 7,
            "display_format": "preset:es",
        },
        "plan": {
            "id": "es_whatsapp_30",
            "voice_minutes_per_month": 0,
            "whatsapp_followups_per_month": 30,
        },
    }
    data.update(overrides)
    return data


def meta_followup_tenant(
    tenant_id: str, provider: str, key_env: str, event_type: str
) -> dict[str, Any]:
    """Real Meta Cloud messaging plus a real calendar, all identifiers read from the env."""
    return base_tenant(
        tenant_id,
        calendar={
            "provider": provider,
            "api_key_env": key_env,
            "booking_email_domain": BOOKING_DOMAIN,
        },
        whatsapp={
            "provider": "meta_cloud",
            "phone_number_id": os.environ[PHONE_NUMBER_ID],
            "access_token_env": MESSAGING_TOKEN,
            "templates": {"missed_call_followup": os.environ[FOLLOWUP_TEMPLATE]},
        },
        staff=[{"name": "Ana", "provider_id": "ana", "event_type_id": event_type}],
    )


def write_tenant(directory: Path, data: Mapping[str, Any]) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{data['tenant_id']}.yml"
    path.write_text(yaml.safe_dump(dict(data), sort_keys=False, allow_unicode=True), "utf-8")
    return path


# --- Cal.com access probe and quiet cleanup -------------------------------------


def _append_access(report: Path, verdict: str) -> None:
    report.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with report.open("a", encoding="utf-8") as handle:
        handle.write(f"{stamp} calcom-api-access {verdict}\n")


def calcom_access_probe(report: Path = PROVIDER_ACCESS, client: httpx.Client | None = None) -> int:
    """One slots request; 401/403 records ``denied`` and skips, 2xx records ``allowed``."""
    env = require_env(CALENDAR_KEY, CALCOM_EVENT)
    start = datetime.now(tz=timezone.utc)
    params = {
        "eventTypeId": env[CALCOM_EVENT],
        "start": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "end": start.replace(year=start.year + 1).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "timeZone": "UTC",
    }
    headers = {
        "Authorization": f"Bearer {env[CALENDAR_KEY]}",
        "cal-api-version": CALCOM_SLOTS_VERSION,
    }
    status = (
        (client or httpx.Client(timeout=15))
        .get(f"{CALCOM_BASE}/slots", params=params, headers=headers)
        .status_code
    )
    if status in (401, 403):
        _append_access(report, f"denied HTTP {status}")
        pytest.skip(f"Cal.com API not available on this plan (HTTP {status})")
    assert 200 <= status < 300, f"unexpected Cal.com status {status}"
    _append_access(report, "allowed")
    return status


def cancel_quietly(cancel: Callable[[str], object], booking_id: str) -> None:
    """Run a provider cancel; a failure is a WARNING naming the booking, never an exception."""
    try:
        cancel(booking_id)
    except Exception as error:  # cleanup must never mask the test outcome
        log.warning("e2e cleanup: could not cancel booking %s (%s)", booking_id, error)
