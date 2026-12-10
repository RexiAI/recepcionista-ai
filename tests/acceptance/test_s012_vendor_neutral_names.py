"""Spec 012: vendor-neutral configuration names (AC-012-01 .. AC-012-17)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from app.core.config import Settings
from app.core.tenant_config import TenantConfig
from tests.support.deploy import DEPLOY_SECRETS, ROOT, vendor_violations
from tests.support.whatsapp import wa_app

OLD_PREFIX = "RECEPTIONIST_" + "META_"
OLD_CODE = "META_" + "NOT_CONFIGURED"
EXAMPLE = ROOT / "config/tenants/example.yml"
OPS = ROOT / "docs/operations"


def _text(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    for name in ("APP_SECRET", "VERIFY_TOKEN"):
        monkeypatch.delenv(f"RECEPTIONIST_MESSAGING_{name}", raising=False)
        monkeypatch.delenv(f"{OLD_PREFIX}{name}", raising=False)
    return monkeypatch


def test_s012_ac_012_01_app_secret_from_new_env(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("RECEPTIONIST_MESSAGING_APP_SECRET", "from-env")

    assert Settings(_env_file=None).messaging_app_secret == "from-env"


def test_s012_ac_012_02_verify_token_from_new_env(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("RECEPTIONIST_MESSAGING_VERIFY_TOKEN", "tok")

    assert Settings(_env_file=None).messaging_verify_token == "tok"


def test_s012_ac_012_03_old_names_are_not_read(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv(f"{OLD_PREFIX}APP_SECRET", "x")
    clean_env.setenv(f"{OLD_PREFIX}VERIFY_TOKEN", "y")

    settings = Settings(_env_file=None)

    assert settings.messaging_app_secret is None
    assert settings.messaging_verify_token is None
    assert [name for name in Settings.model_fields if "meta" in name] == []


def test_s012_ac_012_04_unconfigured_app_secret_answers_503(tmp_path: Path) -> None:
    with wa_app(tmp_path, app_secret=None) as rig:
        response = rig.client.post("/v1/webhooks/meta", content=b"{}")

    assert response.status_code == 503
    assert response.json()["code"] == "MESSAGING_NOT_CONFIGURED"


def test_s012_ac_012_05_unconfigured_verify_token_answers_503(tmp_path: Path) -> None:
    with wa_app(tmp_path, verify_token=None) as rig:
        response = rig.client.get(
            "/v1/webhooks/meta",
            params={"hub.mode": "subscribe", "hub.verify_token": "x", "hub.challenge": "1"},
        )

    assert response.status_code == 503
    assert response.json()["code"] == "MESSAGING_NOT_CONFIGURED"


def test_s012_ac_012_06_old_error_code_absent_from_app() -> None:
    hits = [p for p in (ROOT / "app").rglob("*.py") if OLD_CODE in p.read_text(encoding="utf-8")]

    assert hits == []


def test_s012_ac_012_07_deploy_secrets_use_new_fields() -> None:
    result = subprocess.run(
        [sys.executable, str(DEPLOY_SECRETS), "--tenants-dir", str(ROOT / "config/tenants")],
        capture_output=True,
        text=True,
        check=True,
    )
    names = result.stdout.split()

    assert "RECEPTIONIST_MESSAGING_APP_SECRET" in names
    assert "RECEPTIONIST_MESSAGING_VERIFY_TOKEN" in names
    assert [n for n in names if n.startswith(OLD_PREFIX)] == []


def test_s012_ac_012_08_env_artifacts_use_new_names() -> None:
    for relative in (".env.example", ".kamal/secrets"):
        text = _text(relative)
        assert "RECEPTIONIST_MESSAGING_VERIFY_TOKEN" in text
        assert "RECEPTIONIST_MESSAGING_APP_SECRET" in text
        assert OLD_PREFIX not in text


def test_s012_ac_012_09_tenant_example_uses_role_based_names() -> None:
    text = EXAMPLE.read_text(encoding="utf-8")

    for new in (
        "CALENDAR_API_KEY_EXAMPLE",
        "MESSAGING_ACCESS_TOKEN_EXAMPLE",
        "RECEPTIONIST_MESSAGING_APP_SECRET",
        "RECEPTIONIST_MESSAGING_VERIFY_TOKEN",
    ):
        assert new in text
    for old in (
        "CALCOM_API_KEY_EXAMPLE",
        "CALENDLY_PAT_EXAMPLE",
        "WHATSAPP_TOKEN_EXAMPLE",
        OLD_PREFIX,
    ):
        assert old not in text


def test_s012_ac_012_10_provider_identifiers_kept() -> None:
    text = EXAMPLE.read_text(encoding="utf-8")

    for kept in ("provider: calcom", "provider: calendly", "meta_cloud"):
        assert kept in text
    TenantConfig.model_validate(yaml.safe_load(text))


def _tracked_config_files() -> list[Path]:
    """Only git-tracked files: gitignored local secrets (model.local.env) are not repo content."""
    listed = subprocess.run(
        ["git", "ls-files", "-z", "config"], cwd=ROOT, capture_output=True, check=True
    ).stdout.decode()
    return [ROOT / name for name in listed.split("\0") if name and (ROOT / name).is_file()]


def _scan_targets() -> list[Path]:
    files = [ROOT / "app/core/config.py", ROOT / ".env.example", ROOT / ".kamal/secrets"]
    files += _tracked_config_files()
    files += sorted(OPS.glob("*.md"))
    return files


def test_s012_ac_012_11_repo_config_and_ops_docs_are_vendor_neutral() -> None:
    assert vendor_violations(_scan_targets()) == []


def test_s012_ac_012_12_calendar_vendor_words_detected(tmp_path: Path) -> None:
    first = tmp_path / "a.yml"
    second = tmp_path / "b.yml"
    first.write_text("k: CALCOM_API_KEY_X\n", encoding="utf-8")
    second.write_text("k: CALENDLY_PAT_X\n", encoding="utf-8")

    assert vendor_violations([first, second]) == [
        "a.yml: CALCOM_API_KEY_X",
        "b.yml: CALENDLY_PAT_X",
    ]


def test_s012_ac_012_13_lowercase_identifiers_not_flagged(tmp_path: Path) -> None:
    sample = tmp_path / "c.yml"
    sample.write_text(
        "provider: calcom\nprovider: meta_cloud\npath: /v1/webhooks/meta\n", encoding="utf-8"
    )

    assert vendor_violations([sample]) == []


def test_s012_ac_012_14_env_reference_lists_new_names() -> None:
    section = _text("docs/operations/puesta-en-marcha.md").split("## Variables de entorno")[1]
    section = section.split("\n## ")[0]

    for row in ("RECEPTIONIST_MESSAGING_VERIFY_TOKEN", "RECEPTIONIST_MESSAGING_APP_SECRET"):
        line = next(item for item in section.splitlines() if row in item)
        assert "MESSAGING_NOT_CONFIGURED" in line


def test_s012_ac_012_15_breaking_changes_record_spec_012() -> None:
    section = _text("docs/operations/puesta-en-marcha.md").split("## Cambios incompatibles")[1]
    rows = " ".join(r for r in section.splitlines() if r.startswith("| 012 |"))

    for name in (
        "RECEPTIONIST_MESSAGING_VERIFY_TOKEN",
        "RECEPTIONIST_MESSAGING_APP_SECRET",
        "MESSAGING_NOT_CONFIGURED",
    ):
        assert name in rows


def test_s012_ac_012_16_client_guide_uses_role_based_names() -> None:
    text = _text("docs/operations/datos-del-cliente.md")

    for new in (
        "CALENDAR_API_KEY_PELUQUERIA_LOLA",
        "MESSAGING_ACCESS_TOKEN_PELUQUERIA_LOLA",
        "CALENDAR_API_KEY_ACME",
    ):
        assert new in text
    assert "CALCOM_API_KEY_" not in text
    assert "META_TOKEN_" not in text


def test_s012_ac_012_17_old_names_absent_outside_history() -> None:
    tracked = subprocess.run(
        ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.splitlines()
    skipped = ("docs/changes/", "docs/research/", "specs/")
    hits = []
    for name in tracked:
        path = ROOT / name
        if (
            name.startswith(skipped)
            or not path.is_file()
            or name.endswith(".py")
            and "tests/" in name
        ):
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if OLD_PREFIX in text or OLD_CODE in text:
            hits.append(name)

    assert hits == []


def test_s012_ci_checkout_fetches_standards_submodule() -> None:
    workflow = yaml.safe_load(_text(".github/workflows/ci-python.yml"))
    missing = []
    for job_name, job in workflow["jobs"].items():
        steps = job.get("steps", [])
        if not any("pytest" in str(step.get("run", "")) for step in steps):
            continue
        for step in steps:
            if str(step.get("uses", "")).startswith("actions/checkout@"):
                if step.get("with", {}).get("submodules") not in (True, "true", "recursive"):
                    missing.append(job_name)

    assert missing == []
