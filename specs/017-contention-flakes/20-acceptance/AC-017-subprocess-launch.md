# AC-017: Subprocess launch — inherited socket, same interpreter, liveness-aware readiness

Helpers under test: `tests/e2e/harness.py` (`uvicorn_command`, `launch`, `wait_ready`).

## AC-017-11 — `uvicorn_command` runs the same interpreter and passes the socket fd
Given a socket obtained from `listening_socket()`
When `cmd = uvicorn_command(sock)` is evaluated
Then `cmd[0] == sys.executable`
And `cmd[1:4] == ["-m", "uvicorn", "app.main:app"]`
And `cmd[cmd.index("--fd") + 1] == str(sock.fileno())`
And no element equals `"uv"`
And `"--port"` does not occur in `cmd`.

## AC-017-12 — `launch` serves through the inherited socket and stops the child
Given a temporary directory containing `base_tenant("probe")` written under `tenants/`
And a socket obtained from `listening_socket()`
And a spy that records every `subprocess.Popen`
When `launch(uvicorn_command(sock), server_env(tmp, {}), url_for(sock) + "/health",
  tmp / "server.log", pass_fds=(sock.fileno(),))` is entered
Then `httpx.get(url_for(sock) + "/health", timeout=10).status_code == 200` inside the block
And `proc.poll() is not None` for the recorded child after the block exits.

## AC-017-13 — A child that dies before readiness is reported immediately
Given the command `[sys.executable, "-c", "print('boom', flush=True); raise SystemExit(1)"]`
And a health URL on an unused local port
When `launch(command, {}, health_url, tmp_path / "dead.log", deadline_s=30)` is entered
Then `ServerStartupError` is raised within three seconds
And the message contains `boom` and `code 1`.

## AC-017-14 — `launch` without an explicit deadline uses `TEST_READY_DEADLINE`
Given `TEST_READY_DEADLINE=1`
And a child `[sys.executable, "-c", "import time; time.sleep(30)"]` that never serves
When `launch(command, {}, "http://127.0.0.1:9/health", log)` is entered
Then `TimeoutError` naming `http://127.0.0.1:9/health` is raised
And the elapsed wall-clock time is under five seconds.
