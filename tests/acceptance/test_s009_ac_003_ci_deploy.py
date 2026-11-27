"""Acceptance tests for spec 009 AC-003-01 .. AC-003-05 and AC-009-07, AC-009-08."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import Any

import yaml

from tests.support.deploy import ROOT, read_text

GUARD = "deploy skipped: secrets not configured"
GUARD_VARS = ("DEPLOY_HOST", "DEPLOY_SSH_KEY", "APP_DOMAIN", "REGISTRY_HOST", "REGISTRY_TOKEN")


def workflow() -> dict[Any, Any]:
    return yaml.safe_load(read_text(".github/workflows/deploy.yml"))  # type: ignore[no-any-return]


def steps(job: str) -> list[dict[str, Any]]:
    return workflow()["jobs"][job]["steps"]  # type: ignore[no-any-return]


def run_guard(tmp_path: Path, missing: str | None) -> tuple[subprocess.CompletedProcess[str], str]:
    out = tmp_path / "github_output"
    out.touch()
    env = {k: v for k, v in os.environ.items() if k not in GUARD_VARS}
    env.update({name: "x" for name in GUARD_VARS if name != missing})
    env["GITHUB_OUTPUT"] = str(out)
    result = subprocess.run(
        ["bash", str(ROOT / "scripts/deploy-guard.sh")],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    return result, out.read_text()


def test_s009_ac_003_01_push_to_main_builds_pushes_and_deploys() -> None:
    wf = workflow()
    build = " ".join(str(s) for s in steps("build"))
    deploy = wf["jobs"]["deploy"]

    assert "github.sha" in build and "push" in build
    assert deploy["needs"] == "build" or "build" in deploy["needs"]
    assert "github.event_name == 'push'" in deploy["if"]
    assert any("kamal deploy" in str(s.get("run", "")) for s in deploy["steps"])


def test_s009_ac_003_02_pull_request_builds_without_push_or_deploy() -> None:
    wf = workflow()
    push_steps = [s for s in steps("build") if "build-push-action" in str(s.get("uses", ""))]

    assert "pull_request" in wf[True]
    assert len(push_steps) == 1
    assert "github.event_name == 'push'" in str(push_steps[0]["with"]["push"])
    assert "github.event_name == 'push'" in wf["jobs"]["deploy"]["if"]


def test_s009_ac_003_03_missing_secret_skips_gracefully(tmp_path: Path) -> None:
    result, output = run_guard(tmp_path, missing="DEPLOY_HOST")

    assert result.returncode == 0
    assert GUARD in result.stdout
    assert "configured=false" in output


def test_s009_ac_009_07_missing_registry_secret_skips_gracefully(tmp_path: Path) -> None:
    result, output = run_guard(tmp_path, missing="REGISTRY_TOKEN")

    assert result.returncode == 0
    assert GUARD in result.stdout
    assert "configured=false" in output


def test_s009_guard_reports_configured_when_every_secret_is_set(tmp_path: Path) -> None:
    result, output = run_guard(tmp_path, missing=None)

    assert result.returncode == 0
    assert GUARD not in result.stdout
    assert "configured=true" in output


def test_s009_guard_covers_each_required_variable(tmp_path: Path) -> None:
    for name in GUARD_VARS:
        result, output = run_guard(tmp_path, missing=name)
        assert "configured=false" in output, name
        assert result.returncode == 0


def test_s009_deploy_steps_after_guard_are_conditional_on_it() -> None:
    deploy_steps = steps("deploy")
    names = [s.get("id") for s in deploy_steps]
    after = deploy_steps[names.index("guard") + 1 :]

    assert all("steps.guard.outputs.configured == 'true'" in str(s.get("if")) for s in after)


def test_s009_ac_003_04_actions_pinned_and_permissions_explicit() -> None:
    uses = re.findall(r"^\s*-?\s*uses:\s*(\S+)", read_text(".github/workflows/deploy.yml"), re.M)

    assert uses
    assert all(re.fullmatch(r".+@[0-9a-f]{40}", u) for u in uses)
    assert workflow()["permissions"] == {"contents": "read", "packages": "write"}


def test_s009_ac_003_05_secrets_reach_steps_via_env_not_run_bodies() -> None:
    runs = [str(s.get("run", "")) for job in ("build", "deploy") for s in steps(job)]

    assert not [r for r in runs if "${{ secrets." in r]


def test_s009_ac_009_08_python_comes_from_python_version_file() -> None:
    text = read_text(".github/workflows/deploy.yml")
    setup = [s for s in steps("deploy") if "setup-python" in str(s.get("uses", ""))]

    assert setup
    assert all(s["with"]["python-version-file"] == ".python-version" for s in setup)
    assert "$(cat .python-version)" in text
    assert not re.search(r"python-version:|PYTHON_VERSION=\d|\b3\.1\d\b", text)


def test_s009_build_tag_never_depends_on_registry_secret_unless_configured() -> None:
    build_step = next(s for s in steps("build") if "build-push-action" in str(s.get("uses", "")))
    tags = str(build_step["with"]["tags"])
    registry_branch, _, local_branch = tags.partition("||")

    assert "steps.guard.outputs.configured == 'true'" in registry_branch
    assert "secrets.REGISTRY_HOST" in registry_branch
    assert local_branch and "secrets." not in local_branch
    assert "github.sha" in local_branch
