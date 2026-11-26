"""Acceptance tests for spec 007 AC-007-03 .. AC-007-07 — coexistence fallback."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.domain.handoff import OnboardingResult, Transport, effective_transport
from app.services.handoff_transport import HandoffTransportService
from tests.support.whatsapp import NOW, wa_rig

COEX: Transport = "coexistence_app"


@pytest.mark.parametrize("code", ["3441042", "3441045", "999"])
def test_ac_007_03_04_05_error_falls_back_to_web_inbox(tmp_path: Path, code: str) -> None:
    with wa_rig(tmp_path, handoff={"transport": COEX}) as rig:
        service = HandoffTransportService(rig.conversations)

        chosen = service.record_onboarding(rig.tenant, OnboardingResult(False, code), NOW)
        recorded = rig.conversations.get_onboarding("t1")

        assert chosen == "web_inbox"
        assert service.effective(rig.tenant) == "web_inbox"
        assert recorded is not None
        assert recorded.result.error_code == code and recorded.recorded_at == NOW


def test_ac_007_06_success_keeps_coexistence(tmp_path: Path) -> None:
    with wa_rig(tmp_path, handoff={"transport": COEX}) as rig:
        service = HandoffTransportService(rig.conversations)

        assert service.record_onboarding(rig.tenant, OnboardingResult(True), NOW) == COEX
        assert service.effective(rig.tenant) == COEX


def test_ac_007_07_web_inbox_ignores_onboarding_result() -> None:
    for result in (None, OnboardingResult(True), OnboardingResult(False, "3441042")):
        assert effective_transport("web_inbox", result) == "web_inbox"


def test_coexistence_without_onboarding_is_fail_safe() -> None:
    assert effective_transport(COEX, None) == "web_inbox"
    assert effective_transport(COEX, OnboardingResult(True)) == COEX


def test_effective_transport_of_default_tenant_needs_no_record(tmp_path: Path) -> None:
    with wa_rig(tmp_path) as rig:
        assert HandoffTransportService(rig.conversations).effective(rig.tenant) == "web_inbox"
