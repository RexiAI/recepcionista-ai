"""Acceptance tests for spec 007 AC-001-01 .. AC-001-10 — global Meta app secret."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from app.core.config import Settings
from tests.support.whatsapp import (
    APP_SECRET,
    meta_payload,
    meta_signature,
    post_meta,
    post_meta_raw,
    wa_app,
)

TEXT = {"kind": "text"}


def test_ac_001_01_valid_signature_accepted(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        response = post_meta(rig.client, meta_payload(**TEXT))

    assert response.status_code == 200
    assert len(rig.wa.messaging.messages) == 1


def test_ac_001_02_mismatched_signature_rejected(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        response = post_meta(rig.client, meta_payload(**TEXT), secret="other")

    assert response.status_code == 401
    assert rig.wa.messaging.messages == []


def test_ac_001_03_missing_header_rejected(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        response = post_meta_raw(rig.client, json.dumps(meta_payload()).encode(), None)

    assert response.status_code == 401


def test_ac_001_04_malformed_header_rejected(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        response = post_meta(rig.client, meta_payload(), sig="md5=abc")

    assert response.status_code == 401


def test_ac_001_05_unconfigured_secret_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("RECEPTIONIST_MESSAGING_APP_SECRET", raising=False)
    with wa_app(tmp_path, app_secret=None) as rig:
        response = post_meta(rig.client, meta_payload(**TEXT))

    assert response.status_code == 503
    assert rig.wa.messaging.messages == []


def test_ac_001_05b_secret_is_read_from_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("RECEPTIONIST_MESSAGING_APP_SECRET", "from-env")

    assert Settings(_env_file=None).messaging_app_secret == "from-env"


def test_ac_001_06_signature_checked_before_tenant_lookup(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with wa_app(tmp_path) as rig, caplog.at_level(logging.WARNING):
        response = post_meta(rig.client, meta_payload(phone_number_id="999"), sig="sha256=00")

    assert response.status_code == 401
    assert not any("999" in r.getMessage() for r in caplog.records)


def test_ac_001_07_signature_checked_before_json_parsing(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        response = post_meta_raw(rig.client, b"{not json", "sha256=00")

    assert response.status_code == 401


def test_ac_001_08_one_global_secret_serves_all_tenants(tmp_path: Path) -> None:
    second = {"tenant_id": "t2", "whatsapp": {"provider": "in_memory", "phone_number_id": "222"}}
    with wa_app(tmp_path, extra_tenants=[second]) as rig:
        first = post_meta(rig.client, meta_payload(phone_number_id="111", **TEXT))
        other = post_meta(rig.client, meta_payload(phone_number_id="222", **TEXT))
        (extra,) = rig.others

    assert (first.status_code, other.status_code) == (200, 200)
    assert len(rig.wa.messaging.messages) == 1 and len(extra.messaging.messages) == 1


def test_ac_001_09_signature_is_over_raw_bytes(tmp_path: Path) -> None:
    body = json.dumps(meta_payload(**TEXT), indent=4).encode()
    with wa_app(tmp_path) as rig:
        response = post_meta_raw(rig.client, body, meta_signature(body, APP_SECRET))

    assert response.status_code == 200


def test_ac_001_10_empty_secret_fails_closed(tmp_path: Path) -> None:
    with wa_app(tmp_path, app_secret="") as rig:
        response = post_meta(rig.client, meta_payload(), secret="")

    assert response.status_code == 503
