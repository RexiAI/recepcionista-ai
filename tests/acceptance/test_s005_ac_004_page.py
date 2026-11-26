"""Spec 005 AC-004 — admin settings page."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.api.admin_pages import STYLE
from app.domain.admin_catalog import EN, ES, SUPPORTED
from tests.support.admin import AdminRig, admin_rig, tenant_yaml

PAGE = "/v1/admin/acme"


def page(rig: AdminRig) -> str:
    rig.login()
    html: str = rig.client.get(PAGE).text
    return html


def test_s005_ac_004_01_current_values_rendered(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        html = page(rig)

    assert 'name="max_options"' in html and 'value="5"' in html
    assert 'name="display_format"' in html and 'value="preset:es"' in html
    assert 'value="juan" checked' in html
    assert 'value="ana"' in html and 'value="ana" checked' not in html
    assert '<option value="whatsapp_followup" selected>' in html


def test_s005_ac_004_02_contact_mode_read_only_without_voice_minutes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        html = page(rig)

    select = re.search(r"<select[^>]*name=\"contact_mode\"[^>]*>", html)
    assert select is not None and "disabled" in select.group(0)
    assert "ai_voice" not in html


def test_s005_ac_004_03_contact_mode_editable_with_voice_plan(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    texts = {"acme": tenant_yaml(voice_minutes=90, with_voice=True)}
    with admin_rig(tmp_path, monkeypatch, texts) as rig:
        html = page(rig)

    select = re.search(r"<select[^>]*name=\"contact_mode\"[^>]*>", html)
    assert select is not None and "disabled" not in select.group(0)
    assert 'value="ai_voice"' in html and 'value="whatsapp_followup"' in html


def test_s005_ac_004_04_no_secrets_or_routing_keys_exposed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        html = page(rig)

    for forbidden in ("_env", "ACME_ADMIN_HASH", "+34", "phone_number", "in_memory", "plan"):
        assert forbidden not in html
    assert 'name="admin' not in html and 'name="tenant_id"' not in html


def test_s005_ac_004_05_staff_names_escaped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    texts = {"acme": tenant_yaml(staff=(("<b>X</b>", "x", True),))}
    with admin_rig(tmp_path, monkeypatch, texts) as rig:
        html = page(rig)

    assert "&lt;b&gt;X&lt;/b&gt;" in html and "<b>X</b>" not in html


def test_s005_ac_004_06_touch_targets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        login = rig.client.get("/v1/admin/acme/login").text
        settings = page(rig)

    rule = STYLE.split("{")[0]
    assert all(tag in rule.split(",") for tag in ("input", "select", "button", "a", "label"))
    assert "min-height:44px" in STYLE and "min-width:44px" in STYLE
    for html in (login, settings):
        assert '<meta name="viewport" content="width=device-width, initial-scale=1">' in html
        assert re.search(r"<[a-z]+[^>]*\sstyle=", html) is None


def test_s005_ac_004_07_spanish_ui(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with admin_rig(tmp_path, monkeypatch, {"acme": tenant_yaml(locale="es-ES")}) as rig:
        html = page(rig)
        saved = rig.save(
            {"max_options": "4", "display_format": "preset:es", "visible_staff": "juan"}
        )

    assert ES.max_options in html and ES.save in html
    assert "Reinicio necesario para aplicar los cambios" in saved.text


def test_s005_ac_004_08_english_fallback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with admin_rig(tmp_path, monkeypatch, {"acme": tenant_yaml(locale="fr-FR")}) as rig:
        html = page(rig)

    assert EN.max_options in html and ES.max_options not in html


def test_s005_ac_004_09_catalog_parity() -> None:
    assert set(vars(ES)) == set(vars(EN)) == set(vars(SUPPORTED["es"]))
