"""Spec 018 AC-006 (scenarios AC-018-32 .. 36) — Calendly read-only sync."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.support.admin import admin_rig
from tests.support.tenant_users import (
    EVENT_URI,
    EVENT_URL,
    CalendlyStub,
    app_store,
    connect_calendly,
    post_user,
    seed_user,
    user_url,
)


def test_ac_018_32_event_types_listed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    stub = CalendlyStub()
    with admin_rig(tmp_path, monkeypatch) as rig:
        connect_calendly(rig, stub)
        user = seed_user(rig)

        html = rig.client.get(user_url(user)).text

    assert "30min" in html
    assert stub.methods == {"GET"}
    assert [r.url.path for r in stub.requests] == ["/users/me", "/event_types"]


def test_ac_018_33_choosing_an_event_type_stores_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stub = CalendlyStub()
    with admin_rig(tmp_path, monkeypatch) as rig:
        connect_calendly(rig, stub)
        user = seed_user(rig)

        response = post_user(rig, user, "calendar", {"event_type": EVENT_URI})
        with app_store(rig) as store:
            stored = store.get("acme", user.id)

    assert response.status_code == 200
    assert stored is not None
    assert (stored.calendly_event_type_uri, stored.calendly_scheduling_url) == (
        EVENT_URI,
        EVENT_URL,
    )
    assert stub.methods == {"GET"}


def test_ac_018_34_uri_not_in_list_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        connect_calendly(rig, CalendlyStub())
        user = seed_user(rig)

        response = post_user(
            rig, user, "calendar", {"event_type": "https://api.calendly.com/event_types/X"}
        )
        with app_store(rig) as store:
            stored = store.get("acme", user.id)

    assert 400 <= response.status_code < 500
    assert stored is not None
    assert (stored.calendly_event_type_uri, stored.calendly_scheduling_url) == (None, None)


def test_ac_018_35_upstream_error_not_leaked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        connect_calendly(rig, CalendlyStub(401, "token abc123 invalid"))
        user = seed_user(rig)

        html = rig.client.get(user_url(user)).text

    assert "could not be reached" in html and "abc123" not in html


def test_ac_018_36_unconfigured_credential_is_not_connected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        connect_calendly(rig, None)
        user = seed_user(rig)

        html = rig.client.get(user_url(user)).text

    assert "Calendar not connected" in html
