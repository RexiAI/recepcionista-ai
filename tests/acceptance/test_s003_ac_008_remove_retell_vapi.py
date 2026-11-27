"""Acceptance tests for spec 003 AC-008-01 .. AC-008-05 — Retell/Vapi removed."""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest

from tests.support.rig import TEST_SECRET, post_signed, running_app


def _assert_module_gone(vendor: str) -> None:
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module(f"app.adapters.voice.{vendor}")


def test_ac_008_01_retell_adapter_module_removed() -> None:
    _assert_module_gone("retell")


def test_ac_008_02_vapi_adapter_module_removed() -> None:
    _assert_module_gone("vapi")


def _assert_old_path_404(tmp_path: Path, vendor: str) -> None:
    with running_app(tmp_path) as rig:
        response = post_signed(
            rig.client, f"/v1/webhooks/voice/{vendor}/end-of-call", {"a": 1}, TEST_SECRET
        )

    assert response.status_code == 404
    assert response.json()["code"] == "UNKNOWN_VOICE_VENDOR"


@pytest.mark.integration
def test_ac_008_03_old_retell_webhook_path_returns_404(tmp_path: Path) -> None:
    _assert_old_path_404(tmp_path, "retell")


@pytest.mark.integration
def test_ac_008_04_old_vapi_webhook_path_returns_404(tmp_path: Path) -> None:
    _assert_old_path_404(tmp_path, "vapi")


@pytest.mark.integration
def test_ac_008_05_vendor_map_holds_only_in_memory(tmp_path: Path) -> None:
    with running_app(tmp_path) as rig:
        assert set(rig.client.app.state.container.voices) == {"in_memory", "selfhosted"}  # type: ignore[attr-defined]
