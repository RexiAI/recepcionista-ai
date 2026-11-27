"""Acceptance tests for spec 010 AC-003-01 .. AC-003-03 — selfhosted in the voice factory."""

from __future__ import annotations

from pathlib import Path

from app.adapters.voice.selfhosted.platform import SelfHostedVoicePlatform
from app.core.tenant_factories import default_factories
from tests.support.builders import make_result
from tests.support.payloads import end_of_call
from tests.support.rig import TEST_SECRET, post_signed
from tests.support.selfhosted import VOICE_NUMBER, sh_app, sh_config

PATH = "/v1/webhooks/voice/selfhosted/end-of-call"


def test_s010_ac_003_01_factory_builds_selfhosted_platform() -> None:
    platform = default_factories().voice.build(sh_config())

    assert isinstance(platform, SelfHostedVoicePlatform)
    assert platform.vendor == "selfhosted"


def test_s010_ac_003_02_end_of_call_payload_normalized(tmp_path: Path) -> None:
    payload = end_of_call(called_number=VOICE_NUMBER, call_id="CA-sh-1", duration_seconds=125)
    with sh_app(tmp_path) as rig:
        rig.sessions.save("CA-sh-1", make_result())
        response = post_signed(rig.client, PATH, payload, TEST_SECRET)

    assert response.status_code == 200
    assert response.json()["callId"] == "CA-sh-1"
    assert [to for to, _ in rig.sms.messages] == ["+34612345678"]


def test_s010_ac_003_03_missing_called_number_rejected(tmp_path: Path) -> None:
    with sh_app(tmp_path) as rig:
        response = post_signed(
            rig.client, PATH, end_of_call(called_number=None, call_id="CA-sh-1"), TEST_SECRET
        )

    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_PAYLOAD"
    assert "called_number" in response.json()["message"]
