"""Property tests: invariants of phone validation, tenant routing and the config schema."""

from __future__ import annotations

import phonenumbers
import yaml
from hypothesis import given, settings
from hypothesis import strategies as st

from app.core.tenant_config import TenantConfig
from app.core.tenants import TenantContainer, TenantRegistry
from app.domain.phones import is_valid_for_country
from tests.support.builders import es_followup, make_tenant, make_tenant_data

REGIONS = sorted(phonenumbers.SUPPORTED_REGIONS)
TENANT_ID = st.from_regex(r"[a-z][a-z0-9_]{0,15}", fullmatch=True)
WA_ID = st.from_regex(r"[0-9]{4,12}", fullmatch=True)


@given(text=st.text(max_size=40), country=st.sampled_from(REGIONS))
def test_phone_validation_never_raises_and_returns_bool(text: str, country: str) -> None:
    assert isinstance(is_valid_for_country(text, country), bool)


@given(country=st.sampled_from(REGIONS))
def test_example_number_is_valid_for_its_own_region(country: str) -> None:
    example = phonenumbers.example_number(country)
    if example is None:
        return
    number = phonenumbers.format_number(example, phonenumbers.PhoneNumberFormat.E164)
    assert is_valid_for_country(number, country)


@given(text=st.text(max_size=30).filter(lambda t: not t.startswith("+")))
def test_numbers_without_plus_are_never_valid(text: str) -> None:
    assert not is_valid_for_country(text, "US")


def _container(config: TenantConfig) -> TenantContainer:
    stub = object()
    return TenantContainer(config, stub, stub, stub, None)  # type: ignore[arg-type]


@settings(max_examples=50)
@given(
    ids=st.lists(
        st.tuples(TENANT_ID, WA_ID),
        min_size=1,
        max_size=6,
        unique_by=(lambda t: t[0], lambda t: t[1]),
    ),
    unknown=st.text(min_size=1, max_size=10).map(lambda s: "~" + s),
)
def test_registry_routes_each_identifier_to_exactly_its_tenant(
    ids: list[tuple[str, str]], unknown: str
) -> None:
    configs = [
        make_tenant(
            **es_followup(
                tenant_id=tid,
                whatsapp={"provider": "in_memory", "phone_number_id": wa, "templates": {}},
            )
        )
        for tid, wa in ids
    ]
    registry = TenantRegistry(_container(c) for c in configs)
    for config in configs:
        container = registry.by_tenant_id(config.tenant_id)
        assert container is not None and container.config is config
        by_wa = registry.by_whatsapp_phone_number_id(config.whatsapp.phone_number_id)
        assert by_wa is container
    assert registry.by_tenant_id(unknown) is None
    assert registry.by_whatsapp_phone_number_id(unknown) is None
    assert registry.by_called_number(unknown) is None


@given(
    tenant_id=TENANT_ID,
    max_options=st.integers(min_value=1, max_value=10),
    length=st.integers(min_value=5, max_value=480),
    horizon=st.integers(min_value=1, max_value=60),
)
def test_schema_round_trips_through_dump_and_yaml(
    tenant_id: str, max_options: int, length: int, horizon: int
) -> None:
    slots = {
        "max_options": max_options,
        "slot_length_minutes": length,
        "booking_horizon_days": horizon,
        "display_format": "preset:es",
    }
    config = make_tenant(tenant_id=tenant_id, slots=slots)
    dumped = config.model_dump(mode="json")
    assert TenantConfig.model_validate(dumped) == config
    assert TenantConfig.model_validate(yaml.safe_load(yaml.safe_dump(dumped))) == config
    assert make_tenant_data(tenant_id=tenant_id)["tenant_id"] == config.tenant_id
