"""Stress-proof harness: repeat pytest node IDs in parallel while CPU burners run.

Usage::

    python scripts/stress_tests.py [--runs N] [--workers M] [--load K] [NODE_ID ...]
    python scripts/stress_tests.py --list-targets

Each run is a fresh ``pytest`` subprocess (no shell), so a contention flake shows up as a
failed run rather than as shared-state noise. ``--load`` starts that many CPU burners for the
duration of the matrix and reaps them before exit.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_LIMIT = 4000
BURNER_CODE = "while True: pass"

DEFAULT_TARGETS = (
    "tests/acceptance/test_s011_ac_008_e2e_hygiene.py"
    "::test_s011_ac_011_35_missing_credentials_skip_with_reason",
    "tests/acceptance/test_s009_ac_005_public_endpoints.py"
    "::test_s009_ac_009_14_unauthenticated_upgrade_is_rejected_by_the_app",
)

# flag, default, minimum, help: one row per numeric dimension, so registration and validation
# cannot drift apart.
INT_OPTIONS = (
    ("--runs", 10, 1, "pytest runs per target (default 10)"),
    ("--workers", 4, 1, "parallel runs (default 4)"),
    ("--load", os.cpu_count() or 1, 0, "CPU burner processes"),
)


@dataclass(frozen=True)
class RunConfig:
    """One stress matrix: which node IDs, how often, and how much contention."""

    targets: tuple[str, ...]
    runs: int
    workers: int
    load: int

    @property
    def total(self) -> int:
        return len(self.targets) * self.runs


@dataclass(frozen=True)
class RunResult:
    target: str
    index: int
    returncode: int
    output: str

    @property
    def passed(self) -> bool:
        return self.returncode == 0


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    for flag, default, _minimum, help_text in INT_OPTIONS:
        parser.add_argument(flag, type=int, default=default, help=help_text)
    parser.add_argument("--list-targets", action="store_true", help="print the default node ids")
    parser.add_argument("targets", nargs="*", metavar="NODE_ID", help="pytest node ids")
    return parser.parse_args(argv)


def reject_invalid(args: argparse.Namespace) -> int | None:
    for flag, _default, minimum, _help in INT_OPTIONS:
        value = getattr(args, flag.removeprefix("--"))
        if value < minimum:
            print(f"stress: {flag} must be >= {minimum}, got {value}", file=sys.stderr)
            return 2
    return None


def run_once(target: str, index: int) -> RunResult:
    command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", target]
    completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
    return RunResult(target, index, completed.returncode, completed.stdout + completed.stderr)


def run_job(job: tuple[str, int]) -> RunResult:
    return run_once(*job)


def run_matrix(config: RunConfig) -> list[RunResult]:
    jobs = [(target, index) for target in config.targets for index in range(config.runs)]
    with ThreadPoolExecutor(max_workers=config.workers) as pool:
        return list(pool.map(run_job, jobs))


def start_burners(count: int) -> list[subprocess.Popen[bytes]]:
    burners = [subprocess.Popen([sys.executable, "-c", BURNER_CODE]) for _ in range(count)]
    if burners:
        print("load pids: " + " ".join(str(burner.pid) for burner in burners), flush=True)
    return burners


def stop_burners(burners: Sequence[subprocess.Popen[bytes]]) -> None:
    for burner in burners:
        burner.terminate()
    for burner in burners:
        try:
            burner.wait(timeout=5)
        except subprocess.TimeoutExpired:
            burner.kill()
            burner.wait()


def execute(config: RunConfig) -> list[RunResult]:
    burners = start_burners(config.load)
    try:
        return run_matrix(config)
    finally:
        stop_burners(burners)


def failed(results: Sequence[RunResult]) -> list[RunResult]:
    return [result for result in results if not result.passed]


def report(failures: Sequence[RunResult], config: RunConfig) -> None:
    for result in failures:
        print(f"stress: {result.target} run {result.index + 1} failed (exit {result.returncode})")
        print(result.output[-OUTPUT_LIMIT:])
    print(
        f"stress: {config.total - len(failures)}/{config.total} runs passed "
        f"({len(config.targets)} targets x {config.runs} runs, "
        f"workers={config.workers}, load={config.load})"
    )


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.list_targets:
        for target in DEFAULT_TARGETS:
            print(target)
        return 0
    rejected = reject_invalid(args)
    if rejected is not None:
        return rejected
    config = RunConfig(
        tuple(args.targets) or DEFAULT_TARGETS,
        args.runs,
        args.workers,
        args.load,
    )
    results = execute(config)
    failures = failed(results)
    report(failures, config)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
