"""Spec 008 Task 10: scripts/publish_wiki.sh against a local bare repo as the wiki remote."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/publish_wiki.sh"
SENTINEL = "tok-SENTINEL-8f3a91c2"
HTTPS_REMOTE = "https://127.0.0.1:9/owner/repo.wiki.git"


def git(*args: str, cwd: Path | None = None) -> str:
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True)
    return done.stdout


@pytest.fixture
def bare(tmp_path: Path) -> Path:
    remote = tmp_path / "wiki.git"
    git("init", "--bare", "-q", str(remote))
    return remote


def run(
    remote: str, *args: str, extra_env: dict[str, str] | None = None, path: str | None = None
) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k != "WIKI_PUSH_TOKEN"}
    env["WIKI_REMOTE_URL"] = remote
    env.update(extra_env or {})
    if path is not None:
        env["PATH"] = path
    return subprocess.run(
        ["bash", str(SCRIPT), *args], env=env, capture_output=True, text=True, check=False
    )


def commit_count(remote: Path) -> int:
    done = subprocess.run(
        ["git", "--git-dir", str(remote), "rev-list", "--all", "--count"],
        capture_output=True,
        text=True,
        check=False,
    )
    return int(done.stdout.strip() or 0)


def test_s008_ac_008_44_dry_run_by_default(bare: Path) -> None:
    result = run(str(bare))
    assert result.returncode == 0, result.stderr
    assert "Home.md" in result.stdout
    assert commit_count(bare) == 0


def test_s008_ac_008_45_push_publishes_the_pages(bare: Path) -> None:
    result = run(str(bare), "--push")
    assert result.returncode == 0, result.stderr
    published = set(git("--git-dir", str(bare), "ls-tree", "-r", "--name-only", "HEAD").split())
    assert published == {p.name for p in (ROOT / "docs/wiki").glob("*.md")}


def test_s008_ac_008_46_push_without_credentials_refuses() -> None:
    result = run(HTTPS_REMOTE, "--push")
    assert result.returncode != 0
    assert "WIKI_PUSH_TOKEN" in result.stderr


def test_s008_ac_008_47_token_never_in_argv_or_output(tmp_path: Path) -> None:
    real_git = shutil.which("git")
    assert real_git
    shim_dir, log = tmp_path / "shim", tmp_path / "argv.log"
    shim_dir.mkdir()
    shim = shim_dir / "git"
    shim.write_text(
        f'#!/usr/bin/env bash\nprintf "%s\\n" "$*" >> "{log}"\nexec "{real_git}" "$@"\n'
    )
    shim.chmod(0o755)
    result = run(
        HTTPS_REMOTE,
        "--push",
        extra_env={"WIKI_PUSH_TOKEN": SENTINEL},
        path=f"{shim_dir}:{os.environ['PATH']}",
    )
    assert log.exists()
    assert SENTINEL not in result.stdout + result.stderr
    assert SENTINEL not in log.read_text("utf-8")
