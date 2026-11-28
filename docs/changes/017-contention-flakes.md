# 017-contention-flakes

> Spec pipeline archive. Original source: `specs/017-contention-flakes/` (deleted by this script).
> Archived: 2026-11-28

## Original ask

# 017 — Fix contention flakes in the default suite

Two tests fail intermittently when the machine (or CI runner) is busy, and
pass when re-run alone:

- `tests/acceptance/test_s011_ac_008_e2e_hygiene.py::test_s011_ac_011_35_missing_credentials_skip_with_reason`
  — runs a nested pytest over tests/e2e; a nested uvicorn readiness poll
  (30 s) expired under load.
- `tests/acceptance/test_s009_ac_005_public_endpoints.py::test_s009_ac_009_14_unauthenticated_upgrade_is_rejected_by_the_app`
  — failed with `'Server' object has no attribute 'servers'` (server
  accessed before uvicorn finished starting).

Find the root cause of each (race on startup, fixed timeouts, shared ports,
nested process cost) and fix it in the test harness so the tests are
deterministic under load, without weakening what they assert. Prefer
readiness polling on real signals over longer sleeps (docs/TESTING.md
§Readiness polling). Look for the same pattern elsewhere in tests/support
and tests/acceptance and fix it there too.

Prove it: run each affected test many times under artificial CPU load
(e.g. parallel stress) before and after.

Merged-test assertions must not change. Harness/fixture changes are fine.
If an assertion itself is the problem, stop and ask.

## Tasks

# 017 — Fix contention flakes in the default suite: tasks

Scenarios live in `20-acceptance/`, one file per task, scenario IDs `AC-017-01` .. `AC-017-21`.
New tests use the `test_s017_` prefix and carry the scenario ID in the name
(`test_s017_ac_017_01_...`), same convention as `test_s011_ac_011_21_...`. New tests live in
`tests/acceptance/`.

## Hard constraints

- **Merged-test assertions must not change.** The two named failing tests keep every
  assertion and the nested pytest keeps its argv. `tests/unit/test_s008_e2e_harness.py` and
  the spec-008/009/011 acceptance modules must stay green unmodified.
- Only `tests/` and `scripts/` change. No production code (`app/`), no gate config, no
  thresholds.
- No wait may become a longer fixed sleep. Every wait polls a real signal
  (`docs/TESTING.md §Readiness polling`); a deadline is a ceiling, not a sleep.
- `uv run ruff check`, `uv run ruff format --check`, `uv run mypy` stay clean for every
  touched file. Functions stay at cyclomatic complexity ≤ 6 (`docs/CODING_CONVENTIONS.md
  §Design Principles`).

## Diagnosis (read before Task 1)

Reproduced from code: replacing the app lifespan with a 25 s sleep makes
`tests/support/serving.py::real_app` raise exactly `AttributeError: 'Server' object has no
attribute 'servers'`.

1. **`real_app` dereferences the server after a blind deadline** —
   `tests/support/serving.py:41-44`. The loop waits for `server.started` for at most 20 s and
   then unconditionally reads `server.servers[0].sockets[0]`. Uvicorn 0.54 sets
   `started = False` in `Server.__init__`, but creates `self.servers` only inside
   `Server.startup()`, after the lifespan finishes. Slow startup under load exhausts the
   20 s, the loop exits with `started` still `False`, and the next line raises the
   `AttributeError` (the AC-009-14 failure). The port is only discoverable through that
   attribute because the server is started with `port=0`.
2. **The e2e readiness budget is a fixed 30 s** — `tests/e2e/harness.py:33`
   (`READY_DEADLINE`), consumed at `harness.py:105`, `135`, `142`. A cold
   `uv run uvicorn` startup under CPU load exceeds it and `wait_ready` raises `TimeoutError`
   at `harness.py:117` (the AC-011-35 failure).
3. **`launch` polls a dead child for the whole deadline** — `harness.py:139-145` never checks
   `proc.poll()`. A child that exited (for example with `address already in use`) is
   indistinguishable from a slow one until the deadline expires, while the log that explains
   it sits unread in `log_path`.
4. **`free_port` is check-then-bind (TOCTOU)** — `harness.py:87-90` binds port 0, reads the
   number, closes the socket and returns the number; `tests/e2e/conftest.py:52` and
   `tests/e2e/test_s008_voice.py:91` then ask the child to bind it. A parallel run — exactly
   what the stress proof creates — can take the port in between. The child dies and root
   cause 3 hides it for 30 s.
5. **The nested process is heavier than it needs to be** — `harness.py:148-149` launches
   `uv run uvicorn` inside the nested pytest that
   `tests/acceptance/test_s011_ac_008_e2e_hygiene.py:18-25` spawns. `uv` resolves and locks
   the environment before Python starts; that cost multiplies under load and is the main
   consumer of the 30 s budget.

## Task 1 — Shared readiness and port-ownership primitives

New module `tests/support/readiness.py`, imported by both `tests/support/serving.py`
(in-process) and `tests/e2e/harness.py` (subprocess). It owns the port and the readiness
poll so neither launcher re-implements them.

Acceptance criteria:

- `listening_socket()` is a context manager: `AF_INET`/`SOCK_STREAM`, `SO_REUSEADDR`, bind
  `127.0.0.1:0`, `listen()`, yield the socket, and close it in `finally` (closing twice is
  harmless).
- `url_for(sock)` returns `http://127.0.0.1:<sock.getsockname()[1]>`.
- Constants: `POLL_INTERVAL = 0.25`, `DEFAULT_DEADLINE = 120.0`,
  `DEADLINE_ENV = "TEST_READY_DEADLINE"`, `LOG_TAIL_BYTES = 2000`, `PROBE_TIMEOUT = 1.0`.
- `deadline_seconds(default=DEFAULT_DEADLINE)` reads `DEADLINE_ENV`: absent or empty returns
  the default; a positive float string returns that float; anything else (non-numeric, zero,
  negative) raises `ValueError` naming the variable and the bad value. Read per call, not at
  import.
- `ServerStartupError(RuntimeError)` is the one error type for "the process/thread died
  before ready".
- `wait_http_ready(url, deadline_s=None, *, get=None, clock=time.monotonic,
  pause=time.sleep, alive=None, log_path=None)`:
  - resolves `deadline_s=None` through `deadline_seconds()`;
  - loops while `clock() < end`; each iteration first raises `ServerStartupError` if
    `alive` is not None and `alive()` is false (never probes a dead process), then returns
    when the probe answers HTTP 200, then calls `pause(POLL_INTERVAL)`;
  - at expiry raises `TimeoutError` naming the URL and the deadline in seconds;
  - the default probe is `httpx.get(url, timeout=PROBE_TIMEOUT)`, with `PROBE_TIMEOUT`
    resolved at call time so a test can shrink it; an injected `get` keeps the spec-008 test
    contract;
  - the `ServerStartupError` message includes `log_tail(log_path)` when `log_path` is given.
- `log_tail(path)` reads at most the last `LOG_TAIL_BYTES` bytes and decodes with
  `errors="replace"`; a missing file yields an empty string.
- `tests/e2e/harness.py` keeps a public `POLL_INTERVAL = readiness.POLL_INTERVAL` and
  `wait_ready = readiness.wait_http_ready` (alias, not a copy), so
  `tests/unit/test_s008_e2e_harness.py::test_s008_ac_008_05_readiness_is_polled_not_slept`
  passes unmodified.

## Task 2 — `real_app` starts on an owned socket and reports timeouts honestly

Rework `tests/support/serving.py::real_app`. The signature keeps `tmp_path` and
`start_timeout=10.0` (the media first-frame timeout passed to `default_media_deps`, not the
server deadline) and adds keyword-only `ready_deadline: float | None = None`.

Acceptance criteria:

- The fixture opens `readiness.listening_socket()`, builds the base URL with `url_for`, and
  creates `uvicorn.Server(uvicorn.Config(app, log_level="error"))` — no `host`/`port`
  arguments — started on a daemon thread with `target=server.run,
  kwargs={"sockets": [sock]}`.
- The URL is yielded only after `wait_http_ready(f"{base}/health", ready_deadline,
  alive=thread.is_alive)` returns, i.e. after a real HTTP 200.
- `server.servers` is never read anywhere in `real_app`; the port comes from the owned socket.
- On the deadline the fixture raises `TimeoutError` naming the base URL; it never raises
  `AttributeError` and never yields an unready URL.
- Teardown sets `server.should_exit = True`, joins the thread with `timeout=10`, and exits the
  `listening_socket()` block so the socket is closed; after the context the port refuses
  connections.
- `stub_server` is unchanged: `ThreadingHTTPServer` binds and listens in its constructor, so
  it has no startup race.

## Task 3 — Subprocess launch: inherited socket, same interpreter, liveness-aware readiness

Rework `tests/e2e/harness.py`'s launcher.

Acceptance criteria:

- `uvicorn_command(sock)` returns
  `[sys.executable, "-m", "uvicorn", "app.main:app", "--host", LOCALHOST, "--fd",
  str(sock.fileno())]`. No `"uv"` element, no `"--port"` element.
- `launch(command, env, health_url, log_path, deadline_s=None, *, pass_fds=())` starts the
  child with `subprocess.Popen(..., pass_fds=tuple(pass_fds))`, keeping the current stdout/
  stderr-to-log redirection and `SERVER_LOGS.append(log_path)`.
- `launch` calls `wait_ready(health_url, deadline_s, alive=lambda: proc.poll() is None,
  log_path=log_path)`. A child that exits early raises `ServerStartupError` whose message
  contains `code <returncode>` and the log tail, within ~1 s of the death instead of burning
  the whole deadline.
- At the deadline with a live child the error stays `TimeoutError` naming the URL — the
  merged test `test_s008_ac_008_06_not_ready_raises_with_url_and_stops_process` keeps its
  current assertions and passes.
- `deadline_s=None` resolves through `deadline_seconds()` per call, so
  `TEST_READY_DEADLINE` is honoured without re-importing the module.
- `free_port` is deleted from `tests/e2e/harness.py` and has no remaining caller under
  `tests/`.
- `_stop` is unchanged (terminate, 10 s wait, kill) and still runs in `finally`.

## Task 4 — Move every e2e launch site onto the owned socket

`tests/e2e/conftest.py::live_server` and `tests/e2e/test_s008_voice.py::voice_server` are the
only two subprocess server launchers.

Acceptance criteria:

- Each opens one `with listening_socket() as sock:` spanning the whole launch, computes the
  base URL with `url_for(sock)`, and calls
  `launch(uvicorn_command(sock), env, f"{base}/health", log, pass_fds=(sock.fileno(),))`.
- The existing file layout, tenant writing, credentials, `LiveServer` dataclass fields, and
  fixture scopes are unchanged. In `test_s008_voice.py` only the `voice_server` fixture body
  changes — no test function or assertion in that file is touched.
- No file under `tests/` contains `free_port(` and no test launches uvicorn through `uv run`.
- `tests/e2e/conftest.py` and `tests/e2e/test_s008_voice.py` each contain `listening_socket(`,
  `uvicorn_command(` and `pass_fds=`.

## Task 5 — Stress-proof harness and the recorded before/after run

New script `scripts/stress_tests.py` (Python, no shell, `shell=False` everywhere). It repeats
pytest node IDs in parallel while CPU burners run, and must be usable to prove the fix.

Acceptance criteria:

- `DEFAULT_TARGETS` is exactly the two named node IDs:
  `tests/acceptance/test_s011_ac_008_e2e_hygiene.py::test_s011_ac_011_35_missing_credentials_skip_with_reason`
  and
  `tests/acceptance/test_s009_ac_005_public_endpoints.py::test_s009_ac_009_14_unauthenticated_upgrade_is_rejected_by_the_app`.
- `--list-targets` prints one default target per line and exits 0.
- CLI: `--runs N` (default 10), `--workers M` (default 4), `--load K` (default
  `os.cpu_count() or 1`), then the pytest node ids (default: `DEFAULT_TARGETS`).
- Each run is `[sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", node_id]`
  with `cwd=repo root`, no shell. Runs are distributed with a thread pool of `--workers`.
- Exit 0 only when every run passes; stdout carries `stress: <passed>/<total> runs passed
  (<targets> targets x <runs> runs, workers=<M>, load=<K>)`. Any failure prints the failing
  node id, its run index and the last ≤ 4000 characters of its output, then exits 1.
- `--runs < 1`, `--workers < 1` or `--load < 0` exit 2 with a message naming the rejected
  option.
- With `--load K > 0` the script starts K `[sys.executable, "-c", "while True: pass"]`
  burner processes, prints one `load pids: <pid> ...` line, and terminates and reaps every
  burner in a `finally` before exiting — no burner survives the script.
- The script is typed (mypy strict), ruff-clean, and each function stays at complexity ≤ 6.
- **Required proof run:** on the base commit (before the fix) the two named tests are run
  repeatedly under load and at least one failure is observed; after the fix,
  `uv run python scripts/stress_tests.py --runs 10 --workers 4 --load "$(nproc)"` reports
  `20/20`. Both results are quoted in the PR body.

## Not changed (audited, deliberately left alone)

- `tests/support/docker.py:61-67` already polls a real signal. The 25 s budget at
  `tests/acceptance/test_s009_ac_001_dockerfile.py:137` is a **negative** assertion (the
  container must never become healthy); lengthening it would weaken the test.
- `tests/support/media.py:193-203` (`Wire.wait_for`/`wait_until`) polls with a 10 ms pause;
  the `asyncio.sleep` calls in the fakes are pacing, not readiness.
- The `time.sleep` settle windows in `tests/acceptance/test_s011_ac_006_latency.py:34`,
  `tests/acceptance/test_s011_ac_007_end_of_call.py:54,64,73,76` and
  `tests/acceptance/test_s015_ac_008_task_lifetime.py:64` order pipeline events for which the
  fakes expose no completion signal. They are not server startup, and replacing them would
  risk changing what those merged tests assert.

## Open questions

None blocking. `--fd` is POSIX-only, which matches this repo's Linux CI and bash-based deploy
tooling; if a target platform ever needs Windows, the equivalent is any mechanism where the
parent owns the listening socket before the child starts.

## Acceptance scenarios

## AC-017-01 — A listening socket is bound on a kernel-assigned port
## AC-017-02 — `url_for` names the bound port
## AC-017-03 — Readiness returns on the first 200 and pauses at most 0.25 s
## AC-017-04 — Deadline expiry names the URL and the deadline
## AC-017-05 — A dead process fails fast and carries the log tail
## AC-017-06 — The readiness deadline is configurable and validated
## AC-017-07 — The app serves on its owned port
## AC-017-08 — Slow startup past the deadline raises `TimeoutError`, never `AttributeError`
## AC-017-09 — Concurrent instances use distinct ports
## AC-017-10 — Teardown stops the server and releases the port
## AC-017-11 — `uvicorn_command` runs the same interpreter and passes the socket fd
## AC-017-12 — `launch` serves through the inherited socket and stops the child
## AC-017-13 — A child that dies before readiness is reported immediately
## AC-017-14 — `launch` without an explicit deadline uses `TEST_READY_DEADLINE`
## AC-017-15 — `free_port` is retired
## AC-017-16 — Both e2e launch sites pass the owned socket
## AC-017-17 — `--list-targets` prints the two named node IDs
## AC-017-18 — A passing matrix exits 0 with a count
## AC-017-19 — A failing run exits nonzero and names the target
## AC-017-20 — Invalid dimensions exit 2
## AC-017-21 — Load burners are stopped on exit

## Verification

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

## Post-PR CI check — round 1 of 3 (phase 2)

PR: https://github.com/RexiAI/recepcionista-ai/pull/29 (draft, base `main`, head `spec/017-contention-flakes`)
Head SHA: `242295257d1c99243a9932d8987a6d8f71554508` (`docs(spec): record PR URL and commit count for 017-contention-flakes`, on top of `1c94d1a Merge origin/main into spec/017-contention-flakes`)
Round: **1 of max 3** — phase 2, counter independent of phase 1 (`SPEC_PHASE2_RETRIES=0`, `SPEC_LOOP_COUNT=1`)

Workflow names as they exist in this repo: `CI`, `Security scans`, `Deploy` (the loop's "Self CI" is `CI` here; `docs/spec-pipeline/post-pr-loops.md §Post-PR CI check-and-remediate loop` names the mechanism, not this repo's workflow name).

### Round 1 verdict: PASS — 9 pass, 3 skipping (push-only jobs), 0 fail

Failing check IDs: **none**. Pending checks: 0 (all polled to terminal, 18:12:41Z → 18:20:12Z, 15 bounded re-queries at 30 s).

## Evidence: post-PR CI checks (round 1)

command: gh pr checks 29 --json name,state,bucket,workflow,link
exit: 0
at: 2026-11-28T18:20:14Z

skipping  CI               Build & Release
pass      CI               Contract Tests
skipping  CI               Docker Build & Push
pass      CI               Integration Tests
pass      CI               Lint & Format
pass      CI               Security Scan
pass      CI               Typecheck
pass      CI               Unit Tests
pass      Deploy           Build image
skipping  Deploy           Deploy with Kamal
pass      Security scans   security / CodeQL SAST
pass      Security scans   security / Trivy Filesystem Scan
---
buckets: {'skipping': 3, 'pass': 9} total: 12

Per-check PASS/FAIL (round 1):

| Workflow | Check | Bucket | Verdict |
|---|---|---|---|
| CI | Lint & Format | pass | PASS |
| CI | Typecheck | pass | PASS |
| CI | Security Scan | pass | PASS |
| CI | Unit Tests | pass | PASS |
| CI | Contract Tests | pass | PASS |
| CI | Integration Tests | pass | PASS |
| CI | Build & Release | skipping | not applicable (push-only `if:`) |
| CI | Docker Build & Push | skipping | not applicable (push-only `if:`) |
| Security scans | security / CodeQL SAST | pass | PASS |
| Security scans | security / Trivy Filesystem Scan | pass | PASS |
| Deploy | Build image | pass | PASS |
| Deploy | Deploy with Kamal | skipping | not applicable (push-only `if:`) |

The three `skipping` entries are the same push-only jobs that report SKIPPED on every `pull_request` event in this repo (identical set to `docs/changes/015-voice-barge-in.md`, phase-2 round 1). `skipping` is neither a pass nor a fail; none of the three can run on a PR branch by design.

## Evidence: post-PR CI run status (round 1)

command: gh run list --commit 242295257d1c99243a9932d8987a6d8f71554508 --limit 20 --json databaseId,workflowName,status,conclusion,event
exit: 0
at: 2026-11-28T18:20:14Z

46174567240 Security scans completed success pull_request
46174567099 Deploy completed success pull_request
46174567041 CI completed success pull_request

## Evidence: post-PR check-runs API (round 1)

command: gh api "repos/RexiAI/recepcionista-ai/commits/242295257d1c99243a9932d8987a6d8f71554508/check-runs?per_page=100"
exit: 0
at: 2026-11-28T18:20:37Z

total check_runs: 12
conclusions: {'skipped': 3, 'success': 9}
failures: 0

No check-run carries `conclusion == "failure"`, so there is no failing check ID to route.

## Evidence: post-PR CI unit-test count (round 1)

command: gh run view 46174567041 --job 141070255063 --log
exit: 0
at: 2026-11-28T18:20:22Z

Unit Tests	Run uv run pytest --cov=app --cov-report=term --cov-report=xml --cov-fail-under="$COVERAGE_FLOOR"	TOTAL                                              4727     48
Unit Tests	Run uv run pytest --cov=app --cov-report=term --cov-report=xml --cov-fail-under="$COVERAGE_FLOOR"	Coverage XML written to file coverage.xml
Unit Tests	Run uv run pytest --cov=app --cov-report=term --cov-report=xml --cov-fail-under="$COVERAGE_FLOOR"	Required test coverage of 80% reached. Total coverage: 98.98%
Unit Tests	Run uv run pytest --cov=app --cov-report=term --cov-report=xml --cov-fail-under="$COVERAGE_FLOOR"	1199 passed, 1 skipped, 31 deselected in 389.07s (0:06:29)

**1199 passed, 1 skipped, 31 deselected** — the expected 1164 + 35. Arithmetic cross-checked against a local collection of this same head (`uv run pytest --collect-only -q`, per-file counts summed, 2026-11-28T18:24Z): 1231 collected = 1200 selected (1199 passed + 1 skipped) + 31 `e2e`-deselected, reproducing CI's numbers exactly. Phase 1's pre-merge run was 1119 collected (1090 passed + 1 skipped + 28 deselected), and spec 017 contributes exactly 35 of the new cases, so `origin/main`'s specs 014/016 account for the other 77 (including 3 new `e2e`-marked tests, 28 → 31 deselected). The single skip is the same environment-gated `AC-008-07` (`E2E_RECIPIENT_PHONE` unset) recorded in phase 1; `-q` does not print the reason, and the count is unchanged at 1. Coverage 98.98% against the 80% floor. No `FAILED`/`ERROR` line anywhere in the 585-line job log.

## Evidence: PR mergeable state (round 1)

command: gh pr view 29 --json mergeable,mergeStateStatus,isDraft,state,headRefOid,reviewDecision,url
exit: 0
at: 2026-11-28T18:20:37Z

{"headRefOid":"242295257d1c99243a9932d8987a6d8f71554508","isDraft":true,"mergeStateStatus":"BLOCKED","mergeable":"MERGEABLE","reviewDecision":"REVIEW_REQUIRED","state":"OPEN","url":"https://github.com/RexiAI/recepcionista-ai/pull/29"}
**Mergeable: `MERGEABLE`** (no conflicts — consistent with the phase-1 trial merge). `mergeStateStatus: BLOCKED` is not a CI finding: the PR is a draft and `reviewDecision: REVIEW_REQUIRED` is a branch-protection requirement; neither is gateable by this stage and neither is a failure.

### Round 1 handoff

Nothing to route: no failing check, no flaky test, no log to diagnose. Phase 2 stays at **round 1 of 3 used**; the counter has not advanced because no fix-and-repush round was needed. Stage 5c (Deploy Verifier) may proceed — phase 2 is green.

## Quality gates

# 017 — Mutation Runner report (stage 5a)

Spec: `specs/017-contention-flakes/`
Branch: `spec/017-contention-flakes` (HEAD `8a284a7`)
Tier: **`mvp`** — declared at `README.md:8` (`- **Conformance tier: mvp**`), corroborated by
`.standards/scripts/check-code-principles.sh` auto-detection (`"tier": "mvp"` in
`25-verification.md` §Evidence: design-principles gate).
Pipeline mode: **full** (stage 5a not skipped by lite mode; the mutation *test* is skipped by tier, below).
Precondition: `25-verification.md` verdict **PASS**, attempt 1, phase 1 (1090 passed / 1 skipped /
28 deselected, exit 0). Read before any work began.
Environment: worktree `/tmp/opencode/ra-017`, no commit, no push, no PR.

## Evidence: mutation score — skipped by tier

Mutation testing is a `production`-tier gate
(`.standards/docs/CONFORMANCE_TIERS.md` §Tier assignments: "Mutation testing (PiTest / Gremlins /
Stryker) — `production`"). This project declares `mvp`, so the gate is inapplicable, not failed.
No mutation runner is configured in the project and no prior `reports/mutation/mutation.json`
exists, so there was nothing to consume or re-run.

command: grep -in 'conformance tier' README.md && (ls scripts | grep -iE 'mutation|stryker|mutmut' || echo 'no mutation runner script in project') && (grep -riE 'stryker|mutmut|pitest|gremlins' pyproject.toml package.json Makefile 2>/dev/null || echo 'no mutation runner configured') && (test -f reports/mutation/mutation.json && echo 'mutation.json present' || echo 'no reports/mutation/mutation.json')
exit: 0
at: 2026-11-28T18:10:34Z

8:- **Conformance tier: mvp**
no mutation runner script in project
no mutation runner configured
no reports/mutation/mutation.json

**Mutation score: skipped — `mvp` tier.** No scoped score, no whole-tree score, no survivor pass.
No `scripts/run-mutation.sh` invocation was made; none was warranted.

## Equivalent mutants

**None.** No mutation run happened, so no surviving mutant exists to classify. Recorded explicitly
rather than omitted, per the stage contract.

## Evidence: final test status (Verifier run reused, hash-identical tree)

The decision is mechanical (`docs/spec-pipeline/mutation-runner.md` §Full suite, one final time).
Mutation-kill work was out of scope at this tier, so the worktree is byte-identical to the tree the
Verifier tested; the reuse check therefore matched exactly and no test command was executed.

command: .standards/scripts/test-run-reuse.sh --check specs/017-contention-flakes/25-verification.md
exit: 0
at: 2026-11-28T18:10:34Z

REUSE a324da1f51283e6860764edc832d9c92160b82d1742b535bf990a2e790bded1d

Carried forward verbatim from `25-verification.md` §Evidence: full test suite:

command: .standards/scripts/agent-test-summary.sh --run /tmp/pipeline/017-contention-flakes-verifier-test-suite.log -- uv run pytest
exit: 0
at: 2026-11-28T17:43:09Z

1090 passed, 1 skipped, 28 deselected in 485.99s (0:08:05)

reused-from: 25-verification.md §Evidence: full test suite (test-run hash a324da1f51283e6860764edc832d9c92160b82d1742b535bf990a2e790bded1d)

Independent hash recomputation at `2026-11-28T18:10:24Z` returned the same
`a324da1f51283e6860764edc832d9c92160b82d1742b535bf990a2e790bded1d`, and the reuse check
at `2026-11-28T18:10:34Z` agreed. No `tree-changed-during-run` line applies: no run was made by
this stage and the hashes bracketing the Verifier's run were identical in its own record.
The fail-safe direction holds — reuse was granted only on an exact hash match, so a stale record
could only have cost a re-run, never skipped one.

**Final test status: GREEN** — 1090 passed, 1 skipped, 28 deselected, exit 0, timestamp
`2026-11-28T17:43:09Z`. The single skip is the environment-gated
`test_s008_ac_008_07_recipient_phone_absent_from_tracked_files` (`E2E_RECIPIENT_PHONE` unset) in an
unmodified spec-008 module; it matches the spec-008 precedent and is not a spec-017 finding.

## Complexity summary (carried from the Refactorer)

| Measure | Result |
|---|---|
| Design-principles gate | exit 0 — **0 FAIL, 3 WARN** (advisory `naming` only) |
| Complexity (ruff `C90`, `max-complexity = 6`) | clean — `uv run ruff check .` exit 0 |
| Formatting | `uv run ruff format --check .` exit 0 (370 files) |
| DRY / YAGNI / SOLID / component-per-file / comments / null-discipline | no findings |
| Property tests | gate skipped at `mvp` tier (production+); 4 `hypothesis` property tests nevertheless ship in `tests/property/test_s017_readiness_properties.py` and run green in the suite |
| Type check (supporting claim) | `uv run mypy --strict app tests` — 322 files, no issues |

The three WARNs, carried verbatim, are all advisory `naming` heuristics on the new script's
required CLI surface — never blocking, flagged to the Architect and recorded here:

WARN Naming: more than three parameters (add_argument) (./scripts/stress_tests.py:73)
WARN Naming: more than three parameters (add_argument) (./scripts/stress_tests.py:75)
WARN Naming: more than three parameters (run) (./scripts/stress_tests.py:90)

## Root causes fixed (carried from the Coder and `10-tasks.md`)

1. **`server.servers` read before startup** — `tests/support/serving.py:44` read
   `server.servers[0].sockets[0]` while uvicorn creates `self.servers` only inside
   `Server.startup()`, producing `AttributeError: 'Server' object has no attribute 'servers'`
   under load. Fixed by binding an owned `listening_socket()` and taking the port from it
   (`readiness.url_for`), never touching `server.servers`.
2. **Fixed 30 s readiness budget** — `tests/e2e/harness.py` hard-coded 30 s, which `uv run uvicorn`
   startup under CPU load exceeded. Fixed with a configurable deadline (`readiness.deadline_seconds`,
   positive-float validated) resolved per call.
3. **Dead child never detected** — `launch` polled a dead child for the whole deadline. Fixed by
   checking liveness before the HTTP probe (and before any pause), failing fast with the process
   log tail and exit code.
4. **`free_port` check-then-bind TOCTOU** — bind port 0, read it, close it, hand the number to a
   server that may lose the race. Fixed by deleting `free_port`, owning the socket for the whole
   server lifetime, and passing it via `--fd` with `pass_fds`.
5. **`uv run` cost inside the nested pytest** — every launch paid `uv` resolution cost while
   competing for the same 30 s budget. Fixed by launching with the same interpreter
   (`[sys.executable, "-m", "uvicorn", ...]`).

## Stress evidence (before / after)

Recorded as the Coder reported it; the Verifier re-ran every profile and reproduced only the
"after" side.

| Profile | Pre-fix tree | Fixed tree | Source |
|---|---|---|---|
| `--runs 30 --workers 8 --load 48` | **54/60**, 6 failures — `AttributeError: 'Server' object has no attribute 'servers'` at `tests/support/serving.py:44` (plus the two known contention flakes) | **60/60** | `/tmp/opencode/ra-017-logs/stress-before-2.log`; fixed tree re-run exit 0 at `2026-11-28T18:03:48Z` |
| `--runs 10 --workers 4 --load 12` | 60/60 in the Coder's own light run (`stress-before.log`) | **20/20** | Verifier §Evidence: stress proof, re-run (mandated), exit 0 at `2026-11-28T17:52:45Z` |

**Calibration caveat, carried forward from the Verifier:** the Verifier could **not** reproduce the
pre-fix failure — the detached pre-fix worktree passed **20/20** at `workers=4, load=12` and
**60/60** at `workers=8, load=48`. The mechanism is confirmed statically (line 44 of the pre-fix
tree is exactly the `server.servers` dereference, and the log's signature matches it), but the
**before/after statistic is Coder-observed only**, not verifier-reproduced. It is load- and
machine-dependent; the fixed tree passed at every profile tried (no counter-observation). Do not
read the 54/60 as an independently reproduced number.

## Risk notes

- **`--fd` is POSIX-only.** The owned-socket launch (`--fd 0`, `pass_fds=...`) works on Linux/macOS,
  not Windows. This repo's CI and deploy are Linux/bash, so it matches today's targets; a Windows
  developer would need the fallback path. Recorded, not blocking.
- **3 advisory `naming` WARNs** at `scripts/stress_tests.py:73,75,90` — no FAIL, no action.
- **Branch is behind `origin/main` by 2 commits** at report time (`f860a94` spec 014, `102493a`
  spec 016), one more than the Verifier recorded. The Verifier's trial
  `git merge --no-commit origin/main` at `2026-11-28T17:54:40Z` was **clean** (no conflicts), and
  the later `102493a` delta touches no path this branch modifies —
  `comm -12` of the two changed-path sets is empty, mechanically checked in this run. The branch
  is therefore still textually disjoint from `main`; a merge trial was not re-run by this stage.
- The known contention flakes `test_s011_ac_011_35` and `test_s009_ac_009_14` appear in the Coder's
  pre-fix stress failures; they are fixed-tree green in every re-run recorded above.

## Remediation record

**None — no BLOCK occurred.** No gate was re-run to green; no phase-1 or phase-2 budget was
consumed beyond the initial attempt.

Carried forward, not invented:

- `25-verification.md`: **attempt 1 of 3, phase 1, nothing retried** (no BLOCK, no FAIL to relay).
- Orchestrator loop summary (`runs.jsonl`, spec 017 entry, run
  `15a98ec1-7b20-4bea-afef-ed49c70ea484`): `"outcome":"pass"`, `loopCount: 0`,
  `phase1Retries: 0`, `phase2Retries: 0`.

Phase 1: resolved at attempt 1 of 3. Phase 2: not entered. Phase 3: not applicable (stage 5c).

## Verdict

**SKIPPED (mvp tier) — pipeline green.** The mutation gate is inapplicable at this tier, not
failed; the final-test-status requirement is satisfied by the hash-identical reuse of the
Verifier's green run; there are no equivalent mutants to name. No commit, push, or PR was made —
that is stage 5b's job.

| Gate | Value |
|---|---|
| Verifier verdict (carried) | PASS — attempt 1, phase 1, 1090 passed / 1 skipped |
| Mutation score | skipped — `mvp` tier (no tool configured, no prior report) |
| Equivalent mutants | none (no run) |
| Complexity (carried) | 0 FAIL / 3 advisory WARN; ruff `C90` ≤ 6 clean |
| Final test status | GREEN — 1090 passed, 1 skipped, 28 deselected, exit 0 (reused, hash `a324da1f…`) |
| Remediation | none; phase 1 attempt 1 of 3, no BLOCK |
PR: https://github.com/RexiAI/recepcionista-ai/pull/29 (6 commits + merge of origin/main)

## 40-deploy.md

# 017 — Deploy verification (stage 5c, phase 3)

Spec: `specs/017-contention-flakes/`
Branch: `spec/017-contention-flakes` (HEAD `242295257d1c99243a9932d8987a6d8f71554508`)
PR: https://github.com/RexiAI/recepcionista-ai/pull/29 (draft)
Repo classification: **non-frontend** (Python / FastAPI backend — `pyproject.toml`, no `vercel.json`, no `package.json`, no Angular/React/Next/Ionic dependency, no `.vercel/` project, no Vercel Git integration)
Phase-3 attempts: **0** (a recorded skip consumes no phase-3 attempt)
Phase-2 precondition: green — CI round 1 PASS (9 pass, 3 skipping, 0 fail), recorded in `25-verification.md` §Post-PR CI check — round 1 of 3
Deploy URL: none applicable
Build status: skip
Health check status: skip
E2E verdict: skip

## Evidence: frontend signal scan (repo classification)

command: find . -maxdepth 4 \( -name vercel.json -o -name package.json -o -name angular.json \) -not -path "./node_modules/*" -not -path "./.standards/*"; grep -oiE "(angular|next|react|@ionic|vite)" pyproject.toml; ls -d .vercel
exit: 0 (no matches)
at: 2026-11-28T18:22:07Z

```
# (no frontend manifest, framework dependency, or linked Vercel project found)
```

## Evidence: PR head identity (phase-3 precondition)

command: git rev-parse HEAD; gh pr view 29 --json headRefOid
exit: 0
at: 2026-11-28T18:22:07Z

```
242295257d1c99243a9932d8987a6d8f71554508
242295257d1c99243a9932d8987a6d8f71554508
```

## Evidence: phase-2 CI gate (phase-3 does not start on a phase-2 FAIL)

command: gh pr checks 29 --json name,state,bucket,workflow,link
exit: 0
at: 2026-11-28T18:20:14Z

```
skipping  CI               Build & Release
pass      CI               Contract Tests
skipping  CI               Docker Build & Push
pass      CI               Integration Tests
pass      CI               Lint & Format
pass      CI               Security Scan
pass      CI               Typecheck
pass      CI               Unit Tests
pass      Deploy           Build image
skipping  Deploy           Deploy with Kamal
pass      Security scans   security / CodeQL SAST
pass      Security scans   security / Trivy Filesystem Scan
```

Phase-2 verdict: PASS — 9 pass, 3 skipping (push-only jobs), 0 fail.

## Evidence: Vercel lane absence

command: (see frontend signal scan above)
exit: 0
at: 2026-11-28T18:22:07Z

```
no vercel.json
no package.json
no .vercel project dir
```

No Vercel project is linked to this repository, so there is no Git-integration
preview deployment to wait for, health-check, or run E2E against. Per
`.standards/docs/spec-pipeline/deployer.md §What you do (frontend repos, phase 3)`,
this stage applies to frontend child repos only; a non-frontend repo exits with a
recorded skip and never fails the deploy gate.

## Evidence: Kamal/VPS lane (context, not a stage-5c target)

command: gh run view 46174567099 --json jobs --jq '.jobs[] | [.name,.conclusion] | @tsv'
exit: 0
at: 2026-11-28T18:23:10Z

```
Build image	success
Deploy with Kamal	skipped
```

command: gh run view 46174567099 --log | grep -iE "deploy skipped|configured="
exit: 0
at: 2026-11-28T18:23:10Z

```
Build image	Guard	2026-11-28T18:13:01.0832438Z deploy skipped: secrets not configured
```

The container lane built the image successfully; the Kamal production deploy job
skipped because no deploy credentials are configured (`scripts/deploy-guard.sh`).
That is the designed grace skip (`docs/DEPLOYMENT.md §Guard Clause: Safe Skipping`),
and production verification is the separate post-merge lane
(`docs/spec-pipeline/post-pr-loops.md`), not stage 5c.

## Notes

- Pre-existing working-tree state, left untouched (never stashed, never committed):
  `specs/017-contention-flakes/25-verification.md` (+100 lines of phase-2 evidence)
  and `runs.jsonl` (+1 line). Both are pipeline-owned spec artifacts written by the
  phase-2 loop after the PR's last commit; they are stage 5d's to commit. This stage
  wrote only this file.
- No `VERCEL_TOKEN` lookup was attempted: there is no linked Vercel project to
  resolve, so the token's presence is irrelevant here and is not a configuration
  defect (`deployer.md §Vercel CLI access`).

Verdict: SKIPPED — Non-frontend repo — deploy verification not applicable
