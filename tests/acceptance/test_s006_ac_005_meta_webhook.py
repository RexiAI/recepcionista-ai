"""Acceptance tests for spec 006 AC-005-01 .. AC-005-07 — Meta WhatsApp webhook."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from tests.support.whatsapp import (
    meta_payload,
    post_meta,
    slot,
    wa_app,
)

PATH = "/v1/webhooks/meta"


def test_ac_005_01_verification_challenge(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        response = rig.client.get(
            PATH,
            params={"hub.mode": "subscribe", "hub.verify_token": "vt", "hub.challenge": "123"},
        )

    assert response.status_code == 200
    assert response.text == "123"


def test_ac_005_02_wrong_verify_token(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        response = rig.client.get(
            PATH,
            params={"hub.mode": "subscribe", "hub.verify_token": "nope", "hub.challenge": "123"},
        )

    assert response.status_code == 403


def test_ac_005_03_verify_token_unset(tmp_path: Path) -> None:
    with wa_app(tmp_path, verify_token=None) as rig:
        response = rig.client.get(
            PATH,
            params={"hub.mode": "subscribe", "hub.verify_token": "vt", "hub.challenge": "123"},
        )

    assert response.status_code == 503


def test_ac_005_04_invalid_signature(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        response = post_meta(rig.client, meta_payload(), sig="sha256=deadbeef")

    assert response.status_code == 401
    assert rig.wa.messaging.messages == []


def test_ac_005_04b_missing_signature(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        response = rig.client.post(PATH, json=meta_payload())

    assert response.status_code == 401


def test_ac_005_05_unknown_phone_number_id(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with wa_app(tmp_path) as rig, caplog.at_level(logging.WARNING):
        response = post_meta(rig.client, meta_payload(phone_number_id="999"))

    assert response.status_code == 200
    assert any("999" in r.getMessage() for r in caplog.records)
    assert rig.wa.messaging.messages == []


def test_ac_005_06_duplicate_delivery(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        post_meta(rig.client, meta_payload(wamid="w1"))
        first = len(rig.wa.messaging.messages)
        again = post_meta(rig.client, meta_payload(wamid="w1"))

    assert first == 1
    assert again.status_code == 200
    assert len(rig.wa.messaging.messages) == first


def test_ac_005_07_plain_text_ignored(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        rig.wa.calendar.slots = [slot(2, 10)]
        response = post_meta(rig.client, meta_payload(kind="text"))

    assert response.status_code == 200
    (sent,) = rig.wa.messaging.messages
    assert sent.kind == "buttons"
    assert [b.title for b in sent.buttons] == ["Cita", "Reserva", "Otro"]
    assert rig.wa.calendar.booked == []


def test_ac_005_08_template_quick_reply_routes_to_slot_offer(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        post_meta(rig.client, meta_payload(kind="button", wamid="w9"))

    assert [m.kind for m in rig.wa.messaging.messages] == ["text"]  # no slots: apology
