"""Spec 011 Task 1: pinned Pipecat dependency, e2e marker, license record."""

from __future__ import annotations

import re
from pathlib import Path

import tomllib

ROOT = Path(__file__).resolve().parents[2]
PYPROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
PIN = re.compile(r"^pipecat-ai\[(?P<extras>[^\]]+)\]==(?P<version>[0-9][^\s;,]*)$")


def _pipecat_requirement() -> re.Match[str]:
    lines = [d for d in PYPROJECT["project"]["dependencies"] if d.startswith("pipecat-ai")]
    assert len(lines) == 1
    match = PIN.match(lines[0])
    assert match is not None, lines[0]
    return match


def test_s011_ac_011_01_pipecat_pinned_exactly_with_needed_extras() -> None:
    match = _pipecat_requirement()
    extras = set(match["extras"].split(","))
    assert {"deepgram", "google", "silero", "websocket"} <= extras
    assert extras.isdisjoint({"elevenlabs", "cartesia", "openai", "groq"})
    lock = (ROOT / "uv.lock").read_text(encoding="utf-8")
    assert f'name = "pipecat-ai"\nversion = "{match["version"]}"' in lock


def test_s011_ac_011_02_e2e_marker_registered_and_excluded_by_default() -> None:
    options = PYPROJECT["tool"]["pytest"]["ini_options"]
    assert any(m.startswith("e2e:") for m in options["markers"])
    assert "-m 'not e2e'" in options["addopts"]


def test_s011_ac_011_03_license_and_check_date_recorded() -> None:
    version = _pipecat_requirement()["version"]
    text = (ROOT / "docs/research/voz-ia-self-hosted.md").read_text(encoding="utf-8")
    section = text[text.index("Pipecat") :] if "Pipecat" in text else ""
    record = [line for line in text.splitlines() if version in line and "pipecat" in line.lower()]
    assert record, "no line records the pinned Pipecat version"
    assert "BSD-2-Clause" in section
    assert re.search(r"\d{4}-\d{2}-\d{2}", " ".join(record))
