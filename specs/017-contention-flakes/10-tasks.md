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
