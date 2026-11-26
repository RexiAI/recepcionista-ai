"""Acceptance tests for spec 006 AC-003-01 .. AC-003-08 — Twilio voice and dial-status webhooks."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.support.whatsapp import CALLER, OWNER, TELEPHONY_NUMBER, post_twilio, wa_app

VOICE = "/v1/webhooks/twilio/voice"
STATUS = "/v1/webhooks/twilio/dial-status"


def status_params(dial_status: str, to: str = TELEPHONY_NUMBER) -> dict[str, str]:
    return {"To": to, "From": CALLER, "CallSid": "CA1", "DialCallStatus": dial_status}


def test_ac_003_01_inbound_call_dials_owner(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        response = post_twilio(rig.client, VOICE, {"To": TELEPHONY_NUMBER, "From": CALLER})

    assert response.status_code == 200
    assert "xml" in response.headers["content-type"]
    assert f'action="https://example.test{STATUS}"' in response.text
    assert OWNER in response.text
    assert "<Dial" in response.text


@pytest.mark.parametrize("dial_status", ["no-answer", "busy", "failed"])
def test_ac_003_02_to_04_missed_dial_triggers_follow_up(tmp_path: Path, dial_status: str) -> None:
    with wa_app(tmp_path) as rig:
        response = post_twilio(rig.client, STATUS, status_params(dial_status))

    assert response.status_code == 200
    assert "<Hangup/>" in response.text
    sent = rig.wa.messaging.messages
    assert [m.kind for m in sent] == ["template"]
    assert sent[0].to == CALLER
    assert sent[0].template_name == "missed_call_v1"


def test_ac_003_05_answered_call_does_nothing(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        response = post_twilio(rig.client, STATUS, status_params("completed"))

    assert response.status_code == 200
    assert rig.wa.messaging.messages == []


def test_ac_003_06_invalid_signature_rejected_first(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        response = post_twilio(rig.client, STATUS, status_params("no-answer"), signature="bad")

    assert response.status_code == 403
    assert rig.wa.messaging.messages == []


def test_ac_003_06b_missing_signature_rejected(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        response = rig.client.post(
            STATUS, content="To=x", headers={"content-type": "application/x-www-form-urlencoded"}
        )

    assert response.status_code == 403


def test_ac_003_07_missing_auth_token_fails_closed(tmp_path: Path) -> None:
    with wa_app(tmp_path, twilio_token=None) as rig:
        response = post_twilio(rig.client, STATUS, status_params("no-answer"), signature="x")

    assert response.status_code == 503
    assert rig.wa.messaging.messages == []


def test_ac_003_08_unknown_called_number(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        response = post_twilio(rig.client, STATUS, status_params("no-answer", to="+34910009999"))

    assert response.status_code == 404
    assert response.json()["code"] == "UNKNOWN_TENANT"
    assert rig.wa.messaging.messages == []
