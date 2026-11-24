"""Unit tests for the voice webhook surface's error paths."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from tests.support.builders import make_details, make_result
from tests.support.payloads import VENDOR_CALL_ID, retell_end_of_call, vapi_end_of_call
from tests.support.rig import TEST_SECRET, post_signed, running_app, sign

NOW = datetime(2026, 11, 24, 13, 0, tzinfo=timezone.utc)
RETELL_PATH = "/v1/webhooks/voice/retell/end-of-call"
VAPI_PATH = "/v1/webhooks/voice/vapi/end-of-call"


@pytest.mark.integration
def test_unknown_vendor_is_a_404(tmp_path: Path) -> None:
    with running_app(tmp_path) as rig:
        response = post_signed(
            rig.client, "/v1/webhooks/voice/acme/end-of-call", retell_end_of_call(), TEST_SECRET
        )

    assert response.status_code == 404
    assert response.json()["code"] == "UNKNOWN_VOICE_VENDOR"


@pytest.mark.integration
def test_unknown_call_session_is_a_404(tmp_path: Path) -> None:
    with running_app(tmp_path) as rig:
        response = post_signed(rig.client, RETELL_PATH, retell_end_of_call(), TEST_SECRET)

    assert response.status_code == 404
    assert response.json()["code"] == "CALL_SESSION_NOT_FOUND"


@pytest.mark.integration
def test_malformed_payload_is_a_400(tmp_path: Path) -> None:
    with running_app(tmp_path) as rig:
        rig.sessions.save(VENDOR_CALL_ID, make_result())
        payload = retell_end_of_call(call_id=None)

        response = post_signed(rig.client, RETELL_PATH, payload, TEST_SECRET)

    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_PAYLOAD"
    assert rig.sms.messages == []


@pytest.mark.integration
@pytest.mark.parametrize("body", [b"not json", b"[]"], ids=["invalid-json", "not-an-object"])
def test_body_that_is_not_a_json_object_is_a_400(tmp_path: Path, body: bytes) -> None:
    with running_app(tmp_path) as rig:
        rig.sessions.save(VENDOR_CALL_ID, make_result())

        response = rig.client.post(
            RETELL_PATH,
            content=body,
            headers={
                "content-type": "application/json",
                "x-webhook-signature": sign(body, TEST_SECRET),
            },
        )

    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_PAYLOAD"
    assert rig.sms.messages == []


@pytest.mark.integration
def test_vapi_payload_is_accepted_on_its_own_path(tmp_path: Path) -> None:
    with running_app(tmp_path, now=NOW) as rig:
        rig.sessions.save(VENDOR_CALL_ID, make_result())

        response = post_signed(rig.client, VAPI_PATH, vapi_end_of_call(), TEST_SECRET)

    assert response.status_code == 200
    assert response.json()["smsSent"] is True


@pytest.mark.integration
def test_sms_failure_is_surfaced_without_crashing(tmp_path: Path) -> None:
    with running_app(tmp_path, owner_phone="") as rig:
        rig.sessions.save(VENDOR_CALL_ID, make_result())

        response = post_signed(rig.client, RETELL_PATH, retell_end_of_call(), TEST_SECRET)

    assert response.status_code == 200
    assert response.json()["smsSent"] is False
    assert response.json()["smsError"] == "INVALID_RECIPIENT"


@pytest.mark.integration
def test_call_flow_endpoint_books_and_notifies(tmp_path: Path) -> None:
    with running_app(tmp_path, now=NOW) as rig:
        response = rig.client.post(
            f"/v1/calls/{VENDOR_CALL_ID}/outcome",
            json={
                "name": make_details().name,
                "callbackPhone": make_details().callback_phone,
                "serviceAddress": make_details().service_address,
                "problemDescription": "there is an active leak under the sink",
                "urgency": "SOON",
                "preferredLanguage": "EN",
                "preferredTimeWindow": "",
            },
        )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "BOOKED"
    assert body["eventId"]
    assert body["isEmergency"] is True
    assert len(rig.sms.messages) == 1
    assert rig.sessions.get(VENDOR_CALL_ID) is not None


@pytest.mark.integration
def test_call_flow_rejects_an_unknown_language(tmp_path: Path) -> None:
    with running_app(tmp_path) as rig:
        response = rig.client.post(
            f"/v1/calls/{VENDOR_CALL_ID}/outcome",
            json={
                "name": "Pat",
                "callbackPhone": "+13055550100",
                "serviceAddress": "1 Main St",
                "problemDescription": "leak",
                "urgency": "SOON",
                "preferredLanguage": "FR",
            },
        )

    assert response.status_code == 422
