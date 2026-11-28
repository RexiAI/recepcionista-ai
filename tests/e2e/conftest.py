"""Fixtures of the E2E suite (spec 008): run id, live server, Cal.com probe, cancel-on-teardown."""

from __future__ import annotations

import secrets
from collections.abc import Generator, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from argon2 import PasswordHasher

from tests.e2e.harness import (
    SERVER_LOGS,
    base_tenant,
    calcom_access_probe,
    launch,
    new_run_id,
    server_env,
    uvicorn_command,
    write_tenant,
)
from tests.support.readiness import listening_socket, url_for

ADMIN_TENANT = "e2eadmin"
ADMIN_HASH_VAR = "E2E_ADMIN_PASSWORD_HASH"


@dataclass(frozen=True)
class LiveServer:
    base_url: str
    tenant_id: str
    tenant_file: Path
    password: str
    session_secret: str


@pytest.fixture
def run_id() -> str:
    return new_run_id()


@pytest.fixture(scope="session")
def live_server(tmp_path_factory: pytest.TempPathFactory) -> Iterator[LiveServer]:
    """uvicorn on a free port with its own tmp DB and tenants dir, ready once /health is 200."""
    tmp = tmp_path_factory.mktemp("live")
    password, secret = secrets.token_urlsafe(12), secrets.token_urlsafe(24)
    data = base_tenant(ADMIN_TENANT, admin={"password_hash_env": ADMIN_HASH_VAR})
    tenant_file = write_tenant(tmp / "tenants", data)
    env = server_env(
        tmp,
        {
            ADMIN_HASH_VAR: PasswordHasher().hash(password),
            "RECEPTIONIST_ADMIN_SESSION_SECRET": secret,
        },
    )
    with listening_socket() as sock:
        base = url_for(sock)
        with launch(
            uvicorn_command(sock),
            env,
            f"{base}/health",
            tmp / "server.log",
            pass_fds=(sock.fileno(),),
        ):
            yield LiveServer(base, ADMIN_TENANT, tenant_file, password, secret)


@pytest.fixture(scope="session")
def calcom_access() -> int:
    """Skips every Cal.com test when the plan denies the API; records the verdict once."""
    return calcom_access_probe()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(
    item: pytest.Item, call: pytest.CallInfo[None]
) -> Generator[None, Any, None]:
    """Attach the server log path to a failed test's report."""
    outcome = yield
    report = outcome.get_result()
    if report.failed and SERVER_LOGS:
        report.sections.append(("e2e server log", str(SERVER_LOGS[-1])))
