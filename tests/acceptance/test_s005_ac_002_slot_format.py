"""Spec 005 AC-002 — slot display format (pure formatter, row-title limit, preview endpoint)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from app.core.row_title import check_row_title
from app.core.tenant_config import TenantConfig
from app.domain.slot_format import INVALID_TEMPLATE, format_slot, validate_display_format
from tests.support.admin import admin_rig, tenant_yaml
from tests.support.builders import es_followup, make_tenant_data

MADRID = ZoneInfo("Europe/Madrid")
SLOT = datetime(2026, 11, 10, 10, 30, tzinfo=MADRID)


def at(hour: int, minute: int) -> datetime:
    return datetime(2026, 11, 10, hour, minute, tzinfo=MADRID)


def test_s005_ac_002_01_es_preset() -> None:
    assert format_slot("preset:es", "Juan", SLOT, "es-ES") == "Juan 10:30 10/11/2026"


def test_s005_ac_002_02_us_preset() -> None:
    assert format_slot("preset:us", "Juan", SLOT, "en-US") == "Juan 10:30 AM 11/10/2026"


def test_s005_ac_002_03_us_preset_afternoon() -> None:
    assert format_slot("preset:us", "Juan", at(14, 5), "en-US") == "Juan 2:05 PM 11/10/2026"


def test_s005_ac_002_04_iso_preset() -> None:
    assert format_slot("preset:iso", "Juan", SLOT, "en-US") == "Juan 2026-11-10 10:30"


def test_s005_ac_002_05_mx_ar_preset() -> None:
    assert format_slot("preset:mx_ar", "Juan", SLOT, "es-MX") == "Juan 10:30 hs 10/11/2026"


def test_s005_ac_002_06_custom_template_with_weekday() -> None:
    template = "{weekday} {date} {time} con {staff}"

    assert validate_display_format(template) is None
    assert format_slot(template, "Juan", SLOT, "es-ES") == "martes 10/11/2026 10:30 con Juan"


def test_s005_ac_002_07_unknown_placeholder_rejected() -> None:
    assert validate_display_format("{staff} {hour}") == INVALID_TEMPLATE


def test_s005_ac_002_08_template_without_time_rejected() -> None:
    assert validate_display_format("{staff} {date}") == INVALID_TEMPLATE


@pytest.mark.parametrize("template", ["   ", "{staff {time}"])
def test_s005_ac_002_09_empty_or_unbalanced_rejected(template: str) -> None:
    assert validate_display_format(template) == INVALID_TEMPLATE


def test_s005_ac_002_10_length_boundary() -> None:
    template_100 = "{time}" + "x" * 94
    template_101 = template_100 + "x"

    assert validate_display_format(template_100) is None
    assert validate_display_format(template_101) == INVALID_TEMPLATE


def test_s005_ac_002_11_rendered_in_tenant_timezone() -> None:
    utc_slot = datetime(2026, 11, 10, 9, 30, tzinfo=timezone.utc)

    assert format_slot("preset:iso", "Juan", utc_slot, "en-US", MADRID) == "Juan 2026-11-10 10:30"


def test_s005_ac_002_12_preview_endpoint(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        rig.login()

        ok = rig.client.get("/v1/admin/acme/preview", params={"format": "preset:us"})
        bad = rig.client.get("/v1/admin/acme/preview", params={"format": "{bad}"})

    assert ok.status_code == 200 and ok.headers["content-type"].startswith("text/plain")
    assert ok.text == "Juan 10:30 AM 11/10/2026"
    assert bad.status_code == 422 and bad.json()["code"] == "INVALID_TEMPLATE"


def config_with(*names: tuple[str, bool]) -> TenantConfig:
    staff = [{"name": n, "provider_id": n.lower(), "visible": v} for n, v in names]
    return TenantConfig.model_validate(make_tenant_data(**es_followup(staff=staff)))


def test_s005_ac_002_13_row_title_within_limit() -> None:
    assert check_row_title("preset:us", config_with(("Juan", True))) is None


def test_s005_ac_002_14_row_title_over_limit() -> None:
    result = check_row_title("preset:us", config_with(("Maximiliano", True)))

    assert result is not None
    assert result.rendering == "Maximiliano 12:30 PM 11/15/2026"


def test_s005_ac_002_15_hidden_staff_ignored_by_limit_check() -> None:
    config = config_with(("Juan", True), ("Maximiliano", False))

    assert check_row_title("preset:us", config) is None


def test_s005_ac_002_16_preview_over_limit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    texts = {"acme": tenant_yaml(staff=(("Maximiliano", "max", True),))}
    with admin_rig(tmp_path, monkeypatch, texts) as rig:
        rig.login()

        response = rig.client.get("/v1/admin/acme/preview", params={"format": "preset:us"})

    assert response.status_code == 422 and response.json()["code"] == "ROW_TITLE_TOO_LONG"
