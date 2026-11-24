"""Acceptance tests for AC-002-39 to AC-002-41 — gasLeakSuspected over HTTP."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from app.domain.urgency import SAFETY_INSTRUCTION
from tests.support.rig import running_app


def payload(problem: str, **extra: Any) -> dict[str, Any]:
    return {
        "name": "Pat Rivera",
        "callbackPhone": "+13055550100",
        "serviceAddress": "1200 Biscayne Blvd, Miami FL",
        "problemDescription": problem,
        "urgency": "SOON",
        "preferredLanguage": "ES",
        **extra,
    }


@pytest.mark.integration
def test_ac_002_39_absent_flag_is_accepted_and_uses_keyword_backstop(tmp_path: Path) -> None:
    """AC-002-39: absent flag is accepted and uses the keyword backstop."""
    with running_app(tmp_path) as rig:
        response = rig.client.post("/v1/calls/c4/outcome", json=payload("olor a gas en el patio"))

    assert response.status_code == 200
    assert response.json()["isEmergency"] is True
    assert response.json()["safetyInstruction"] == SAFETY_INSTRUCTION


@pytest.mark.integration
def test_ac_002_40_flag_true_over_http_returns_emergency_and_instruction(tmp_path: Path) -> None:
    """AC-002-40: flag true over HTTP returns emergency and instruction."""
    body = payload("the heater is acting up", gasLeakSuspected=True)

    with running_app(tmp_path) as rig:
        response = rig.client.post("/v1/calls/c5/outcome", json=body)

    assert response.status_code == 200
    assert response.json()["isEmergency"] is True
    assert response.json()["safetyInstruction"] == SAFETY_INSTRUCTION


@pytest.mark.integration
@pytest.mark.parametrize("bad", ["maybe", 42, {}], ids=["string", "int", "object"])
def test_ac_002_41_invalid_flag_type_is_rejected(tmp_path: Path, bad: object) -> None:
    """AC-002-41: invalid flag type is rejected with no side effects."""
    with running_app(tmp_path) as rig:
        response = rig.client.post(
            "/v1/calls/c6/outcome", json=payload("fuga", gasLeakSuspected=bad)
        )

    assert response.status_code == 422
    assert rig.calendar.booked == {}
    assert rig.sms.messages == []
    assert rig.sessions.get("c6") is None
