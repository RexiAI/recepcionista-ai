"""Helpers for the spec 009 deployment tests: ERB rendering, fake host tools, vendor scan."""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

import yaml

from app.core.config import Settings

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
DEPLOY_SECRETS = SCRIPTS / "deploy_secrets.py"

VENDOR_TOKENS = (
    "twilio",
    "meta",
    "whatsapp",
    "deepgram",
    "deepseek",
    "groq",
    "google",
    "calcom",
    "calendly",
    "booksy",
    "hetzner",
    "backblaze",
    "ghcr",
)
ROLE_DEPLOY_VARS = frozenset(
    {
        "DEPLOY_HOST",
        "DEPLOY_SSH_KEY",
        "APP_DOMAIN",
        "REGISTRY_HOST",
        "REGISTRY_USER",
        "REGISTRY_TOKEN",
        "IMAGE_NAME",
        "BACKUP_REMOTE",
        "BACKUP_PATH",
        "BACKUP_RETAIN",
    }
)
IDENTIFIER = re.compile(r"[A-Z][A-Z0-9_]{2,}")
_ERB = re.compile(r"<%=\s*(.*?)\s*%>")
_ENV_LOOKUP = re.compile(r'ENV\["(\w+)"\]')
_SHELL_SPLIT = re.compile(r"`([^`]*)`\.split\.inspect")


def read_text(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def run_secrets_script(
    tenants_dir: Path | None, *, extra_env: Mapping[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Run scripts/deploy_secrets.py as a subprocess against a tenants directory."""
    args = [sys.executable, str(DEPLOY_SECRETS)]
    if tenants_dir is not None:
        args += ["--tenants-dir", str(tenants_dir)]
    env = {**os.environ, **(extra_env or {})}
    return subprocess.run(args, cwd=ROOT, env=env, capture_output=True, text=True, check=False)


def render_erb(text: str, env: Mapping[str, str], tenants_dir: Path) -> str:
    """Render the two ERB forms deploy.yml may use (ENV lookups, secret-list call)."""

    def expand(match: re.Match[str]) -> str:
        expression = match.group(1)
        lookup = _ENV_LOOKUP.fullmatch(expression)
        if lookup:
            return env.get(lookup.group(1), "")
        shell = _SHELL_SPLIT.fullmatch(expression)
        if shell and "scripts/deploy_secrets.py" in shell.group(1):
            names = run_secrets_script(tenants_dir).stdout.split()
            return json.dumps(names)
        raise AssertionError(f"unsupported ERB expression: {expression}")

    return _ERB.sub(expand, text)


def render_deploy_yml(env: Mapping[str, str], tenants_dir: Path) -> dict[str, object]:
    rendered = render_erb(read_text("config/deploy.yml"), env, tenants_dir)
    return yaml.safe_load(rendered)  # type: ignore[no-any-return]


def settings_fields() -> set[str]:
    return set(Settings.model_fields)


def is_allowed_identifier(name: str) -> bool:
    canonical = {f"RECEPTIONIST_{field.upper()}" for field in settings_fields()}
    return name in canonical or name.startswith(("GITHUB_", "RUNNER_"))


def vendor_hits(identifier: str) -> list[str]:
    parts = identifier.split("_")
    lowered = identifier.lower()
    hits = [token for token in VENDOR_TOKENS if token in lowered]
    return hits + (["b2"] if "B2" in parts else [])


def vendor_violations(files: list[Path]) -> list[str]:
    """``file: IDENTIFIER`` for every env-var-shaped name carrying a vendor token."""
    found: list[str] = []
    for path in files:
        text = path.read_text(encoding="utf-8")
        for name in sorted(set(IDENTIFIER.findall(text))):
            if vendor_hits(name) and not is_allowed_identifier(name):
                found.append(f"{path.name}: {name}")
    return found


_SQLITE_SHIM = """#!/usr/bin/env python3
import sqlite3
import sys

database, command = sys.argv[1], sys.argv[2].strip()
if command.startswith(".backup "):
    source = sqlite3.connect(database)
    target = sqlite3.connect(command[len(".backup ") :].strip("'\\""))
    source.backup(target)
    target.close()
    source.close()
elif command.upper().startswith("PRAGMA"):
    connection = sqlite3.connect(database)
    for row in connection.execute(command):
        print(row[0])
else:
    sys.exit("unsupported command: " + command)
"""

_RCLONE_FAKE = """#!/usr/bin/env bash
# Minimal rclone stand-in: NAME:path maps to $FAKE_RCLONE_ROOT/NAME/path.
set -euo pipefail
if [ "${FAKE_RCLONE_FAIL:-}" = "1" ]; then
  echo "rclone: remote unreachable" >&2
  exit 1
fi
map() { echo "$FAKE_RCLONE_ROOT/${1%%:*}/${1#*:}"; }
case "$1" in
  copyto)
    if [[ "$3" == *:* && "$3" != /* ]]; then
      mkdir -p "$(dirname "$(map "$3")")"
      cp "$2" "$(map "$3")"
    else
      cp "$(map "$2")" "$3"
    fi ;;
  lsf) [ -d "$(map "$2")" ] || exit 3; ls -1 "$(map "$2")" ;;
  deletefile) rm -f "$(map "$2")" ;;
  *) echo "fake rclone: unsupported $1" >&2; exit 2 ;;
esac
"""


def _write_executable(path: Path, body: str) -> None:
    path.write_text(body, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def host_tool_env(tmp_path: Path) -> dict[str, str]:
    """An environment whose PATH has a fake ``rclone`` (and ``sqlite3`` when absent)."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _write_executable(bin_dir / "rclone", _RCLONE_FAKE)
    if shutil.which("sqlite3") is None:
        _write_executable(bin_dir / "sqlite3", _SQLITE_SHIM)
    remote_root = tmp_path / "remote"
    remote_root.mkdir()
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    return {
        **os.environ,
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "FAKE_RCLONE_ROOT": str(remote_root),
        "TMPDIR": str(scratch),
    }
