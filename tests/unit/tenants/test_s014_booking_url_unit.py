"""Unit tests for spec 014 booking_url edges the acceptance scenarios do not reach."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from app.core.tenant_config import TenantConfig
from tests.support.builders import make_tenant_data
from tests.support.deploy import ROOT


def valid(**overrides: Any) -> dict[str, Any]:
    return make_tenant_data(**overrides)


def error_keys(data: dict[str, Any]) -> list[tuple[Any, ...]]:
    with pytest.raises(ValidationError) as caught:
        TenantConfig.model_validate(data)
    return [err["loc"] for err in caught.value.errors()]


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com",
        "https://example.com:8443/book/acme",
        "https://example.com/book/acme?ref=wa#top",
        "https://sub.example.co.uk/a/b/c",
    ],
)
def test_origin_port_path_query_and_fragment_are_accepted(url: str) -> None:
    assert TenantConfig.model_validate(valid(booking_url=url)).booking_url == url


@pytest.mark.parametrize(
    "url",
    ["http://example.com", "example.com/x", "https://", "", "//example.com/x"],
)
def test_every_non_https_or_hostless_value_is_rejected(url: str) -> None:
    assert ("booking_url",) in error_keys(valid(booking_url=url))


def test_rejected_value_names_the_absolute_https_host_rule() -> None:
    with pytest.raises(ValidationError) as caught:
        TenantConfig.model_validate(valid(booking_url="http://example.com/book"))

    message = caught.value.errors()[0]["msg"]

    assert "https" in message and "host" in message


def test_misspelled_top_level_key_is_still_forbidden() -> None:
    assert ("booking_uri",) in error_keys(valid(booking_uri="https://example.com"))


def test_no_environment_sibling_is_added() -> None:
    assert "booking_url_env" not in TenantConfig.model_fields


def test_booking_url_relaxes_no_other_requirement() -> None:
    data = valid(booking_url="https://example.com/book/acme")

    config = TenantConfig.model_validate(data)

    assert config.calendar.provider == "in_memory"
    assert len(config.staff) == 1
    assert config.plan.id == "us_premium_600"


def test_booksy_appears_nowhere_under_app() -> None:
    hits = [
        str(path)
        for path in (ROOT / "app").rglob("*.py")
        if "booksy" in path.read_text(encoding="utf-8").lower()
    ]

    assert hits == []
