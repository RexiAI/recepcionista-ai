"""Acceptance tests for spec 010 AC-008-01 .. AC-008-06 — inbound routing with minute fallback."""

from __future__ import annotations

from pathlib import Path

from app.repositories.voice_usage import SqliteVoiceUsageStore
from tests.support.builders import make_result
from tests.support.payloads import end_of_call
from tests.support.rig import TEST_SECRET, post_signed
from tests.support.selfhosted import (
    CALLER,
    MEDIA_URL,
    TENANT_TELEPHONY_TOKEN,
    VOICE_NUMBER,
    ShRig,
    sh_app,
)
from tests.support.whatsapp import post_twilio

VOICE = "/v1/webhooks/twilio/voice"
EOC = "/v1/webhooks/voice/selfhosted/end-of-call"


def inbound(rig: ShRig, sid: str = "CA1", to: str = VOICE_NUMBER, **kw: object) -> object:
    params = {"To": to, "From": CALLER, "CallSid": sid}
    return post_twilio(rig.client, VOICE, params, token=TENANT_TELEPHONY_TOKEN, **kw)  # type: ignore[arg-type]


def use_minutes(rig: ShRig, seconds: int) -> None:
    SqliteVoiceUsageStore(rig.session).record_call("sh", "2026-11", "earlier", seconds)


def test_s010_ac_008_01_quota_available_connects_ai(tmp_path: Path) -> None:
    with sh_app(tmp_path) as rig:
        use_minutes(rig, 5000)
        response = inbound(rig)

    assert response.status_code == 200  # type: ignore[attr-defined]
    body = response.text  # type: ignore[attr-defined]
    assert f'<Connect><Stream url="{MEDIA_URL}">' in body
    assert "<Reject" not in body
    assert rig.messaging.messages == []


def test_s010_ac_008_02_quota_exhausted_falls_back_to_whatsapp_followup(tmp_path: Path) -> None:
    with sh_app(tmp_path) as rig:
        use_minutes(rig, 5400)
        response = inbound(rig, "CA1")

    body = response.text  # type: ignore[attr-defined]
    assert "<Reject/>" in body and "<Stream" not in body
    assert [(m.kind, m.to) for m in rig.messaging.messages] == [("template", CALLER)]


def test_s010_ac_008_03_fallback_is_idempotent(tmp_path: Path) -> None:
    with sh_app(tmp_path) as rig:
        use_minutes(rig, 5400)
        inbound(rig, "CA1")
        retry = inbound(rig, "CA1")

    assert "<Reject/>" in retry.text  # type: ignore[attr-defined]
    assert len(rig.messaging.messages) == 1


def test_s010_ac_008_04_invalid_signature_rejected(tmp_path: Path) -> None:
    with sh_app(tmp_path) as rig:
        use_minutes(rig, 5400)
        response = inbound(rig, signature="bad")

    assert response.status_code == 403  # type: ignore[attr-defined]
    assert "<Stream" not in response.text  # type: ignore[attr-defined]
    assert rig.messaging.messages == []


def test_s010_ac_008_04b_global_token_does_not_validate_a_selfhosted_tenant(
    tmp_path: Path,
) -> None:
    with sh_app(tmp_path) as rig:
        params = {"To": VOICE_NUMBER, "From": CALLER, "CallSid": "CA1"}
        response = post_twilio(rig.client, VOICE, params)

    assert response.status_code == 403


def test_s010_ac_008_05_unknown_called_number(tmp_path: Path) -> None:
    with sh_app(tmp_path) as rig:
        params = {"To": "+34910009999", "From": CALLER, "CallSid": "CA1"}
        response = post_twilio(rig.client, VOICE, params)

    assert response.status_code == 404
    assert response.json()["code"] == "UNKNOWN_TENANT"


def test_s010_ac_008_06_call_not_cut_mid_call(tmp_path: Path) -> None:
    with sh_app(tmp_path) as rig:
        use_minutes(rig, 5370)
        connected = inbound(rig, "CA2")
        payload = end_of_call(called_number=VOICE_NUMBER, call_id="CA2", duration_seconds=300)
        rig.sessions.save("CA2", make_result())
        finished = post_signed(rig.client, EOC, payload, TEST_SECRET)

    assert "<Stream" in connected.text  # type: ignore[attr-defined]
    assert finished.status_code == 200
    used = SqliteVoiceUsageStore(rig.session).used_seconds("sh", "2026-11")
    assert used == 5670


def test_s010_ac_008_07_media_stream_url_unset_while_minutes_remain(tmp_path: Path) -> None:
    with sh_app(tmp_path, media_url=None) as rig:
        use_minutes(rig, 5000)
        response = inbound(rig)

    assert response.status_code == 503  # type: ignore[attr-defined]
    assert response.json()["code"] == "MEDIA_STREAM_NOT_CONFIGURED"  # type: ignore[attr-defined]
    assert "<Stream" not in response.text  # type: ignore[attr-defined]


def test_s010_ac_008_07b_unset_url_is_fine_when_minutes_are_exhausted(tmp_path: Path) -> None:
    with sh_app(tmp_path, media_url=None) as rig:
        use_minutes(rig, 5400)
        response = inbound(rig)

    assert "<Reject/>" in response.text  # type: ignore[attr-defined]
