# 017 — Verifier report (stage 4)

Spec: `specs/017-contention-flakes/`
Branch: `spec/017-contention-flakes` (HEAD `8a284a7`, behind `origin/main` by 1 commit — `f860a94`, spec 014)
Attempt: **attempt 1, phase 1**
Pipeline mode: **full**
Verifier: independent re-execution of every gate; no prior stage's summary was trusted.
Environment: `SPEC_LOOP_COUNT=0 SPEC_PHASE1_RETRIES=0 SPEC_PHASE2_RETRIES=0`

All commands ran in `/tmp/opencode/ra-017`. Scripts are the `.standards/` twins the project ships.

## Evidence: scenario traceability

command: .standards/scripts/check-scenario-traceability.sh --spec 017-contention-flakes --json
exit: 0
at: 2026-11-28T17:43:06Z

{
  "checks": [1, 2],
  "passes": ["AC-017-01 — traced to a test", "AC-017-02 — traced to a test", "AC-017-03 — traced to a test", "AC-017-04 — traced to a test", "AC-017-05 — traced to a test", "AC-017-06 — traced to a test", "AC-017-07 — traced to a test", "AC-017-08 — traced to a test", "AC-017-09 — traced to a test", "AC-017-10 — traced to a test", "AC-017-11 — traced to a test", "AC-017-12 — traced to a test", "AC-017-13 — traced to a test", "AC-017-14 — traced to a test", "AC-017-15 — traced to a test", "AC-017-16 — traced to a test", "AC-017-17 — traced to a test", "AC-017-18 — traced to a test", "AC-017-19 — traced to a test", "AC-017-20 — traced to a test", "AC-017-21 — traced to a test"],
  "fails": []
}

## Evidence: full test suite

command: .standards/scripts/agent-test-summary.sh --run /tmp/pipeline/017-contention-flakes-verifier-test-suite.log -- uv run pytest
exit: 0
at: 2026-11-28T17:43:09Z
Test-run hash: a324da1f51283e6860764edc832d9c92160b82d1742b535bf990a2e790bded1d

SUMMARY: mode=run exit=0 signal=0 log_lines=17 log=/tmp/pipeline/017-contention-flakes-verifier-test-suite.log
1090 passed, 1 skipped, 28 deselected in 485.99s (0:08:05)
full log: §Raw log: full test suite

Claim re-check: the Coder reported "1091 junit passed / 1 skip". Real numbers: **1090 passed, 1 skipped, 28 deselected = 1119 collected**, i.e. 1091 non-deselected tests of which 1 skipped — the same total, worded loosely. The single skip is `tests/unit/test_s008_repo_hygiene.py::test_s008_ac_008_07_recipient_phone_absent_from_tracked_files` (`SKIPPED [1] tests/unit/test_s008_repo_hygiene.py:27: missing env var(s): E2E_RECIPIENT_PHONE`), an environment-gated skip in an **unmodified** spec-008 module whose sibling AC-008-08 asserts exactly that skip path; `docs/changes/008-e2e-and-wiki.md` records the identical "1003 passed, 1 skipped, 28 deselected" and counts it PASS. Recorded, not a spec-017 finding.
Post-run hash recomputed at 2026-11-28T17:56:09Z: `a324da1f51283e6860764edc832d9c92160b82d1742b535bf990a2e790bded1d` — identical, so no tree change between the run and the record. No pre-run hash was captured, so no `tree-changed-during-run` comparison is claimed.

## Evidence: complexity gate

command: uv run ruff check .
exit: 0
at: 2026-11-28T17:51:58Z

All checks passed!

Configuration under test (unchanged by this spec): `[tool.ruff.lint] select = ["E","F","I","UP","B","C90","N"]`, `[tool.ruff.lint.mccabe] max-complexity = 6`, line-length 100.
This is the project's real linter (`docs/CODING_CONVENTIONS.md §Design Principles`; the ≤6 rule is the `C90`/`C901` rule). Formatter check, same run window:

command: uv run ruff format --check .
exit: 0
at: 2026-11-28T17:51:58Z

370 files already formatted

Changed-file scope, re-run before the repo-wide run (same tree):
command: uv run ruff check tests/support/readiness.py tests/support/serving.py tests/e2e/harness.py tests/e2e/conftest.py tests/e2e/test_s008_voice.py tests/acceptance/test_s017_ac_001_readiness_primitives.py tests/acceptance/test_s017_ac_002_real_app.py tests/acceptance/test_s017_ac_003_subprocess_launch.py tests/acceptance/test_s017_ac_004_launch_call_sites.py tests/acceptance/test_s017_ac_005_stress_proof.py tests/property/test_s017_readiness_properties.py tests/unit/test_s017_readiness_primitives.py scripts/stress_tests.py
exit: 0
at: 2026-11-28T17:51:45Z

All checks passed!

## Evidence: design-principles gate

command: .standards/scripts/check-code-principles.sh -BaseRef 8a284a781a91b90d5cde963a201f6d1e8396a8dc --json
exit: 0
at: 2026-11-28T17:52:07Z

{
  "tier": "mvp",
  "gates": ["complexity", "dry", "yagni", "solid", "component-per-file", "property-tests", "comments", "naming", "null-discipline"],
  "fails": [],
  "warns": [{ "message": "Naming: more than three parameters (add_argument) (./scripts/stress_tests.py:73)", "file": "./scripts/stress_tests.py", "line": "73" }, { "message": "Naming: more than three parameters (add_argument) (./scripts/stress_tests.py:75)", "file": "./scripts/stress_tests.py", "line": "75" }, { "message": "Naming: more than three parameters (run) (./scripts/stress_tests.py:90)", "file": "./scripts/stress_tests.py", "line": "90" }]
}

Human output of the same run (every WARN line verbatim; colour codes preserved):

command: .standards/scripts/check-code-principles.sh -BaseRef 8a284a781a91b90d5cde963a201f6d1e8396a8dc
exit: 0
at: 2026-11-28T17:52:07Z

Checking design principles in: . (tier: mvp)

--- DRY ---

--- YAGNI ---
PASS YAGNI (python): no premature abstractions detected

--- SOLID ---
PASS SOLID-OCP (python): no large type-dispatch chains
PASS SOLID-ISP (python): no fat interfaces
PASS SOLID-DIP (java): no domain→infrastructure imports
PASS SOLID-DIP (go): no domain→infrastructure imports
PASS SOLID-DIP (node): no domain→infrastructure imports
PASS SOLID-DIP (python): no domain→infrastructure imports
PASS SOLID-DIP (rust): no domain→infrastructure imports

--- Component-per-file ---

--- Property tests ---
Property tests: skipped (project tier is mvp — production+ required)

--- Comments ---

--- Naming ---
WARN Naming: more than three parameters (add_argument) (./scripts/stress_tests.py:73)
WARN Naming: more than three parameters (add_argument) (./scripts/stress_tests.py:75)
WARN Naming: more than three parameters (run) (./scripts/stress_tests.py:90)

--- Null discipline ---

---------------------------------------------
✔ Design-principles check: 0 FAIL(s), 3 WARN(s).
  WARNs are review hints — verify each before merging.

Flags: 0 FAIL, 3 WARN — matches the Refactorer's claim. All three are advisory `naming` heuristics on `scripts/stress_tests.py` (argparse registrations and one internal call, both inherent to the script's required CLI). `naming` is never blocking (advisory-only by design). Flagged for the Architect, not a stop.

## Evidence: scenario-to-behavior spot check

command: uv run pytest -q tests/acceptance/test_s017_ac_002_real_app.py::test_s017_ac_017_08_slow_startup_times_out_without_attribute_error tests/acceptance/test_s017_ac_001_readiness_primitives.py::test_s017_ac_017_05_dead_process_fails_fast_with_the_log_tail tests/acceptance/test_s017_ac_005_stress_proof.py::test_s017_ac_017_21_load_burners_are_stopped_on_exit tests/acceptance/test_s017_ac_003_subprocess_launch.py::test_s017_ac_017_13_child_death_before_ready_is_reported_immediately
exit: 0
at: 2026-11-28T17:55:36Z

....                                                                     [100%]
4 passed

Four scenarios drawn from three of the five acceptance files, assertions read line by line against their Given/When/Then:

- **AC-017-08 — slow startup past the deadline raises `TimeoutError`, never `AttributeError`.** Scenario requires: `TimeoutError` within five seconds, message contains `http://127.0.0.1:`, the exception is not `AttributeError`, and `"server.servers"` does not occur in `inspect.getsource(serving.real_app)`. `test_s017_ac_017_08_...` replaces `app.main._lifespan` with a 0.5 s-sleeping lifespan, shrinks `readiness.PROBE_TIMEOUT` to 0.05, calls `real_app(tmp_path, ready_deadline=0.1)` and asserts all four, including `assert not isinstance(expired.value, AttributeError)` and the source-text assertion at line 53. The assertion is the scenario, not a relaxation of it: inside `pytest.raises(TimeoutError)` the extra `isinstance` check is redundant but faithful, and the source-text check independently forbids the old dereference. **Behaviour asserted = behaviour specified.**
- **AC-017-05 — a dead process fails fast and carries the log tail.** Scenario requires `ServerStartupError` raised *before any pause*, message containing `address already in use`. The test's probe raises `AssertionError("a dead process must never be probed")`, `alive` returns `False` on the first call, and it asserts `"address already in use" in str(died.value)` **and** `pauses == []`. The `pauses == []` assertion is the load-bearing one (it is what proves the alive-check precedes the probe, the fix under review) and it matches the scenario's "before any pause". **Correct.**
- **AC-017-21 — load burners are stopped on exit.** Scenario: exit 0, stdout matches `load pids: <pid>`, and after the process exits `os.kill(pid, 0)` raises `ProcessLookupError`. The test runs `--runs 1 --workers 1 --load 1 <cheap node>`, asserts `returncode == 0`, regex-extracts the pid and asserts `pytest.raises(ProcessLookupError)` on `os.kill(pid, 0)`. A live burner would not raise, so the test cannot pass while leaking one; a stale recycled pid would fail the run flakily rather than pass falsely. **Correct.**
- **AC-017-13 — a child that dies before readiness is reported immediately.** Scenario: `ServerStartupError` within three seconds, message contains `boom` and `code 1`. The test launches `[sys.executable, "-c", "print('boom', flush=True); raise SystemExit(1)"]`, requires `ServerStartupError`, `elapsed < 3`, and both substrings. The `code 1` substring comes from `launch`'s wrapper (`f"child exited with code {proc.returncode} before ready: ..."`) and `boom` from `readiness.log_tail`, so the two assertions together force both halves of the required message. **Correct.**

No spot-check found a test asserting something weaker than its Given/When/Then.

## Evidence: mypy (claimed check, re-run)

command: uv run mypy --strict app tests
exit: 0
at: 2026-11-28T17:56:16Z

Success: no issues found in 322 source files

(The CI typecheck command verbatim, `.github/workflows/ci-python.yml:114`.)

## Evidence: bandit (claimed check, re-run)

command: uv run bandit -q -r app/
exit: 0
at: 2026-11-28T17:56:20Z

(no output — `-q` suppresses the summary on a clean scan; the project gate is `uv run bandit -r app/`, `.github/workflows/ci-python.yml:133`, and `pyproject.toml [tool.bandit] exclude_dirs = ["tests"]`. Non-quiet run at 2026-11-28T17:52:00Z: `No issues identified.`, Total lines of code 6474, Low 0 / Medium 0 / High 0, Files skipped (0).)

Broader diagnostic, **not** a project gate: `uv run bandit -q -r tests/support/readiness.py tests/support/serving.py tests/e2e/harness.py scripts/stress_tests.py` exits 1 with 10 Low-severity findings — B404/B603 subprocess import+use (inherent to launching a server, `shell=False` throughout, and pre-existing in `tests/e2e/harness.py`), B101 assert in a test helper, B105/B106 environment-variable *names* and a one-character test secret already present on the base commit. Recorded as an observation; the spec's own gate (`-r app/`, tests excluded) is clean.

## Evidence: shellcheck (claimed check, re-run)

command: shellcheck scripts/*.sh
exit: 0
at: 2026-11-28T17:56:20Z

(no output = clean; this spec ships no shell script — `scripts/stress_tests.py` is Python — so the check is a regression guard only.)

## Evidence: stress proof, re-run (mandated)

command: uv run python scripts/stress_tests.py --runs 10 --workers 4 --load 12
exit: 0
at: 2026-11-28T17:52:45Z

load pids: 613254 613255 613256 613257 613261 613262 613263 613264 613265 613267 613269 613270
stress: 20/20 runs passed (2 targets x 10 runs, workers=4, load=12)

(`nproc` = 12, so `--load $(nproc)` is `--load 12`.) 20/20 in 85 s. No burner survived: `pgrep -af 'while True: pass'` after the run and after all later runs found none.

### Supplementary: before/after discrimination, run by me

command: uv run python scripts/stress_tests.py --runs 30 --workers 8 --load 48   (pre-fix tree, detached worktree at 8a284a7)
exit: 0
at: 2026-11-28T17:57:56Z

stress: 60/60 runs passed (2 targets x 30 runs, workers=8, load=48)   (5m43s)

command: uv run python scripts/stress_tests.py --runs 10 --workers 4 --load 12   (pre-fix tree, detached worktree at 8a284a7)
exit: 0
at: 2026-11-28T17:56:32Z

stress: 20/20 runs passed (2 targets x 10 runs, workers=4, load=12)

command: uv run python scripts/stress_tests.py --runs 30 --workers 8 --load 48   (fixed tree)
exit: 0
at: 2026-11-28T18:03:48Z

stress: 60/60 runs passed (2 targets x 30 runs, workers=8, load=48)   (5m17s)

**Finding, recorded not blocking:** on this verifier's machine the *pre-fix* tree did **not** flake, at either the light profile (20/20) or the Coder's own heavy profile (60/60, workers=8/load=48). The Coder's before-run therefore remains the only direct observation of the failure: `/tmp/opencode/ra-017-logs/stress-before-2.log` shows 6 failures / 54 of 60 with `AttributeError: 'Server' object has no attribute 'servers'. Did you mean: 'serve'?` at `tests/support/serving.py:44`, and I confirmed line 44 of the pre-fix tree is exactly `port = server.servers[0].sockets[0].getsockname()[1]` — so that log is genuine pre-fix code, and the failure signature matches the diagnosis in `10-tasks.md` byte for byte. The same log records their own light-profile pre-fix run passing 60/60 (`stress-before.log`), which is consistent with my non-reproduction rather than in conflict with it: the flake is load- and machine-dependent. The mechanistic claim is verified statically (see §Mandatory checks 3); the *statistical* before/after claim is verified only at "fixed tree passes at every profile tried", not at "I reproduced the failure". Independent reproduction attempt: 3 runs, 0 failures. Recorded so the Architect does not treat the before-run as verifier-confirmed.

## Mandatory checks (all 21 ACs, merged-test diff, `server.servers`/`free_port`, stress, merge trial)

### 1. All 21 `AC-017-NN` have `test_s017_` tests in `tests/acceptance/`

Mechanically derived (`grep -o 'def test_s017_ac_017_NN_*'`), one row per scenario:

| ID | Test |
|---|---|
| AC-017-01 | `test_s017_ac_001_readiness_primitives.py::test_s017_ac_017_01_listening_socket_binds_a_kernel_assigned_port` |
| AC-017-02 | `test_s017_ac_017_02_url_for_names_the_bound_port` |
| AC-017-03 | `test_s017_ac_017_03_readiness_returns_on_the_first_200_and_pauses_at_most_025` |
| AC-017-04 | `test_s017_ac_017_04_deadline_expiry_names_the_url_and_deadline` |
| AC-017-05 | `test_s017_ac_017_05_dead_process_fails_fast_with_the_log_tail` |
| AC-017-06 | `test_s017_ac_017_06_deadline_is_configurable_and_validated` |
| AC-017-07 | `test_s017_ac_002_real_app.py::test_s017_ac_017_07_app_serves_on_its_owned_port` |
| AC-017-08 | `test_s017_ac_017_08_slow_startup_times_out_without_attribute_error` |
| AC-017-09 | `test_s017_ac_017_09_concurrent_instances_use_distinct_ports` |
| AC-017-10 | `test_s017_ac_017_10_teardown_stops_the_server_and_releases_the_port` |
| AC-017-11 | `test_s017_ac_003_subprocess_launch.py::test_s017_ac_017_11_uvicorn_command_runs_same_interpreter_with_socket_fd` |
| AC-017-12 | `test_s017_ac_017_12_launch_serves_through_inherited_socket_and_stops_child` |
| AC-017-13 | `test_s017_ac_017_13_child_death_before_ready_is_reported_immediately` |
| AC-017-14 | `test_s017_ac_017_14_launch_without_explicit_deadline_uses_ready_deadline_env` |
| AC-017-15 | `test_s017_ac_004_launch_call_sites.py::test_s017_ac_017_15_free_port_is_retired` |
| AC-017-16 | `test_s017_ac_017_16_both_launch_sites_pass_the_owned_socket` |
| AC-017-17 | `test_s017_ac_005_stress_proof.py::test_s017_ac_017_17_list_targets_prints_the_two_named_node_ids` |
| AC-017-18 | `test_s017_ac_017_18_passing_matrix_exits_zero_with_a_count` |
| AC-017-19 | `test_s017_ac_017_19_failing_run_exits_nonzero_and_names_the_target` |
| AC-017-20 | `test_s017_ac_017_20_invalid_dimensions_exit_two` (parametrized ×3: `--runs 0`, `--workers 0`, `--load -1`) |
| AC-017-21 | `test_s017_ac_017_21_load_burners_are_stopped_on_exit` |

21/21 present. Cross-check on the suite size: 35 new test cases (21 scenario functions, with AC-017-20 ×3 → 23, plus 8 unit + 4 property) and the collected count moved 1084 → 1119 (+35), so no pre-existing test was dropped, renamed out of collection, or converted to a skip.

### 2. `git diff tests/` vs merge-base — no merged-test assertion changed

command: git diff --name-status 8a284a781a91b90d5cde963a201f6d1e8396a8dc -- tests/
exit: 0
at: 2026-11-28T17:55:00Z

M	tests/e2e/conftest.py
M	tests/e2e/harness.py
M	tests/e2e/test_s008_voice.py
M	tests/support/serving.py

Four touched files, all harness/fixture/support. `test_s008_voice.py` is the only file carrying test functions, and its diff is confined to the `voice_server` fixture body (`free_port()` + `launch(uvicorn_command(port), ...)` → `with listening_socket() as sock:` + `launch(uvicorn_command(sock), ..., pass_fds=(sock.fileno(),))`); no test function, marker or assertion in it appears in the diff.

command: git diff -U0 8a284a781a91b90d5cde963a201f6d1e8396a8dc -- 'tests/**/test_*.py' | grep -E '^[+-].*assert'
exit: 1
at: 2026-11-28T17:55:00Z

(no output — not one assertion line added or removed in any test module). `tests/unit/test_s008_e2e_harness.py`, `tests/unit/test_s008_repo_hygiene.py`, and every spec-008/009/011/013/015 acceptance module are untouched; the harness keeps `POLL_INTERVAL = readiness.POLL_INTERVAL` and `wait_ready = readiness.wait_http_ready` as aliases, so `test_s008_ac_008_05_readiness_is_polled_not_slept` passes unmodified. **Claim confirmed.**

### 3. `server.servers` never read; no `free_port` bind-close-reuse left

command: grep -rn 'server\.servers' tests/ --include=*.py
exit: 0
at: 2026-11-28T17:55:00Z

tests/acceptance/test_s017_ac_002_real_app.py:53:    assert "server.servers" not in inspect.getsource(serving.real_app)

Single hit, and it is the assertion that forbids the pattern — the attribute is read nowhere in `tests/`. `tests/support/serving.py` now takes the port from the owned socket (`readiness.url_for(sock)`) and starts uvicorn with `kwargs={"sockets": [sock]}`, never touching `server.servers`.

command: grep -rnE 'free_port\(' tests/ --include=*.py
exit: 1
at: 2026-11-28T17:55:00Z

(no matches; `free_port` is deleted from `tests/e2e/harness.py`, both call sites are migrated, and `grep -rn 'free_port' tests/` returns only the retirement test's own `"free_port" + "("` construction and its `hasattr` assertion.) `grep -rn '"--port"\|uv.*run.*uvicorn' tests/` returns only the two negative assertions in `test_s017_ac_017_11`.

Remaining `bind(` occurrences under `tests/`, all reviewed: `tests/support/readiness.py:38` (the one owned listening socket), `tests/acceptance/test_s017_ac_001_readiness_primitives.py:27` (AC-017-01's required "a fresh socket can bind the captured port"), and `tests/acceptance/test_s017_ac_003_subprocess_launch.py:64` — a bind-then-close used to *choose a port nothing listens on* for the dead-endpoint scenario. That last one is the inverse of the retired pattern (no server is ever asked to bind it, and the test requires the child to die), so it is not a bind-close-reuse hole. **Claim confirmed.**

### 4. Stress re-run

See §Evidence: stress proof, re-run (mandated) — `--runs 10 --workers 4 --load 12` → `20/20`, exit 0, plus the supplementary before/after profile runs above.

### 5. Trial `git merge --no-commit origin/main` — conflicts?

Throwaway detached worktree at HEAD, work tree contents reproduced (tracked diff applied, new files copied), committed as `trial: spec 017 work`, then merged:

command: git merge --no-commit origin/main
exit: 0
at: 2026-11-28T17:54:40Z

Automatic merge went well; stopped before committing as requested

**No conflicts.** `origin/main` (`f860a94`) changes 49 paths and the intersection with this branch's four modified files is empty (`comm -12` of the two `--name-only` lists returns nothing), so the merge is textually disjoint. Beyond the conflict question I ran the spec's own tests on the merged tree (`uv run pytest -q tests/acceptance/test_s017_*.py tests/unit/test_s017_readiness_primitives.py tests/property/test_s017_readiness_properties.py` → 35 passed, exit 0, at 2026-11-28T17:54:50Z), i.e. spec 014/016's new `app/` code and tests do not disturb this spec's assertions. The full suite on the merged tree was **not** run (that is post-merge CI's job, phase 2); the merged tree may still fail for reasons belonging to 014/016. Worktree discarded (`git worktree remove --force`, `git worktree prune`); `git worktree list` shows only the primary checkout and this one.

## Unaccounted behavior

Skimmed the whole diff against `10-tasks.md`; every change traces to a task:

- `tests/support/readiness.py` — Task 1, bullet for bullet (constants, `listening_socket`, `url_for`, `deadline_seconds` with the positive-float validation, `ServerStartupError`, `wait_http_ready` with the alive-check-first ordering and call-time `PROBE_TIMEOUT`, `log_tail`).
- `tests/support/serving.py` — Task 2 (owned socket, `kwargs={"sockets": [sock]}`, `alive=thread.is_alive`, `ready_deadline` keyword, teardown joins then leaves the context so the socket closes; `server.servers` gone). `stub_server` untouched.
- `tests/e2e/harness.py` — Task 3 (`uvicorn_command(sock)` with `--fd`, `pass_fds` keyword, `alive=lambda: proc.poll() is None`, `log_path=log_path`, the `ServerStartupError` wrapper carrying `code <returncode>`, `deadline_s=None` resolved per call, `free_port` deleted, `_stop` unchanged). The `POLL_INTERVAL`/`wait_ready` aliases are Task 1's explicit requirement.
- `tests/e2e/conftest.py`, `tests/e2e/test_s008_voice.py` — Task 4 (one `listening_socket()` spanning each launch, layout/credentials/`LiveServer` untouched; fixture body only).
- `scripts/stress_tests.py` — Task 5 (exact `DEFAULT_TARGETS`, `--list-targets`, the three `INT_OPTIONS` with their minima, thread-pool matrix, `shell=False` everywhere, `stress: <passed>/<total> ...` line, failing-node output tail, burners stopped in `finally`).
- `tests/acceptance/test_s017_ac_00{1..5}_*.py` — one module per acceptance file, one test per scenario ID.

Two deviations, neither a defect:

1. `tests/unit/test_s017_readiness_primitives.py` (8 tests) and `tests/property/test_s017_readiness_properties.py` (4 hypothesis tests, `hypothesis` is already a declared dev dependency — `pyproject.toml` and `uv.lock` are unmodified by this spec) sit outside `tests/acceptance/`, while `10-tasks.md` says "New tests live in `tests/acceptance/`". They cover Task 1 criteria that carry **no** scenario ID (`log_tail` missing file / byte cap / `errors="replace"`; the `wait_ready` connect-error path; the harness-alias-not-copy requirement) plus invariants behind AC-017-01/02/06. Justified by Task 1's acceptance bullets; the wording of `10-tasks.md` line 6 is what is imprecise. Flagged as a note to the Architect, and proposed as a wording fix in a follow-up spec (verifier does not edit the task list).
2. The pre-fix `tests/e2e/harness.py` `_answers_ok`/`wait_ready` bodies moved into `readiness.py` rather than being duplicated — Task 1 requires exactly this ("neither launcher re-implements them").

No new dependency, no `app/` change, no gate config or threshold change: `git diff --name-only 8a284a7` is the four `tests/` files, `pyproject.toml` and `uv.lock` are clean, and `runs.jsonl`/`.standards/` are untouched by this branch.

## Out-of-scope observations (recorded, not fixed)

- The `.github/workflows/ci-e2e.yml` lane still launches through the migrated `tests/e2e/` fixtures only on a schedule with credentials; `uv run pytest -m e2e --collect-only -q tests/e2e` collects 28 tests cleanly on this branch (exit 0), but the e2e tests themselves were not executed here (no sandbox credentials) — they are the `28 deselected` in the default run, unchanged in count from spec 015.
- `scripts/stress_tests.py` is not covered by the project's bandit gate (`-r app/`) nor by ruff's changed-file CI step beyond `ruff check .`; it does pass `ruff check .`, `mypy --strict app tests` (322 files) and complexity ≤ 6.

## Verdict

**PASS** — every gate ran, no findings.

| Gate ID | Verdict | Evidence |
|---|---|---|
| `traceability` | PASS | exit 0, 21/21 ACs traced, 0 fails |
| `test-suite` | PASS | exit 0, 1090 passed / 1 skipped (environment-gated AC-008-07) / 28 deselected |
| `complexity` | PASS | `ruff check .` exit 0 (C90 ≤ 6), `ruff format --check .` exit 0 |
| `design-principles` | PASS (3 WARN flagged) | exit 0, 0 FAIL / 3 WARN — `naming`, `scripts/stress_tests.py:73,75,90` |
| `spot-check` | PASS | 4 scenarios re-run, exit 0; assertions match their Given/When/Then |
| `unaccounted` | PASS (2 notes) | no logic without a task; 2 wording/scope notes above |
| stress proof | PASS | `20/20` at the mandated profile; `60/60` at the heavy profile |

Failing gate IDs: **none**. Warnings recorded for the Architect: 3 advisory design-principles WARNs; 1 environment-gated skip in an unmodified spec-008 test; and the before-fix flake was not reproduced by this verifier, so the before/after discrimination rests on the Coder's recorded log plus the static confirmation of the failure line.

Phase 1 budget: **attempt 1 of 3, nothing retried** (no BLOCK, no FAIL to relay).

## Raw log: full test suite

command: .standards/scripts/agent-test-summary.sh --run /tmp/pipeline/017-contention-flakes-verifier-test-suite.log -- uv run pytest
exit: 0
at: 2026-11-28T17:43:09Z

........................................................................ [  6%]
........................................................................ [ 13%]
........................................................................ [ 19%]
........................................................................ [ 26%]
........................................................................ [ 32%]
........................................................................ [ 39%]
........................................................................ [ 46%]
........................................................................ [ 52%]
........................................................................ [ 59%]
........................................................................ [ 65%]
........................................................................ [ 72%]
........................................................................ [ 79%]
........................................................................ [ 85%]
...............................................s........................ [ 92%]
........................................................................ [ 98%]
...........                                                              [100%]
1090 passed, 1 skipped, 28 deselected in 485.99s (0:08:05)

## Raw log: stress proof (pre-fix tree, heavy profile)

command: uv run python scripts/stress_tests.py --runs 30 --workers 8 --load 48
exit: 0
at: 2026-11-28T17:57:56Z

load pids: 692875 692876 692877 692878 692879 692880 692881 692882 692883 692884 692885 692886 692887 692888 692890 692892 692894 692895 692896 692897 692898 692900 692901 692903 692906 692908 692909 692910 692911 692913 692914 692915 692916 692917 692918 692920 692921 692922 692923 692924 692925 692926 692927 692928 692929 692931 692933 692934
stress: 60/60 runs passed (2 targets x 30 runs, workers=8, load=48)

## Raw log: stress proof (fixed tree, heavy profile)

command: uv run python scripts/stress_tests.py --runs 30 --workers 8 --load 48
exit: 0
at: 2026-11-28T18:03:48Z

load pids: 721090 721091 721092 721093 721094 721095 721096 721097 721098 721099 721100 721101 721102 721103 721104 721105 721106 721107 721108 721109 721110 721111 721112 721113 721114 721115 721116 721117 721118 721119 721120 721121 721122 721123 721124 721125 721126 721127 721128 721129 721130 721131 721132 721133 721134 721135 721136 721137
stress: 60/60 runs passed (2 targets x 30 runs, workers=8, load=48)
