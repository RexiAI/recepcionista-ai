"""Acceptance tests for spec 003 AC-006-01 .. AC-006-06 — webhook resolves tenant."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from app.adapters.voice.in_memory import InMemoryVoicePlatform
from app.domain.result import Err, Ok
from tests.support.builders import make_result, make_tenant
from tests.support.payloads import VENDOR_CALL_ID, end_of_call
from tests.support.rig import TEST_SECRET, post_signed, running_app

PATH = "/v1/webhooks/voice/in_memory/end-of-call"


def test_ac_006_01_called_number_is_captured() -> None:
    result = InMemoryVoicePlatform().normalize_end_of_call(
        end_of_call(called_number="+13055550120")
    )

    assert isinstance(result, Ok)
    assert result.value.called_number == "+13055550120"


def test_ac_006_02_non_e164_called_number_is_a_parse_error() -> None:
    result = InMemoryVoicePlatform().normalize_end_of_call(end_of_call(called_number="555-1234"))

    assert isinstance(result, Err)
    assert result.error.field == "called_number"


@pytest.mark.integration
def test_ac_006_03_missing_called_number_is_400(tmp_path: Path) -> None:
    with running_app(tmp_path) as rig:
        response = post_signed(rig.client, PATH, end_of_call(called_number=None), TEST_SECRET)

    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_PAYLOAD"
    assert "called_number" in response.json()["message"]


@pytest.mark.integration
def test_ac_006_04_unknown_tenant_is_404_and_logged(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with running_app(tmp_path) as rig, caplog.at_level(logging.WARNING):
        rig.sessions.save(VENDOR_CALL_ID, make_result())
        response = post_signed(
            rig.client, PATH, end_of_call(called_number="+13055550199"), TEST_SECRET
        )

    assert response.status_code == 404
    assert response.json()["code"] == "UNKNOWN_TENANT"
    assert any(
        "+13055550199" in r.getMessage() and "in_memory" in r.getMessage() for r in caplog.records
    )


@pytest.mark.integration
def test_ac_006_05_matched_tenants_adapters_handle_the_call(tmp_path: Path) -> None:
    acme = make_tenant(owner_phone="+13055550111")
    beta = make_tenant(
        tenant_id="beta",
        owner_phone="+13055550112",
        voice={"provider": "in_memory", "phone_number": "+13055550121"},
        whatsapp={"provider": "in_memory", "phone_number_id": "1002"},
    )

    with running_app(tmp_path, tenants={"acme": acme, "beta": beta}) as rig:
        rig.sessions.save(VENDOR_CALL_ID, make_result())
        response = post_signed(
            rig.client, PATH, end_of_call(called_number="+13055550120"), TEST_SECRET
        )

    assert response.status_code == 200
    assert [to for to, _ in rig.sms.messages] == ["+13055550111"]


@pytest.mark.integration
def test_ac_006_06_signature_is_checked_before_tenant_resolution(tmp_path: Path) -> None:
    with running_app(tmp_path) as rig:
        response = rig.client.post(PATH, json=end_of_call(called_number="+13055550199"))

    assert response.status_code == 401
