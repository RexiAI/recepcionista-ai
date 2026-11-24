"""Acceptance tests for AC-001-06, AC-001-07, AC-001-08 — webhook authentication."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.support.builders import make_result
from tests.support.payloads import VENDOR_CALL_ID, retell_end_of_call
from tests.support.rig import TEST_SECRET, post_signed, running_app

WEBHOOK_PATH = "/v1/webhooks/voice/retell/end-of-call"


@pytest.mark.integration
def test_ac_001_06_valid_signature_is_accepted(tmp_path: Path) -> None:
    """AC-001-06: valid signature is accepted."""
    with running_app(tmp_path) as rig:
        rig.sessions.save(VENDOR_CALL_ID, make_result())

        response = post_signed(rig.client, WEBHOOK_PATH, retell_end_of_call(), TEST_SECRET)

        assert response.status_code == 200
        assert response.json()["callId"] == VENDOR_CALL_ID


@pytest.mark.integration
def test_ac_001_07_missing_or_invalid_signature_is_rejected(tmp_path: Path) -> None:
    """AC-001-07: missing or invalid signature is rejected."""
    with running_app(tmp_path) as rig:
        rig.sessions.save(VENDOR_CALL_ID, make_result())
        payload = retell_end_of_call()

        unsigned = rig.client.post(WEBHOOK_PATH, json=payload)
        wrong_secret = post_signed(rig.client, WEBHOOK_PATH, payload, "not-the-secret")

        assert unsigned.status_code == 401
        assert wrong_secret.status_code == 401


@pytest.mark.integration
def test_ac_001_08_unconfigured_secret_refuses_everything(tmp_path: Path) -> None:
    """AC-001-08: unconfigured secret refuses everything."""
    with running_app(tmp_path, webhook_secret=None) as rig:
        rig.sessions.save(VENDOR_CALL_ID, make_result())
        payload = retell_end_of_call()

        unsigned = rig.client.post(WEBHOOK_PATH, json=payload)
        signed = post_signed(rig.client, WEBHOOK_PATH, payload, TEST_SECRET)

        assert unsigned.status_code == 503
        assert signed.status_code == 503
        assert rig.client.get("/v1/reports/cost").json()["calls"] == 0
        assert rig.sms.messages == []
