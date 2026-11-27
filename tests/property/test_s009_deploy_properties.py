"""Property tests: deploy secret list and backup retention (009)."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import re
import tempfile
from datetime import date
from pathlib import Path

import yaml
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.acceptance.test_s009_ac_004_sqlite_backup import PREFIX, REMOTE, Rig, make_db
from tests.support.deploy import DEPLOY_SECRETS, host_tool_env, settings_fields, vendor_hits

_spec = importlib.util.spec_from_file_location("s009_deploy_secrets", DEPLOY_SECRETS)
assert _spec is not None and _spec.loader is not None
deploy_secrets = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(deploy_secrets)

ROLE_NAME = st.from_regex(r"[A-Z][A-Z0-9_]{2,15}", fullmatch=True).filter(
    lambda name: not vendor_hits(name) and "B2" not in name.split("_")
)
TENANT_KEY = st.from_regex(r"[a-z]{1,8}_env", fullmatch=True)
BACKUP_DATES = st.sets(st.dates(min_value=date(2020, 1, 1)), min_size=0, max_size=12)


def _secrets_output(refs: list[dict[str, str]]) -> list[str]:
    with tempfile.TemporaryDirectory() as tmp:
        for index, mapping in enumerate(refs):
            (Path(tmp) / f"t{index}.yml").write_text(yaml.safe_dump(mapping), encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            assert deploy_secrets.main(["--tenants-dir", tmp]) == 0
    return out.getvalue().split()


@settings(max_examples=40, deadline=None)
@given(st.lists(st.dictionaries(TENANT_KEY, ROLE_NAME, max_size=4), max_size=4))
def test_s009_secret_list_has_no_vendor_names_and_all_platform_secrets(
    refs: list[dict[str, str]],
) -> None:
    names = _secrets_output(refs)

    assert [
        n
        for n in names
        if vendor_hits(n)
        and n not in deploy_secrets.platform_secrets()
        and not n.startswith("RECEPTIONIST_")
    ] == []
    platform = {f"RECEPTIONIST_{f.upper()}" for f in deploy_secrets.SECRET_FIELDS}
    assert platform <= set(names)
    assert {f for f in deploy_secrets.SECRET_FIELDS} <= settings_fields()
    expected_tenant = {v for mapping in refs for v in mapping.values()}
    assert expected_tenant <= set(names)


@settings(max_examples=40, deadline=None)
@given(st.lists(st.dictionaries(TENANT_KEY, ROLE_NAME, max_size=4), max_size=4))
def test_s009_secret_list_is_sorted_unique_and_deterministic(
    refs: list[dict[str, str]],
) -> None:
    first = _secrets_output(refs)

    assert first == sorted(set(first))
    assert first == _secrets_output(list(reversed(refs)))


@settings(max_examples=15, deadline=None)
@given(BACKUP_DATES, st.integers(min_value=1, max_value=15))
def test_s009_backup_retention_keeps_exactly_the_newest_n(dates: set[date], retain: int) -> None:
    with tempfile.TemporaryDirectory() as tmp_name:
        tmp = Path(tmp_name)
        env = host_tool_env(tmp)
        db = tmp / "app.db"
        make_db(db, "x")
        env.update(
            RECEPTIONIST_DATABASE_URL=f"sqlite:///{db}", BACKUP_REMOTE=REMOTE, BACKUP_PATH=PREFIX
        )
        rig = Rig(tmp, env, db)
        names = {f"app-{d.isoformat()}.db.gz" for d in dates}
        rig.seed(sorted(names))
        today = "2030-01-01"

        result = rig.backup(today, BACKUP_RETAIN=str(retain))

        assert result.returncode == 0, result.stderr
        expected = sorted(names | {f"app-{today}.db.gz"})[-retain:]
        assert rig.listing() == expected
        assert all(re.fullmatch(r"app-\d{4}-\d{2}-\d{2}\.db\.gz", n) for n in rig.listing())
