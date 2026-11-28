"""Property tests: invariants of the admin page's slot format, auth, CSRF and YAML save (005)."""

from __future__ import annotations

import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from app.core.row_title import check_row_title
from app.domain.result import Ok
from app.domain.slot_format import (
    PRESETS,
    ROW_TITLE_LIMIT,
    format_slot,
    validate_display_format,
)
from app.services.admin_auth import AdminAuth
from app.services.admin_settings import save_settings
from tests.support.admin import ADMIN_PASSWORD, NOW, SESSION_SECRET, tenant_yaml
from tests.support.builders import make_tenant

PRESET_FORMATS = [f"preset:{name}" for name in PRESETS]
NAMES = st.text(
    alphabet=st.characters(whitelist_categories=("Lu", "Ll"), max_codepoint=0x24F),
    min_size=1,
    max_size=30,
)
PLACEHOLDERS = ["{staff}", "{date}", "{weekday}"]
AUTH = AdminAuth(SESSION_SECRET, lambda: NOW)
SESSION = AUTH.read(AUTH.issue("acme"))
assert SESSION is not None
GOOD_TOKEN = AUTH.csrf_token(SESSION)


@given(fmt=st.sampled_from(PRESET_FORMATS), name=NAMES)
def test_s005_accepted_title_check_means_every_sampled_rendering_fits(fmt: str, name: str) -> None:
    config = make_tenant(staff=[{"name": name, "provider_id": "p1"}])
    zone = ZoneInfo(config.timezone)
    if check_row_title(fmt, config) is not None:
        return
    for day in range(9, 16):
        for hour, minute in ((10, 30), (12, 30)):
            start = datetime(2026, 11, day, hour, minute, tzinfo=zone)
            assert len(format_slot(fmt, name, start, config.locale, zone)) <= ROW_TITLE_LIMIT


@given(parts=st.lists(st.sampled_from(PLACEHOLDERS + ["-", " ", "x"]), max_size=8))
def test_s005_template_without_time_placeholder_is_rejected(parts: list[str]) -> None:
    assert validate_display_format("".join(parts)) is not None


@settings(deadline=None)
@given(wrong=st.text(max_size=30))
def test_s005_wrong_password_never_authenticates(wrong: str) -> None:
    stored = AUTH._hasher.hash(ADMIN_PASSWORD)
    assert AUTH.password_ok(stored, wrong) is (wrong == ADMIN_PASSWORD)
    assert AUTH.password_ok(None, wrong) is False


@given(tampered=st.text(max_size=80))
@example(tampered="tökén-ñ")
def test_s005_csrf_rejects_any_value_other_than_the_issued_token(tampered: str) -> None:
    assert SESSION is not None
    assert AUTH.valid_csrf(SESSION, tampered) is (tampered == GOOD_TOKEN)


@given(index=st.integers(0, 63), char=st.characters(whitelist_categories=("Ll", "Nd")))
@example(index=0, char="é")
def test_s005_csrf_rejects_a_single_character_change(index: int, char: str) -> None:
    assert SESSION is not None
    changed = GOOD_TOKEN[:index] + char + GOOD_TOKEN[index + 1 :]
    assert AUTH.valid_csrf(SESSION, changed) is (changed == GOOD_TOKEN)


@settings(suppress_health_check=[HealthCheck.too_slow], deadline=None)
@given(
    max_options=st.integers(1, 10),
    fmt=st.sampled_from(PRESET_FORMATS),
    visible=st.sets(st.sampled_from(["juan", "ana"]), min_size=1),
)
def test_s005_save_changes_only_allowlisted_keys_and_keeps_comments(
    max_options: int, fmt: str, visible: set[str]
) -> None:
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "acme.yml"
        path.write_text(tenant_yaml(), encoding="utf-8")
        before = yaml.safe_load(path.read_text(encoding="utf-8"))
        form = {
            "max_options": [str(max_options)],
            "display_format": [fmt],
            "visible_staff": sorted(visible),
        }
        result = save_settings(path, form)
        text = path.read_text(encoding="utf-8")
    after = yaml.safe_load(text)
    assert isinstance(result, Ok)
    for data in (before, after):
        data["slots"].pop("max_options")
        data["slots"].pop("display_format")
        for member in data["staff"]:
            member.pop("visible")
    assert before == after
    assert "# acme tenant file" in text and "# owner contact" in text and "# keep small" in text
