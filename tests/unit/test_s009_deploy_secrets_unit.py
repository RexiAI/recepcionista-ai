"""Unit tests for scripts/deploy_secrets.py internals and the committed secret wiring."""

from __future__ import annotations

import re
from pathlib import Path

from tests.acceptance.test_s009_ac_009_deploy_secrets import PLATFORM
from tests.support.deploy import read_text, run_secrets_script


def test_s009_missing_tenants_dir_fails_naming_it(tmp_path: Path) -> None:
    result = run_secrets_script(tmp_path / "absent")

    assert result.returncode != 0
    assert "absent" in result.stderr


def test_s009_tenant_file_must_be_a_mapping(tmp_path: Path) -> None:
    (tmp_path / "acme.yml").write_text("- just\n- a list\n", encoding="utf-8")

    result = run_secrets_script(tmp_path)

    assert result.returncode != 0
    assert "acme.yml" in result.stderr


def test_s009_env_refs_found_in_nested_lists(tmp_path: Path) -> None:
    (tmp_path / "acme.yml").write_text(
        "tenant_id: acme\nstaff:\n  - name: a\n    token_env: STAFF_TOKEN_A\n", encoding="utf-8"
    )

    result = run_secrets_script(tmp_path)

    assert "STAFF_TOKEN_A" in result.stdout.split()


def test_s009_non_string_env_value_fails(tmp_path: Path) -> None:
    (tmp_path / "acme.yml").write_text("tenant_id: acme\nx_env: 12\n", encoding="utf-8")

    result = run_secrets_script(tmp_path)

    assert result.returncode != 0
    assert "x_env" in result.stderr


def test_s009_tenants_dir_defaults_to_env_variable(tmp_path: Path) -> None:
    (tmp_path / "acme.yml").write_text("tenant_id: acme\nx_env: FROM_ENV_DIR\n", encoding="utf-8")

    result = run_secrets_script(None, extra_env={"RECEPTIONIST_TENANTS_DIR": str(tmp_path)})

    assert "FROM_ENV_DIR" in result.stdout.split()


def test_s009_kamal_secrets_maps_every_platform_secret_and_registry_token() -> None:
    mapped = dict(re.findall(r"^([A-Z][A-Z0-9_]+)=(.*)$", read_text(".kamal/secrets"), re.M))

    assert all(mapped.get(name) == f"${name}" for name in [*PLATFORM, "REGISTRY_TOKEN"])
    assert all(value == f"${name}" for name, value in mapped.items())


def test_s009_workflow_passes_every_platform_secret_to_the_deploy_step() -> None:
    workflow = read_text(".github/workflows/deploy.yml")

    assert all(f"secrets.{name}" in workflow for name in PLATFORM)
