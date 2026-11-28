"""Spec 017 AC-017-15 .. AC-017-16: e2e launch sites move onto the owned socket."""

from __future__ import annotations

from pathlib import Path

from tests.e2e import harness

ROOT = Path(__file__).resolve().parents[2]
RETIRED_CALL = "free_port" + "("
LAUNCH_SITES = ("tests/e2e/conftest.py", "tests/e2e/test_s008_voice.py")


def test_s017_ac_017_15_free_port_is_retired() -> None:
    assert not hasattr(harness, "free_port")
    offenders = [
        str(path.relative_to(ROOT))
        for path in (ROOT / "tests").rglob("*.py")
        if RETIRED_CALL in path.read_text(encoding="utf-8")
    ]

    assert offenders == []


def test_s017_ac_017_16_both_launch_sites_pass_the_owned_socket() -> None:
    for name in LAUNCH_SITES:
        source = (ROOT / name).read_text(encoding="utf-8")
        assert "listening_socket(" in source, name
        assert "uvicorn_command(" in source, name
        assert "pass_fds=" in source, name
        assert RETIRED_CALL not in source, name
