"""Acceptance tests for spec 009 AC-009-17 .. AC-009-27 — deploy secret list and vendor scan."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path
from types import ModuleType

import pytest
import yaml

from tests.support.deploy import (
    DEPLOY_SECRETS,
    ROOT,
    read_text,
    run_secrets_script,
    vendor_violations,
)

PLATFORM = [
    "RECEPTIONIST_ADMIN_SESSION_SECRET",
    "RECEPTIONIST_MESSAGING_APP_SECRET",
    "RECEPTIONIST_MESSAGING_VERIFY_TOKEN",
    "RECEPTIONIST_TELEPHONY_AUTH_TOKEN",
    "RECEPTIONIST_WEBHOOK_SECRET",
]
NON_SECRET = [
    "RECEPTIONIST_PUBLIC_BASE_URL",
    "RECEPTIONIST_VOICE_MEDIA_STREAM_URL",
    "RECEPTIONIST_DATABASE_URL",
    "RECEPTIONIST_TENANTS_DIR",
    "RECEPTIONIST_MESSAGE_LOG_RETENTION_DAYS",
]
ARTIFACTS = [
    "Dockerfile",
    "config/deploy.yml",
    ".kamal/secrets",
    ".github/workflows/deploy.yml",
    "scripts/deploy_secrets.py",
    "scripts/deploy-guard.sh",
    "scripts/backup-sqlite.sh",
    "scripts/restore-sqlite.sh",
    "scripts/smoke-deploy.sh",
    ".env.example",
    "docs/runbooks/deploy.md",
]


def tenants(tmp_path: Path, files: dict[str, str]) -> Path:
    directory = tmp_path / "tenants"
    directory.mkdir()
    for name, body in files.items():
        (directory / name).write_text(body, encoding="utf-8")
    return directory


def lines(result_stdout: str) -> list[str]:
    return result_stdout.splitlines()


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("deploy_secrets", DEPLOY_SECRETS)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_s009_ac_009_17_platform_secrets_from_settings(tmp_path: Path) -> None:
    result = run_secrets_script(tenants(tmp_path, {}))

    assert result.returncode == 0, result.stderr
    assert lines(result.stdout) == PLATFORM


def test_s009_ac_009_18_tenant_env_refs_included_and_deduplicated(tmp_path: Path) -> None:
    acme = (
        "tenant_id: acme\n"
        "voice:\n  selfhosted:\n"
        "    stt:\n      api_key_env: RECEPTIONIST_STT_API_KEY\n"
        "    telephony:\n      auth_token_env: RECEPTIONIST_TELEPHONY_AUTH_TOKEN\n"
    )
    beta = "tenant_id: beta\ncalendar:\n  api_key_env: CALENDAR_API_KEY_BETA\n"

    result = run_secrets_script(tenants(tmp_path, {"acme.yml": acme, "beta.yml": beta}))

    names = lines(result.stdout)
    assert result.returncode == 0, result.stderr
    assert "RECEPTIONIST_STT_API_KEY" in names
    assert "CALENDAR_API_KEY_BETA" in names
    assert names.count("RECEPTIONIST_TELEPHONY_AUTH_TOKEN") == 1
    assert names == sorted(set(names))


def test_s009_ac_009_19_example_yml_is_ignored(tmp_path: Path) -> None:
    example = read_text("config/tenants/example.yml")

    result = run_secrets_script(tenants(tmp_path, {"example.yml": example}))

    assert lines(result.stdout) == PLATFORM


def test_s009_ac_009_20_non_secret_settings_excluded(tmp_path: Path) -> None:
    result = run_secrets_script(tenants(tmp_path, {}))

    assert not set(NON_SECRET) & set(lines(result.stdout))


def test_s009_ac_009_21_unclassified_settings_field_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    script = load_script()
    monkeypatch.setattr(script, "settings_field_names", lambda: [*script.ALL_FIELDS, "new_thing"])

    code = script.main(["--tenants-dir", str(tenants(tmp_path, {}))])

    assert code != 0
    assert "new_thing" in capsys.readouterr().err


def test_s009_ac_009_22_invalid_env_value_fails(tmp_path: Path) -> None:
    acme = "tenant_id: acme\ncalendar:\n  api_key_env: bad-name\n"

    result = run_secrets_script(tenants(tmp_path, {"acme.yml": acme}))

    assert result.returncode != 0
    assert "acme.yml" in result.stderr
    assert "calendar.api_key_env" in result.stderr


def test_s009_ac_009_23_malformed_yaml_fails(tmp_path: Path) -> None:
    result = run_secrets_script(tenants(tmp_path, {"acme.yml": "tenant_id: [unclosed"}))

    assert result.returncode != 0
    assert "acme.yml" in result.stderr


def test_s009_ac_009_24_env_example_covers_platform_secrets() -> None:
    values = dict(
        re.findall(r"^([A-Z][A-Z0-9_]+)=(.*)$", read_text(".env.example"), flags=re.MULTILINE)
    )

    assert all(values.get(name) == "" for name in PLATFORM)


def active_env_names(node: object) -> set[str]:
    if isinstance(node, dict):
        direct = {str(v) for k, v in node.items() if str(k).endswith("_env")}
        return direct.union(*(active_env_names(v) for v in node.values()))
    if isinstance(node, list):
        return set().union(*(active_env_names(v) for v in node))
    return set()


def test_s009_ac_009_24_env_example_lists_example_yml_active_env_names() -> None:
    declared = set(re.findall(r"^([A-Z][A-Z0-9_]+)=", read_text(".env.example"), re.MULTILINE))
    example = yaml.safe_load(read_text("config/tenants/example.yml"))

    assert active_env_names(example) <= declared


def test_s009_ac_009_25_no_vendor_named_variables_in_deployment_artifacts() -> None:
    files = [ROOT / name for name in ARTIFACTS]

    assert [f for f in files if not f.exists()] == []
    assert vendor_violations(files) == []


def test_s009_ac_009_26_vendor_scan_detects_a_violation(tmp_path: Path) -> None:
    artifact = tmp_path / "deploy.yml"
    artifact.write_text("env:\n  TWILIO_AUTH_TOKEN: x\n", encoding="utf-8")

    assert vendor_violations([artifact]) == ["deploy.yml: TWILIO_AUTH_TOKEN"]


def test_s009_ac_009_27_canonical_settings_names_are_allowed(tmp_path: Path) -> None:
    artifact = tmp_path / ".env.example"
    artifact.write_text(
        "RECEPTIONIST_MESSAGING_APP_SECRET=\nSHA: ${GITHUB_SHA}\nRUNNER_TEMP=x\n", encoding="utf-8"
    )

    assert vendor_violations([artifact]) == []


def test_s009_vendor_scan_matches_b2_as_whole_word_only(tmp_path: Path) -> None:
    artifact = tmp_path / "x.sh"
    artifact.write_text("AB2C=1\nREMOTE_B2_KEY=1\n", encoding="utf-8")

    assert vendor_violations([artifact]) == ["x.sh: REMOTE_B2_KEY"]
