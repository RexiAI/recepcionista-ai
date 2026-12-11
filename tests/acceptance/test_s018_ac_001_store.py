"""Spec 018 AC-001 (scenarios AC-018-01 .. 06) — TenantUser store."""

from __future__ import annotations

from pathlib import Path

from sqlmodel import Session

from app.domain.result import Err, Ok
from app.domain.tenant_user import UserError
from app.repositories.tenant_users import SqliteTenantUserStore
from tests.support.db import make_engine
from tests.support.tenant_users import DEFAULT, PHONE, add_user, user_store


def test_ac_018_01_create_valid_user(tmp_path: Path) -> None:
    with user_store(tmp_path) as store:
        result = store.create("t1", "Ana", PHONE, DEFAULT, "d" * 64)
        listed = store.list_by_tenant("t1")

    assert isinstance(result, Ok)
    assert [(u.name, u.phone) for u in listed] == [("Ana", PHONE)]


def test_ac_018_02_blank_name_rejected(tmp_path: Path) -> None:
    with user_store(tmp_path) as store:
        result = store.create("t1", "   ", PHONE, DEFAULT, "d" * 64)
        listed = store.list_by_tenant("t1")

    assert result == Err(UserError.EMPTY_NAME)
    assert listed == []


def test_ac_018_03_invalid_phone_rejected(tmp_path: Path) -> None:
    with user_store(tmp_path) as store:
        result = store.create("t1", "Ana", "600111222", DEFAULT, "d" * 64)
        listed = store.list_by_tenant("t1")

    assert result == Err(UserError.INVALID_PHONE)
    assert listed == []


def test_ac_018_04_duplicate_phone_same_tenant_rejected(tmp_path: Path) -> None:
    with user_store(tmp_path) as store:
        add_user(store)
        result = store.create("t1", "Luis", PHONE, DEFAULT, "e" * 64)

    assert result == Err(UserError.DUPLICATE_PHONE)


def test_ac_018_05_same_phone_other_tenant_allowed(tmp_path: Path) -> None:
    with user_store(tmp_path) as store:
        add_user(store, "t1")
        result = store.create("t2", "Ana", PHONE, DEFAULT, "e" * 64)
        t1 = store.list_by_tenant("t1")

    assert isinstance(result, Ok)
    assert [u.tenant_id for u in t1] == ["t1"]


def test_ac_018_06_users_persist_without_yaml_change(tmp_path: Path) -> None:
    yaml_file = tmp_path / "t1.yml"
    yaml_file.write_text("tenant_id: t1\n", encoding="utf-8")
    url = f"sqlite:///{tmp_path / 'users.db'}"
    engine = make_engine(url)
    with Session(engine) as first:
        add_user(SqliteTenantUserStore(first))
    with Session(make_engine(url)) as second:
        listed = SqliteTenantUserStore(second).list_by_tenant("t1")

    assert [u.name for u in listed] == ["Ana"]
    assert yaml_file.read_text(encoding="utf-8") == "tenant_id: t1\n"
