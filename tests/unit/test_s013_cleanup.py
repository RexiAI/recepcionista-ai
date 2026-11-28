"""Spec 013 acceptance: role-based names, safe log values, ruff target, test-quality renames."""

from __future__ import annotations

import ast
import logging
import re
import shutil
import subprocess
import sys
import tomllib
import unicodedata
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.adapters.voice.selfhosted import media_pipeline
from app.core import webhook_signatures
from app.core.logging import safe_log_value
from app.core.tenant_factories import default_factories
from app.services.admin_auth import COOKIE_NAME
from tests.support.admin import admin_rig
from tests.support.calendar_stubs import provider_tenant
from tests.support.whatsapp import meta_payload, post_meta, wa_app

ROOT = Path(__file__).resolve().parents[2]
VENDOR_NAMES = re.compile(
    r"\bTWILIO_SAMPLE_RATE|\bMETA_PREFIX|\bTWILIO_TOKEN|\bCALCOM_(EVENT_TYPE|SLOTS_OK|BOOKING_OK)"
)


def _ci_workflow() -> str:
    return (ROOT / ".github/workflows/ci-python.yml").read_text(encoding="utf-8")


def _pyproject_text() -> str:
    return (ROOT / "pyproject.toml").read_text(encoding="utf-8")


def test_s013_ac_013_01_mypy_command_in_ci_covers_tests() -> None:
    text = _ci_workflow()
    assert "uv run mypy --strict app tests" in text


def test_s013_ac_013_02_ci_typecheck_step_command() -> None:
    lines = _ci_workflow().splitlines()
    assert "      - run: uv run mypy --strict app tests" in lines


def test_s013_ac_013_04_telephony_sample_rate() -> None:
    assert media_pipeline.TELEPHONY_SAMPLE_RATE == 8000
    assert not hasattr(media_pipeline, "TWILIO_SAMPLE_RATE")


def test_s013_ac_013_05_signature_prefix() -> None:
    assert webhook_signatures.SIGNATURE_PREFIX == "sha256="
    assert not hasattr(webhook_signatures, "META_PREFIX")


def test_s013_ac_013_06_no_vendor_named_constants_remain() -> None:
    offenders = [
        str(p)
        for base in ("app", "tests")
        for p in (ROOT / base).rglob("*.py")
        if p.name != "test_s013_cleanup.py" and VENDOR_NAMES.search(p.read_text(encoding="utf-8"))
    ]
    assert offenders == []


def test_s013_ac_013_08_control_characters_neutralised() -> None:
    assert safe_log_value("123\r\nFAKE LOG\x1b[0m") == "123??FAKE LOG?[0m"


def test_s013_ac_013_09_length_capped_at_64() -> None:
    assert safe_log_value("9" * 100) == "9" * 64 + "…"


def test_s013_ac_013_10_exactly_64_untouched() -> None:
    assert safe_log_value("a" * 64) == "a" * 64


def test_s013_ac_013_11_empty_value() -> None:
    assert safe_log_value("") == ""


@given(st.text())
def test_s013_ac_013_13_output_has_no_control_chars_and_is_bounded(value: str) -> None:
    result = safe_log_value(value)
    assert len(result) <= 65
    assert all(unicodedata.category(c) != "Cc" for c in result)


_PRINTABLE_ASCII_SHORT = st.text(
    alphabet=st.characters(min_codepoint=0x20, max_codepoint=0x7E), max_size=64
)


@given(st.text())
def test_s013_property_safe_log_value_is_clean_bounded_and_idempotent(value: str) -> None:
    result = safe_log_value(value)
    assert len(result) <= 64 + 1
    assert all(unicodedata.category(c) != "Cc" and c not in "\r\n" for c in result)
    assert safe_log_value(result, limit=len(result)) == result


@given(_PRINTABLE_ASCII_SHORT)
def test_s013_property_printable_ascii_within_limit_is_unchanged(value: str) -> None:
    assert safe_log_value(value) == value


def test_s013_ac_013_14_ruff_target_py311() -> None:
    data = tomllib.loads(_pyproject_text())
    assert data["tool"]["ruff"]["target-version"] == "py311"


def test_s013_ac_013_16_up042_ignored_with_spec_comment() -> None:
    text = _pyproject_text()
    data = tomllib.loads(text)
    assert "UP042" in data["tool"]["ruff"]["lint"]["ignore"]
    assert "spec 013" in text


def test_s013_ac_013_19_no_phantom_s010_scenario_ids() -> None:
    sources = "\n".join(
        p.read_text(encoding="utf-8")
        for p in (ROOT / "tests").rglob("*.py")
        if p.name != "test_s013_cleanup.py"
    )
    assert not re.search(r"def test_s010_ac_001_03|def test_s010_ac_004_03", sources)
    assert "def test_s010_slow_ttft_documents_the_groq_option" in sources
    assert "def test_s010_no_provider_branching_in_selection" in sources


def test_s013_ac_013_18_csrf_rejects_non_ascii_without_raising() -> None:
    from tests.property.test_s005_admin_properties import AUTH, SESSION

    assert SESSION is not None
    assert AUTH.valid_csrf(SESSION, "tökén-ñ") is False


def test_s013_ac_013_12_unknown_phone_number_id_is_logged_safely(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with wa_app(tmp_path) as rig, caplog.at_level(logging.WARNING):
        response = post_meta(rig.client, meta_payload(phone_number_id="999\nINJECTED"))

    messages = [r.getMessage() for r in caplog.records if "unknown whatsapp" in r.getMessage()]
    assert response.status_code == 200
    assert len(messages) == 1
    assert "999?INJECTED" in messages[0] and "\n" not in messages[0]


TASK1_FILES = (
    "tests/unit/test_s008_workflow.py",
    "tests/unit/test_s008_repo_hygiene.py",
    "tests/acceptance/test_s007_ac_008_web_inbox.py",
    "tests/acceptance/test_s005_ac_005_save.py",
    "tests/unit/selfhosted/test_s010_session_unit.py",
    "tests/unit/test_s008_e2e_harness.py",
)


def _has_assert(node: ast.AST) -> bool:
    return any(isinstance(n, ast.Assert) for n in ast.walk(node))


@pytest.mark.parametrize("relative", TASK1_FILES)
def test_s013_ac_013_03_type_only_edits_leave_every_test_asserting(relative: str) -> None:
    tree = ast.parse((ROOT / relative).read_text(encoding="utf-8"))
    tests = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]
    assert tests
    assert [t.name for t in tests if not _has_assert(t)] == []


def test_s013_ac_013_07_calcom_provider_key_still_selects_the_calcom_adapter(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.adapters.calendar.calcom import CalcomCalendarGateway

    monkeypatch.setenv("CALENDAR_API_KEY_ACME", "k")
    factory = default_factories().calendar

    assert factory.is_registered("calcom")
    assert isinstance(factory.build(provider_tenant("calcom")), CalcomCalendarGateway)


def test_s013_ac_013_15_ruff_check_and_format_are_clean() -> None:
    ruff = shutil.which("ruff", path=str(Path(sys.executable).parent))
    if ruff is None:
        pytest.skip("ruff binary not found in the interpreter's venv")
    for args in (["check", "."], ["format", "--check", "."]):
        done = subprocess.run([ruff, *args], cwd=ROOT, capture_output=True, text=True, check=False)
        assert done.returncode == 0, done.stdout + done.stderr


def test_s013_ac_013_17_logout_expires_the_admin_session_cookie(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        rig.login()
        logout = rig.client.post("/v1/admin/acme/logout", headers={"origin": "https://testserver"})
        after = rig.client.get("/v1/admin/acme")

    cookie = logout.headers["set-cookie"].lower()
    assert logout.status_code == 303
    assert cookie.startswith(f"{COOKIE_NAME}=")
    assert "max-age=0" in cookie or "expires=thu, 01 jan 1970" in cookie
    assert after.status_code == 303
