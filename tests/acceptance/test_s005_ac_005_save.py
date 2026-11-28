"""Spec 005 AC-005 — save settings to the tenant YAML."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

from app.domain.admin_catalog import EN, ES, AdminStrings
from tests.support.admin import AdminRig, admin_rig, tenant_yaml

VALID = {"max_options": "8", "display_format": "preset:us", "visible_staff": ["juan"]}


def rig_logged_in(rig: AdminRig) -> AdminRig:
    rig.login()
    return rig


def test_s005_ac_005_01_valid_save_writes_file_not_running_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        rig_logged_in(rig)
        response = rig.save(VALID)
        data = yaml.safe_load(rig.text())
        running = rig.client.app.state.container.tenants.by_tenant_id("acme").config  # type: ignore[attr-defined]

    assert response.status_code == 200 and EN.restart_notice in response.text
    assert data["slots"]["max_options"] == 8 and data["slots"]["display_format"] == "preset:us"
    assert running.slots.max_options == 5 and running.slots.display_format == "preset:es"


def test_s005_ac_005_02_unedited_keys_and_comments_preserved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        rig_logged_in(rig)
        before = rig.text()
        rig.save({**VALID, "max_options": "6"})
        after = rig.text()

    old, new = yaml.safe_load(before), yaml.safe_load(after)
    assert "# owner contact\nowner_phone" in after and "# keep small" in after
    assert list(old) == list(new)
    assert {k: v for k, v in old.items() if k != "slots"} == {
        k: v for k, v in new.items() if k != "slots"
    }
    assert new["slots"]["max_options"] == 6
    assert new["slots"]["slot_length_minutes"] == old["slots"]["slot_length_minutes"]


def test_s005_ac_005_03_invalid_value_leaves_file_untouched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        rig_logged_in(rig)
        before = rig.file().read_bytes()
        response = rig.save({**VALID, "max_options": "11"})
        after = rig.file().read_bytes()

    assert response.status_code == 422 and 'data-field="max_options"' in response.text
    assert after == before


def test_s005_ac_005_04_invalid_custom_template_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        rig_logged_in(rig)
        before = rig.file().read_bytes()
        response = rig.save({**VALID, "display_format": "{staff} {hour}"})
        after = rig.file().read_bytes()

    assert response.status_code == 422 and 'data-code="INVALID_TEMPLATE"' in response.text
    assert after == before


def test_s005_ac_005_05_ai_voice_not_allowed_by_plan(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        rig_logged_in(rig)
        before = rig.file().read_bytes()
        response = rig.save({**VALID, "contact_mode": "ai_voice"})
        after = rig.file().read_bytes()

    assert response.status_code == 422 and 'data-field="contact_mode"' in response.text
    assert after == before


@pytest.mark.parametrize("field", ["owner_phone", "admin.password_hash_env"])
def test_s005_ac_005_06_non_editable_field_refused(
    field: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        rig_logged_in(rig)
        before = rig.file().read_bytes()
        response = rig.save({**VALID, field: "+15550000000"})
        after = rig.file().read_bytes()

    assert response.status_code == 400 and response.json()["code"] == "UNKNOWN_FIELD"
    assert after == before


def test_s005_ac_005_07_hiding_all_staff_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        rig_logged_in(rig)
        before = rig.file().read_bytes()
        response = rig.save({"max_options": "5", "display_format": "preset:es"})
        after = rig.file().read_bytes()

    assert response.status_code == 422 and 'data-field="staff"' in response.text
    assert after == before


def test_s005_ac_005_08_csrf_and_origin_enforced(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        rig_logged_in(rig)
        stale = rig.csrf()
        rig.login()
        before = rig.file().read_bytes()
        responses: list[Any] = [
            rig.client.post("/v1/admin/acme", data=VALID, headers={"origin": "https://testserver"}),
            rig.save(VALID, csrf=stale),
            rig.save(VALID, origin="https://evil.example"),
            rig.save(VALID, origin=None),
        ]
        after = rig.file().read_bytes()

    assert [r.status_code for r in responses] == [403, 403, 403, 403]
    assert after == before


def test_s005_ac_005_09_atomic_write(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_: object) -> None:
        raise OSError("disk full")

    with admin_rig(tmp_path, monkeypatch) as rig:
        rig_logged_in(rig)
        before = rig.file().read_bytes()
        monkeypatch.setattr("app.services.admin_settings.os.replace", broken)
        response = rig.save(VALID)
        after = rig.file().read_bytes()
        leftovers = sorted(p.name for p in rig.directory.iterdir())

    assert response.status_code == 500 and EN.err_save_failed in response.text
    assert "disk full" not in response.text
    assert after == before and leftovers == ["acme.yml", "noadm.yml"]


def test_s005_ac_005_10_restart_notice_persists_until_restart(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        rig_logged_in(rig)
        before = rig.client.get("/v1/admin/acme").text
        rig.save(VALID)
        page = rig.client.get("/v1/admin/acme").text

    assert EN.restart_notice not in before
    assert EN.restart_notice in page and 'value="8"' in page and 'value="preset:us"' in page


def test_s005_ac_005_11_row_title_over_limit_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    texts = {"acme": tenant_yaml(staff=(("Maximiliano", "max", True),))}
    with admin_rig(tmp_path, monkeypatch, texts) as rig:
        rig_logged_in(rig)
        before = rig.file().read_bytes()
        response = rig.save({**VALID, "visible_staff": ["max"]})
        after = rig.file().read_bytes()

    assert response.status_code == 422 and 'data-code="ROW_TITLE_TOO_LONG"' in response.text
    assert after == before


def test_s005_ac_005_12_making_long_named_staff_visible_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    staff = (("Juan", "juan", True), ("Maximiliano", "max", False))
    texts = {"acme": tenant_yaml(staff=staff, display_format="preset:us")}
    with admin_rig(tmp_path, monkeypatch, texts) as rig:
        rig_logged_in(rig)
        before = rig.file().read_bytes()
        response = rig.save({**VALID, "visible_staff": ["juan", "max"]})
        after = rig.file().read_bytes()

    assert response.status_code == 422 and 'data-code="ROW_TITLE_TOO_LONG"' in response.text
    assert after == before


@pytest.mark.parametrize(("locale", "catalog"), [("es-ES", ES), ("en-US", EN)])
def test_s005_ac_005_13_errors_in_tenant_language(
    locale: str, catalog: AdminStrings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch, {"acme": tenant_yaml(locale=locale)}) as rig:
        rig_logged_in(rig)
        response = rig.save({**VALID, "max_options": "11"})

    assert response.status_code == 422
    assert catalog.err_max_options in response.text
