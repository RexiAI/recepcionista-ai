"""Acceptance tests for spec 007 AC-009-01 .. AC-009-04 — per-tenant app secret removed."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

from app.core.tenant_loader import load_tenants
from app.domain.errors import TenantConfigError
from tests.support.whatsapp import wa_data

EXAMPLE = Path("config/tenants/example.yml")


def meta_data() -> dict[str, Any]:
    data = wa_data()
    data["whatsapp"] = {
        "provider": "meta_cloud",
        "phone_number_id": "111",
        "access_token_env": "WA_TOKEN",
        "templates": {"missed_call_followup": "missed_call_v1"},
    }
    return data


def load(tmp_path: Path, data: dict[str, Any]) -> Any:
    (tmp_path / "t1.yml").write_text(yaml.safe_dump(data), encoding="utf-8")
    return load_tenants(tmp_path)


@pytest.fixture(autouse=True)
def _env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WA_TOKEN", "tok")


def test_ac_009_01_app_secret_env_is_rejected(tmp_path: Path) -> None:
    data = meta_data()
    data["whatsapp"]["app_secret_env"] = "WA_APP_SECRET"

    with pytest.raises(TenantConfigError) as caught:
        load(tmp_path, data)

    assert "whatsapp.app_secret_env" in str(caught.value)


def test_ac_009_02_meta_cloud_loads_without_app_secret_env(tmp_path: Path) -> None:
    assert load(tmp_path, meta_data())["t1"].whatsapp.provider == "meta_cloud"


def test_ac_009_03_access_token_env_still_required(tmp_path: Path) -> None:
    data = meta_data()
    del data["whatsapp"]["access_token_env"]

    with pytest.raises(TenantConfigError) as caught:
        load(tmp_path, data)

    assert "whatsapp.access_token_env" in str(caught.value)


def test_ac_009_04_example_documents_the_global_secret() -> None:
    text = EXAMPLE.read_text(encoding="utf-8")

    assert "RECEPTIONIST_MESSAGING_APP_SECRET" in text
    assert "app_secret_env" not in text
