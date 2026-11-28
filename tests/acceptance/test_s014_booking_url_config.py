"""Acceptance tests for spec 014 AC-014-01 .. AC-014-10 — the booking_url tenant key."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from app.core.tenant_config import TenantConfig
from app.core.tenant_loader import load_tenants
from app.domain.errors import TenantConfigError
from tests.support.builders import make_tenant_data
from tests.support.deploy import ROOT

BOOKING_URL = "https://example.com/book/acme"
EXAMPLE = ROOT / "config/tenants/example.yml"
VALIDATOR = ROOT / "app/core/tenant_config.py"


def valid(**overrides: Any) -> dict[str, Any]:
    return make_tenant_data(**overrides)


def failed_keys(data: dict[str, Any]) -> set[str]:
    with pytest.raises(ValidationError) as caught:
        TenantConfig.model_validate(data)
    return {".".join(str(part) for part in err["loc"]) for err in caught.value.errors()}


def test_ac_014_01_a_valid_https_booking_url_loads() -> None:
    config = TenantConfig.model_validate(valid(booking_url=BOOKING_URL))

    assert config.booking_url == BOOKING_URL


def test_ac_014_02_an_http_url_is_rejected() -> None:
    assert "booking_url" in failed_keys(valid(booking_url="http://example.com/book/acme"))


def test_ac_014_03_a_relative_value_is_rejected() -> None:
    assert "booking_url" in failed_keys(valid(booking_url="example.com/book/acme"))


def test_ac_014_04_an_https_url_without_a_host_is_rejected() -> None:
    assert "booking_url" in failed_keys(valid(booking_url="https://"))


def test_ac_014_05_the_empty_string_is_rejected() -> None:
    assert "booking_url" in failed_keys(valid(booking_url=""))


def test_ac_014_06_the_key_is_optional() -> None:
    assert TenantConfig.model_validate(valid()).booking_url is None


def test_ac_014_07_any_https_host_is_accepted() -> None:
    urls = ("https://booksy.com/b/acme", "https://agenda.example.net/acme")

    loaded = [TenantConfig.model_validate(valid(booking_url=url)).booking_url for url in urls]

    assert loaded == list(urls)
    source = VALIDATOR.read_text(encoding="utf-8").lower()
    assert "booksy" not in source
    assert "agenda.example.net" not in source
    assert re.search(r"allowlist|denylist|blocklist|allowed_hosts|denied_hosts", source) is None


def test_ac_014_08_booksy_is_still_not_a_calendar_provider() -> None:
    keys = failed_keys(valid(booking_url=BOOKING_URL, calendar={"provider": "booksy"}))

    assert "calendar.provider" in keys


def test_ac_014_09_an_invalid_value_fails_tenant_loading(tmp_path: Path) -> None:
    data = valid(tenant_id="acme", booking_url="http://example.com/book/acme")
    (tmp_path / "acme.yml").write_text(yaml.safe_dump(data), encoding="utf-8")

    with pytest.raises(TenantConfigError) as caught:
        load_tenants(tmp_path)

    message = str(caught.value)
    assert "acme.yml" in message and "booking_url" in message


def test_ac_014_10_example_yml_documents_booking_url() -> None:
    text = EXAMPLE.read_text(encoding="utf-8")
    documented = [line for line in text.splitlines() if "booking_url" in line]

    assert documented
    assert any("https://" in line for line in documented)
    assert "no credentials" in text.lower()
