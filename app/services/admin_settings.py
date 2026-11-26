"""Validate admin edits against the whole tenant file, then write it back atomically."""

from __future__ import annotations

import io
import logging
import os
import shutil
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError
from ruamel.yaml import YAML

from app.core.row_title import check_row_title
from app.core.tenant_config import TenantConfig
from app.domain.result import Err, Ok
from app.domain.slot_format import INVALID_TEMPLATE, ROW_TITLE_TOO_LONG, validate_display_format

log = logging.getLogger(__name__)

EDITABLE_FIELDS = frozenset({"max_options", "display_format", "visible_staff", "contact_mode"})
SAVE_FAILED = "SAVE_FAILED"
_CONTACT_KEYS = {"contact_mode", "voice", "plan", "telephony"}
_FIELD_BY_KEY = {"slots.max_options": "max_options", "slots.display_format": "display_format"}


@dataclass(frozen=True)
class SaveError:
    """Why a save was refused: the form field at fault and an optional stable code."""

    field: str
    code: str | None = None


SaveResult = Ok[TenantConfig] | Err[SaveError]


def _yaml() -> YAML:
    rt = YAML(typ="rt")
    rt.preserve_quotes = True
    rt.width = 4096
    rt.indent(mapping=2, sequence=4, offset=2)
    return rt


def read_config(path: Path) -> TenantConfig | None:
    """The tenant file as currently on disk, or ``None`` when it cannot be read or is invalid."""
    try:
        return TenantConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    except (OSError, yaml.YAMLError, ValidationError):
        return None


def unknown_fields(form: Mapping[str, list[str]]) -> list[str]:
    return sorted(set(form) - EDITABLE_FIELDS - {"csrf"})


def _apply(data: Any, form: Mapping[str, list[str]]) -> SaveError | None:
    slots = data["slots"]
    if "max_options" in form:
        try:
            slots["max_options"] = int(form["max_options"][0])
        except ValueError:
            return SaveError("max_options")
    if "display_format" in form:
        slots["display_format"] = form["display_format"][0]
    if "contact_mode" in form:
        data["contact_mode"] = form["contact_mode"][0]
    return _apply_visibility(data, set(form.get("visible_staff", [])))


def _apply_visibility(data: Any, chosen: set[str]) -> SaveError | None:
    members = data["staff"]
    if not chosen <= {m["provider_id"] for m in members}:
        return SaveError("staff")
    for member in members:
        member["visible"] = member["provider_id"] in chosen
    return None


def _field_of(error: ValidationError) -> SaveError:
    first = error.errors()[0]["loc"]
    key = ".".join(str(part) for part in first)
    if key in _FIELD_BY_KEY:
        return SaveError(_FIELD_BY_KEY[key])
    if first[0] == "staff":
        return SaveError("staff")
    return SaveError("contact_mode" if first[0] in _CONTACT_KEYS else "config")


def _validated(text: str) -> SaveResult:
    try:
        config = TenantConfig.model_validate(yaml.safe_load(text))
    except ValidationError as exc:
        return Err(_field_of(exc))
    overflow = check_row_title(config.slots.display_format, config)
    if overflow is not None:
        return Err(SaveError("display_format", ROW_TITLE_TOO_LONG))
    return Ok(config)


def _write_atomic(path: Path, text: str) -> bool:
    handle, name = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            out.write(text)
        shutil.copymode(path, name)
        os.replace(name, path)
    except OSError:
        log.exception("tenant file %s could not be written", path.name)
        Path(name).unlink(missing_ok=True)
        return False
    return True


def _edited_text(path: Path, form: Mapping[str, list[str]]) -> str | SaveError:
    rt = _yaml()
    data = rt.load(path.read_text(encoding="utf-8"))
    problem = _apply(data, form)
    if problem is not None:
        return problem
    out = io.StringIO()
    rt.dump(data, out)
    return out.getvalue()


def save_settings(path: Path, form: Mapping[str, list[str]]) -> SaveResult:
    """Merge ``form`` onto the file, validate the whole result, write it. Never touches memory."""
    chosen = form.get("display_format", [""])[0]
    if "display_format" in form and validate_display_format(chosen) is not None:
        return Err(SaveError("display_format", INVALID_TEMPLATE))
    edited = _edited_text(path, form)
    if isinstance(edited, SaveError):
        return Err(edited)
    result = _validated(edited)
    if isinstance(result, Err):
        return result
    return result if _write_atomic(path, edited) else Err(SaveError("save", SAVE_FAILED))
