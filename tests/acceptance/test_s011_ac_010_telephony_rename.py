"""Spec 011 Task 10: spec-006 telephony names renamed (setting, env var, API error code)."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.core.config import Settings
from tests.support.whatsapp import CALLER, OWNER, TELEPHONY_NUMBER, post_twilio, wa_app

ROOT = Path(__file__).resolve().parents[2]
VOICE = "/v1/webhooks/twilio/voice"
NEW_ENV = "RECEPTIONIST_TELEPHONY_AUTH_TOKEN"
# Old names are assembled so this file does not contain them (AC-011-47 greps tests/).
OLD_ENV = "RECEPTIONIST_" + "TWILIO_AUTH_TOKEN"
OLD_CODE = "TWILIO_" + "NOT_CONFIGURED"
OLD_FIELD = "twilio_" + "auth_token"


def test_s011_ac_011_43_setting_read_from_new_env_var(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(NEW_ENV, "tok")
    assert Settings(_env_file=None).telephony_auth_token == "tok"


def test_s011_ac_011_44_old_env_var_no_longer_read(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(NEW_ENV, raising=False)
    monkeypatch.setenv(OLD_ENV, "tok")
    settings = Settings(_env_file=None)
    assert settings.telephony_auth_token is None
    assert not hasattr(settings, OLD_FIELD)


def test_s011_ac_011_45_unconfigured_webhook_returns_new_error_code(tmp_path: Path) -> None:
    with wa_app(tmp_path, twilio_token=None) as rig:
        response = post_twilio(rig.client, VOICE, {"To": TELEPHONY_NUMBER, "From": CALLER})
    assert response.status_code == 503
    assert "TELEPHONY_NOT_CONFIGURED" in response.text
    assert OLD_CODE not in response.text


def test_s011_ac_011_46_signature_verified_with_renamed_setting(tmp_path: Path) -> None:
    params = {"To": TELEPHONY_NUMBER, "From": CALLER}
    with wa_app(tmp_path, twilio_token="tok") as rig:
        accepted = post_twilio(rig.client, VOICE, params, token="tok")
        rejected = post_twilio(rig.client, VOICE, params, token="other")
    assert accepted.status_code == 200
    assert OWNER in accepted.text
    assert rejected.status_code == 403


def _scanned_files() -> list[Path]:
    roots = [ROOT / "app", ROOT / "config", ROOT / "tests", ROOT / "docs"]
    files = [p for r in roots for p in r.rglob("*") if p.is_file() and p.suffix != ".pyc"]
    files += [ROOT / "README.md", ROOT / ".env.example"]
    skipped = (ROOT / "docs/changes", ROOT / "docs/research")
    return [p for p in files if not any(s in p.parents for s in skipped)]


def test_s011_ac_011_47_old_names_gone_and_new_name_documented() -> None:
    old = (OLD_ENV, OLD_CODE, OLD_FIELD)
    hits = [
        f"{p.relative_to(ROOT)}: {name}"
        for p in _scanned_files()
        for name in old
        if name in p.read_text(encoding="utf-8", errors="ignore")
    ]
    assert hits == []
    for doc in (ROOT / ".env.example", ROOT / "config/tenants/example.yml"):
        assert NEW_ENV in doc.read_text(encoding="utf-8")
