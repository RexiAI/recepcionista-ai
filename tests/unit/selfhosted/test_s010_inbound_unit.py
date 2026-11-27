"""Unit tests for spec 010 Task 8 edges."""

from __future__ import annotations

import os
from pathlib import Path

from tests.acceptance.test_s010_ac_008_inbound_routing import VOICE, inbound
from tests.support.selfhosted import CALLER, VOICE_NUMBER, sh_app
from tests.support.whatsapp import TELEPHONY_NUMBER, post_twilio


def test_s010_unset_media_stream_url_fails_closed(tmp_path: Path) -> None:
    with sh_app(tmp_path, media_url=None) as rig:
        response = inbound(rig)

    assert response.status_code == 503  # type: ignore[attr-defined]
    assert response.json()["code"] == "MEDIA_STREAM_NOT_CONFIGURED"  # type: ignore[attr-defined]


def test_s010_missing_tenant_twilio_token_env_fails_closed(tmp_path: Path) -> None:
    with sh_app(tmp_path) as rig:
        saved = os.environ.pop("S010_TELEPHONY_AUTH_TOKEN")
        try:
            response = inbound(rig)
        finally:
            os.environ["S010_TELEPHONY_AUTH_TOKEN"] = saved

    assert response.status_code == 503  # type: ignore[attr-defined]


def test_s010_trace_to_other_number_is_unknown(tmp_path: Path) -> None:
    with sh_app(tmp_path) as rig:
        response = post_twilio(
            rig.client, VOICE, {"To": TELEPHONY_NUMBER, "From": CALLER, "CallSid": "CA1"}
        )

    assert response.status_code == 404


def test_s010_stream_carries_the_tenant_id(tmp_path: Path) -> None:
    with sh_app(tmp_path) as rig:
        response = inbound(rig)

    assert '<Parameter name="tenant_id" value="sh"/>' in response.text  # type: ignore[attr-defined]
    assert VOICE_NUMBER not in response.text  # type: ignore[attr-defined]
