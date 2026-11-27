"""Acceptance tests for spec 009 AC-006-01 .. AC-006-05 and AC-009-16."""

from __future__ import annotations

import re

from tests.support.deploy import IDENTIFIER, ROLE_DEPLOY_VARS, read_text

SECTIONS = (
    "First deploy",
    "Adding a tenant",
    "Rollback",
    "Backups and restore",
    "Server backups",
    "WebSocket / voice",
)


def section(title: str) -> str:
    text = read_text("docs/runbooks/deploy.md")
    match = re.search(rf"^#{{2,3}} {re.escape(title)}\s*$(.*?)(?=^#{{1,3}} |\Z)", text, re.M | re.S)
    assert match, f"missing section {title!r}"
    return match.group(1)


def test_s009_ac_006_01_required_sections_present() -> None:
    headings = re.findall(r"^#{1,3} (.+?)\s*$", read_text("docs/runbooks/deploy.md"), re.M)

    assert all(title in headings for title in SECTIONS)


def test_s009_ac_006_02_adding_a_tenant_needs_no_rebuild() -> None:
    body = section("Adding a tenant")

    assert "/srv/recepcionista/tenants/" in body
    assert "scripts/deploy_secrets.py" in body
    assert "kamal deploy" in body or "kamal app boot" in body
    assert "docker build" not in body


def test_s009_ac_006_03_rollback_command() -> None:
    assert "kamal rollback" in section("Rollback")


def test_s009_ac_006_04_restore_tested_and_recorded() -> None:
    body = section("Backups and restore")

    assert "restore-sqlite.sh" in body
    assert re.search(r"cron|accessory", body)
    assert re.search(r"daily|once a day|every day", body, re.I)
    assert "30" in body
    assert re.search(r"Test restore.*\d{4}-\d{2}-\d{2}.*\b(ok|passed)\b", body, re.I | re.S)


def test_s009_ac_006_05_provider_backups_and_remote_setup() -> None:
    body = section("Server backups")

    assert re.search(r"\b7\b", body)
    assert "console" in body
    assert "rclone config" in body
    assert "BACKUP_REMOTE" in body


def test_s009_ac_009_16_variables_documented_by_role() -> None:
    text = read_text("docs/runbooks/deploy.md")
    spans = re.findall(r"`([^`]+)`", text)
    names = {n for span in spans for n in IDENTIFIER.findall(span) if "_" in n}

    assert names
    assert all(n.startswith("RECEPTIONIST_") or n in ROLE_DEPLOY_VARS for n in names), names
    assert "docs/operations/puesta-en-marcha.md" in text
    assert "Variables de entorno" in text


def test_s009_runbook_documents_the_websocket_timeouts() -> None:
    body = section("WebSocket / voice")

    assert "3600" in body
    assert "/v1/voice/media-stream" in body
