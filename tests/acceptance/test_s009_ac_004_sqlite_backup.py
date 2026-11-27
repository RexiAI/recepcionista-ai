"""Acceptance tests for spec 009 AC-004-01 .. AC-004-08 and AC-009-09 .. AC-009-11."""

from __future__ import annotations

import gzip
import sqlite3
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from tests.support.deploy import ROOT, host_tool_env, vendor_hits

BACKUP = ROOT / "scripts/backup-sqlite.sh"
RESTORE = ROOT / "scripts/restore-sqlite.sh"
REMOTE = "offsite"
PREFIX = "recepcionista/db"


@dataclass
class Rig:
    tmp: Path
    env: dict[str, str]
    db: Path
    extra: dict[str, str] = field(default_factory=dict)

    @property
    def remote_dir(self) -> Path:
        return Path(self.env["FAKE_RCLONE_ROOT"]) / REMOTE / PREFIX

    def seed(self, names: list[str]) -> None:
        self.remote_dir.mkdir(parents=True, exist_ok=True)
        for name in names:
            (self.remote_dir / name).write_bytes(b"old")

    def listing(self) -> list[str]:
        return sorted(p.name for p in self.remote_dir.glob("*")) if self.remote_dir.exists() else []

    def run(self, script: Path, *args: str, **env: str) -> subprocess.CompletedProcess[str]:
        merged = {**self.env, **env}
        return subprocess.run(
            ["bash", str(script), *args], env=merged, capture_output=True, text=True, check=False
        )

    def backup(self, date: str = "2026-11-25", **env: str) -> subprocess.CompletedProcess[str]:
        return self.run(BACKUP, **{"BACKUP_DATE": date, **env})


def make_db(path: Path, value: str) -> None:
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE IF NOT EXISTS note (body TEXT)")
        connection.execute("DELETE FROM note")
        connection.execute("INSERT INTO note VALUES (?)", (value,))


def rows(path: Path) -> list[str]:
    with sqlite3.connect(path) as connection:
        return [r[0] for r in connection.execute("SELECT body FROM note")]


@pytest.fixture
def rig(tmp_path: Path) -> Rig:
    env = host_tool_env(tmp_path)
    db = tmp_path / "app.db"
    make_db(db, "hello")
    env.update(
        RECEPTIONIST_DATABASE_URL=f"sqlite:///{db}",
        BACKUP_REMOTE=REMOTE,
        BACKUP_PATH=PREFIX,
    )
    env.pop("BACKUP_RETAIN", None)
    return Rig(tmp_path, env, db)


def days(first: int, count: int, month: str = "2026-10") -> list[str]:
    return [f"app-{month}-{first + i:02d}.db.gz" for i in range(count)]


def test_s009_ac_004_01_snapshot_uploaded_with_dated_name(rig: Rig) -> None:
    result = rig.backup()

    assert result.returncode == 0, result.stderr
    assert rig.listing() == ["app-2026-11-25.db.gz"]
    restored = rig.tmp / "check.db"
    restored.write_bytes(gzip.decompress((rig.remote_dir / "app-2026-11-25.db.gz").read_bytes()))
    assert rows(restored) == ["hello"]


def test_s009_ac_004_02_retention_keeps_30_newest(rig: Rig) -> None:
    oct_days = [f"app-2026-10-{d}.db.gz" for d in range(26, 32)]
    nov_days = [f"app-2026-11-{d:02d}.db.gz" for d in range(1, 25)]
    rig.seed(oct_days + nov_days)

    result = rig.backup()

    assert result.returncode == 0, result.stderr
    assert len(rig.listing()) == 30
    assert "app-2026-10-26.db.gz" not in rig.listing()
    assert "app-2026-11-25.db.gz" in rig.listing()


def test_s009_ac_004_03_fewer_than_30_copies_nothing_deleted(rig: Rig) -> None:
    rig.seed(["app-2026-11-22.db.gz", "app-2026-11-23.db.gz", "app-2026-11-24.db.gz"])

    result = rig.backup()

    assert result.returncode == 0, result.stderr
    assert len(rig.listing()) == 4


def test_s009_ac_004_04_missing_db_fails_without_upload(rig: Rig) -> None:
    rig.db.unlink()

    result = rig.backup()

    assert result.returncode != 0
    assert rig.listing() == []


def test_s009_ac_004_05_unset_remote_fails_naming_it(rig: Rig) -> None:
    del rig.env["BACKUP_REMOTE"]

    result = rig.backup()

    assert result.returncode != 0
    assert "BACKUP_REMOTE" in result.stderr


def test_s009_ac_004_06_upload_failure_fails_and_cleans_up(rig: Rig) -> None:
    rig.seed(days(1, 31))
    before = rig.listing()

    result = rig.backup(FAKE_RCLONE_FAIL="1")

    assert result.returncode != 0
    assert rig.listing() == before
    assert list(Path(rig.env["TMPDIR"]).iterdir()) == []


def test_s009_temp_snapshot_removed_after_success(rig: Rig) -> None:
    rig.backup()

    assert list(Path(rig.env["TMPDIR"]).iterdir()) == []


def test_s009_ac_004_07_restore_verifies_then_replaces(rig: Rig) -> None:
    rig.backup()
    make_db(rig.db, "changed since")

    result = rig.run(RESTORE, "2026-11-25")

    assert result.returncode == 0, result.stderr
    assert rows(rig.db) == ["hello"]
    assert list(Path(rig.env["TMPDIR"]).iterdir()) == []


def test_s009_ac_004_08_corrupt_backup_not_restored(rig: Rig) -> None:
    rig.seed([])
    (rig.remote_dir / "app-2026-11-25.db.gz").write_bytes(
        gzip.compress(b"this is not a sqlite database" * 50)
    )
    make_db(rig.db, "keep me")

    result = rig.run(RESTORE, "2026-11-25")

    assert result.returncode != 0
    assert rows(rig.db) == ["keep me"]


def test_s009_restore_without_a_date_fails(rig: Rig) -> None:
    assert rig.run(RESTORE).returncode != 0


def test_s009_restore_rejects_a_malformed_date(rig: Rig) -> None:
    result = rig.run(RESTORE, "../etc/passwd")

    assert result.returncode != 0


def test_s009_restore_missing_backup_leaves_db_unchanged(rig: Rig) -> None:
    result = rig.run(RESTORE, "2026-01-01")

    assert result.returncode != 0
    assert rows(rig.db) == ["hello"]


def test_s009_ac_009_09_retention_configurable(rig: Rig) -> None:
    rig.seed(days(20, 5))

    result = rig.backup(BACKUP_RETAIN="5")

    assert result.returncode == 0, result.stderr
    assert len(rig.listing()) == 5
    assert "app-2026-10-20.db.gz" not in rig.listing()


@pytest.mark.parametrize("value", ["0", "-1", "abc", "1.5", ""])
def test_s009_ac_009_10_invalid_retention_refused(rig: Rig, value: str) -> None:
    result = rig.backup(BACKUP_RETAIN=value)

    assert result.returncode != 0
    assert "BACKUP_RETAIN" in result.stderr
    assert rig.listing() == []


def test_s009_backup_path_defaults_when_unset(rig: Rig) -> None:
    del rig.env["BACKUP_PATH"]

    result = rig.backup()

    default_dir = Path(rig.env["FAKE_RCLONE_ROOT"]) / REMOTE / "recepcionista/db"
    assert result.returncode == 0, result.stderr
    assert [p.name for p in default_dir.iterdir()] == ["app-2026-11-25.db.gz"]


def test_s009_backup_defaults_to_todays_utc_date(rig: Rig) -> None:
    result = rig.run(BACKUP)

    today = subprocess.run(["date", "-u", "+%F"], capture_output=True, text=True).stdout.strip()
    assert result.returncode == 0, result.stderr
    assert rig.listing() == [f"app-{today}.db.gz"]


def test_s009_ac_009_11_backup_scripts_are_provider_neutral() -> None:
    for script in (BACKUP, RESTORE):
        text = script.read_text(encoding="utf-8")
        words = text.replace("_", " ").replace("-", " ").lower().split()
        assert [t for t in words if vendor_hits(t.upper())] == [], script.name
