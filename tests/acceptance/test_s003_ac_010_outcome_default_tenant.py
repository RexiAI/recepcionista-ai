"""Acceptance tests for spec 003 AC-010-01 .. AC-010-02 — outcome uses tenant default."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.core.tenant_config import TenantConfig
from tests.support.builders import make_tenant
from tests.support.rig import running_app

BODY = {
    "name": "Pat Rivera",
    "callbackPhone": "+13055550100",
    "serviceAddress": "1200 Biscayne Blvd, Miami FL",
    "problemDescription": "the kitchen faucet is dripping",
    "urgency": "SOON",
    "preferredLanguage": "EN",
}


def acme() -> TenantConfig:
    return make_tenant(
        owner_phone="+13055550102",
        voice={"provider": "in_memory", "phone_number": "+13055550121"},
        whatsapp={"provider": "in_memory", "phone_number_id": "1002"},
    )


@pytest.mark.integration
def test_ac_010_01_default_tenants_owner_is_notified(tmp_path: Path) -> None:
    tenants = {
        "default": make_tenant(tenant_id="default", owner_phone="+13055550101"),
        "acme": acme(),
    }

    with running_app(tmp_path, tenants=tenants) as rig:
        response = rig.client.post("/v1/calls/c1/outcome", json=BODY)

    assert response.status_code == 200
    assert [to for to, _ in rig.sms.messages] == ["+13055550101"]


@pytest.mark.integration
def test_ac_010_02_missing_default_tenant_is_404(tmp_path: Path) -> None:
    with running_app(tmp_path, tenants={"acme": acme()}) as rig:
        response = rig.client.post("/v1/calls/c1/outcome", json=BODY)

    assert response.status_code == 404
    assert response.json()["code"] == "UNKNOWN_TENANT"
