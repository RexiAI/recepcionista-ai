#!/usr/bin/env python3
"""Print the secret env-var names a deploy needs: platform secrets plus tenant ``*_env`` refs.

Usage: ``deploy_secrets.py [--tenants-dir DIR]`` (DIR defaults to ``$RECEPTIONIST_TENANTS_DIR``,
then the app's own default). Exit non-zero, naming the culprit, on anything it cannot classify.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import Settings  # noqa: E402

ENV_PREFIX = "RECEPTIONIST_"
EXAMPLE_FILE = "example.yml"
ENV_NAME = re.compile(r"^[A-Z][A-Z0-9_]*$")

# Every Settings field must be classified here; a new field forces a decision.
SECRET_FIELDS = (
    "admin_session_secret",
    "messaging_app_secret",
    "messaging_verify_token",
    "telephony_auth_token",
    "webhook_secret",
)
NON_SECRET_FIELDS = (
    "database_url",
    "message_log_retention_days",
    "public_base_url",
    "tenants_dir",
    "voice_media_stream_url",
)
ALL_FIELDS = SECRET_FIELDS + NON_SECRET_FIELDS


class DeploySecretsError(Exception):
    """A condition the operator must fix before a secret list can be trusted."""


def settings_field_names() -> list[str]:
    return list(Settings.model_fields)


def platform_secrets() -> set[str]:
    unclassified = sorted(set(settings_field_names()) - set(ALL_FIELDS))
    if unclassified:
        raise DeploySecretsError(
            f"Settings field(s) not classified as secret or non-secret: {', '.join(unclassified)}"
        )
    return {ENV_PREFIX + field.upper() for field in SECRET_FIELDS}


def _env_refs(node: Any, path: str) -> Iterator[tuple[str, Any]]:
    """Every ``(dotted.key.path, value)`` whose key ends in ``_env``."""
    match node:
        case dict():
            yield from _mapping_refs(node, path)
        case list():
            for item in node:
                yield from _env_refs(item, path)


def _mapping_refs(node: dict[Any, Any], path: str) -> Iterator[tuple[str, Any]]:
    for key, value in node.items():
        here = f"{path}.{key}" if path else str(key)
        if str(key).endswith("_env"):
            yield here, value
        yield from _env_refs(value, here)


def _load_tenant(path: Path) -> Any:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (yaml.YAMLError, OSError) as error:
        raise DeploySecretsError(f"{path.name}: cannot read YAML: {error}") from error
    if not isinstance(data, dict):
        raise DeploySecretsError(f"{path.name}: top level must be a mapping")
    return data


def _valid_name(file: str, key: str, value: Any) -> str:
    if not isinstance(value, str) or not ENV_NAME.match(value):
        raise DeploySecretsError(f"{file}: {key}: {value!r} is not an env var name")
    return value


def tenant_secrets(directory: Path) -> set[str]:
    if not directory.is_dir():
        raise DeploySecretsError(f"tenants directory {directory} does not exist")
    names: set[str] = set()
    for path in sorted(directory.glob("*.yml")):
        if path.name == EXAMPLE_FILE:
            continue
        for key, value in _env_refs(_load_tenant(path), ""):
            names.add(_valid_name(path.name, key, value))
    return names


def _tenants_dir(argument: str | None) -> Path:
    default = Settings.model_fields["tenants_dir"].default
    return Path(argument or os.environ.get(ENV_PREFIX + "TENANTS_DIR") or default)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tenants-dir")
    arguments = parser.parse_args(argv)
    try:
        names = platform_secrets() | tenant_secrets(_tenants_dir(arguments.tenants_dir))
    except DeploySecretsError as error:
        print(f"deploy_secrets: {error}", file=sys.stderr)
        return 1
    print("\n".join(sorted(names)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
