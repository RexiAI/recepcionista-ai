"""Spec 005 unit tests — branches the acceptance scenarios do not reach."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.domain.admin_catalog import EN, ES, admin_strings
from app.domain.result import Err, Ok
from app.domain.slot_format import format_slot, validate_display_format
from app.services.admin_auth import AdminAuth
from app.services.admin_settings import (
    SaveError,
    read_config,
    save_settings,
    unknown_fields,
)
from tests.support.admin import tenant_yaml

NOW = datetime(2026, 11, 26, 10, 0, tzinfo=timezone.utc)
FORM = {"max_options": ["5"], "display_format": ["preset:es"], "visible_staff": ["juan"]}


def test_s005_unit_unknown_preset_is_invalid_template() -> None:
    assert validate_display_format("preset:fr") == "INVALID_TEMPLATE"


def test_s005_unit_format_slot_refuses_invalid_format() -> None:
    with pytest.raises(ValueError):
        format_slot("{staff}", "Juan", NOW, "en-US")


def test_s005_unit_twelve_hour_midnight_and_noon() -> None:
    midnight = datetime(2026, 11, 10, 0, 5, tzinfo=timezone.utc)
    noon = datetime(2026, 11, 10, 12, 0, tzinfo=timezone.utc)

    assert format_slot("preset:us", "J", midnight, "en") == "J 12:05 AM 11/10/2026"
    assert format_slot("preset:us", "J", noon, "en") == "J 12:00 PM 11/10/2026"


def test_s005_unit_staff_name_is_not_a_template() -> None:
    assert format_slot("{staff} {time}", "{time}", NOW, "en") == "{time} 10:00"


def test_s005_unit_catalog_language_choice() -> None:
    assert admin_strings("es-MX") is ES
    assert admin_strings("en-US") is EN
    assert admin_strings(None) is EN


def test_s005_unit_garbage_hash_never_verifies() -> None:
    auth = AdminAuth("k", lambda: NOW)

    assert auth.password_ok("not-a-hash", "x") is False
    assert auth.password_ok(None, "x") is False


def test_s005_unit_session_of_other_signature_is_refused() -> None:
    cookie = AdminAuth("one", lambda: NOW).issue("acme")

    assert AdminAuth("two", lambda: NOW).read(cookie) is None
    assert AdminAuth("one", lambda: NOW).read(cookie) is not None


def test_s005_unit_csrf_differs_per_session() -> None:
    auth = AdminAuth("k", lambda: NOW)
    first = auth.read(auth.issue("acme"))
    second = auth.read(auth.issue("acme"))
    assert first is not None and second is not None

    assert auth.csrf_token(first) != auth.csrf_token(second)
    assert auth.valid_csrf(first, auth.csrf_token(first)) and not auth.valid_csrf(first, None)


def test_s005_unit_unknown_fields_ignore_csrf() -> None:
    assert unknown_fields({"csrf": ["x"], "max_options": ["1"], "owner_phone": ["1"]}) == [
        "owner_phone"
    ]


def write(tmp_path: Path) -> Path:
    path = tmp_path / "acme.yml"
    path.write_text(tenant_yaml(), encoding="utf-8")
    return path


def test_s005_unit_non_integer_max_options_refused(tmp_path: Path) -> None:
    result = save_settings(write(tmp_path), {**FORM, "max_options": ["many"]})

    assert result == Err(SaveError("max_options"))


def test_s005_unit_unknown_staff_id_refused(tmp_path: Path) -> None:
    result = save_settings(write(tmp_path), {**FORM, "visible_staff": ["ghost"]})

    assert result == Err(SaveError("staff"))


def test_s005_unit_valid_save_returns_new_config(tmp_path: Path) -> None:
    path = write(tmp_path)

    result = save_settings(path, {**FORM, "max_options": ["7"]})

    assert isinstance(result, Ok) and result.value.slots.max_options == 7
    assert read_config(path) == result.value


def test_s005_unit_read_config_of_broken_file_is_none(tmp_path: Path) -> None:
    path = tmp_path / "bad.yml"
    path.write_text("{not: valid", encoding="utf-8")

    assert read_config(path) is None
    assert read_config(tmp_path / "missing.yml") is None
