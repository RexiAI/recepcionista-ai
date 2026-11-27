"""Load and cross-check every tenant file once, at startup."""

from __future__ import annotations

import os
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from app.core.tenant_config import TenantConfig
from app.domain.errors import TenantConfigError

TENANTS_DIR_ENV = "RECEPTIONIST_TENANTS_DIR"
DEFAULT_TENANTS_DIR = "config/tenants"
EXAMPLE_FILE = "example.yml"
_ENV_SECTIONS = ("calendar", "whatsapp", "voice", "admin")


def load_tenants(directory: Path | None = None) -> dict[str, TenantConfig]:
    """Every ``*.yml`` tenant (except ``example.yml``) keyed by ``tenant_id``."""
    files = _tenant_files(directory or Path(os.environ.get(TENANTS_DIR_ENV, DEFAULT_TENANTS_DIR)))
    loaded = [(path, _load_file(path)) for path in files]
    _check_voice_providers(loaded)
    _check_phone_numbers(loaded)
    _check_whatsapp_ids(loaded)
    return {config.tenant_id: config for _, config in loaded}


def _tenant_files(root: Path) -> list[Path]:
    if not root.is_dir():
        raise TenantConfigError(f"tenants directory {root} does not exist")
    files = sorted(p for p in root.glob("*.yml") if p.name != EXAMPLE_FILE)
    if not files:
        raise TenantConfigError(f"no tenant files found in {root}")
    return files


def _load_file(path: Path) -> TenantConfig:
    config = _validate(path, _read_yaml(path))
    if path.stem != config.tenant_id:
        raise TenantConfigError(
            f"{path}: tenant_id: {config.tenant_id!r} does not match file name {path.stem!r}"
        )
    _check_env_refs(path, config)
    return config


def _read_yaml(path: Path) -> Mapping[str, Any]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (yaml.YAMLError, OSError) as exc:
        raise TenantConfigError(f"{path}: cannot read YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise TenantConfigError(f"{path}: top level must be a mapping")
    return data


def _validate(path: Path, data: Mapping[str, Any]) -> TenantConfig:
    try:
        return TenantConfig.model_validate(data)
    except ValidationError as exc:
        first = exc.errors()[0]
        key = ".".join(str(part) for part in first["loc"]) or "<root>"
        raise TenantConfigError(f"{path}: {key}: {first['msg']}") from exc


def _flatten_env(prefix: str, node: Mapping[str, Any]) -> Iterator[tuple[str, str]]:
    """Every ``*_env`` string under ``node``, keyed by its dotted path (nested blocks included)."""
    for name, value in node.items():
        path = f"{prefix}.{name}" if prefix else name
        if isinstance(value, Mapping):
            yield from _flatten_env(path, value)
        elif name.endswith("_env") and value:
            yield path, value


def _env_refs(config: TenantConfig) -> Iterator[tuple[str, str, str]]:
    for section in _ENV_SECTIONS:
        block = getattr(config, section)
        for field_name, value in _flatten_env("", block.model_dump() if block else {}):
            yield section, field_name, value


def _check_env_refs(path: Path, config: TenantConfig) -> None:
    for section, field_name, value in _env_refs(config):
        if not os.environ.get(value):
            raise TenantConfigError(
                f"{path}: {section}.{field_name}: env var {value} is unset or empty"
            )


def _phone_keys(config: TenantConfig) -> Iterator[tuple[str, str]]:
    if config.voice is not None:
        yield "voice.phone_number", config.voice.phone_number
    if config.telephony is not None and config.telephony.phone_number is not None:
        yield "telephony.phone_number", config.telephony.phone_number


def _check_phone_numbers(loaded: list[tuple[Path, TenantConfig]]) -> None:
    seen: dict[str, tuple[Path, str, str]] = {}
    for path, config in loaded:
        for key, number in _phone_keys(config):
            other = seen.get(number)
            if other is not None and other[2] != config.tenant_id:
                raise TenantConfigError(
                    f"phone number {number} used by {other[0]} ({other[1]}) and {path} ({key})"
                )
            seen.setdefault(number, (path, key, config.tenant_id))


def _check_whatsapp_ids(loaded: list[tuple[Path, TenantConfig]]) -> None:
    seen: dict[str, Path] = {}
    for path, config in loaded:
        ident = config.whatsapp.phone_number_id
        if ident in seen:
            raise TenantConfigError(
                f"whatsapp.phone_number_id {ident!r} used by {seen[ident]} and {path}"
            )
        seen[ident] = path


def _check_voice_providers(loaded: list[tuple[Path, TenantConfig]]) -> None:
    """Reject an stt/tts provider no registry knows; the registries are the source of truth."""
    from app.adapters.voice.selfhosted.media_pipeline import default_media_deps

    deps = default_media_deps()
    known = {"stt": deps.stt.names(), "tts": deps.tts.names()}
    for path, config in loaded:
        block = config.voice.selfhosted if config.voice else None
        for role in known if block else ():
            provider = getattr(block, role).provider
            if provider not in known[role]:
                raise TenantConfigError(
                    f"{path}: voice.selfhosted.{role}.provider: provider {provider!r} "
                    f"is not registered for {role}"
                )
