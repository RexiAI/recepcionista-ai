# AC-017: Shared readiness and port-ownership primitives

Module under test: `tests/support/readiness.py`.

## AC-017-01 — A listening socket is bound on a kernel-assigned port
Given the `readiness.listening_socket()` context manager
And the context is entered
Then the socket family is `AF_INET` and its type is `SOCK_STREAM`
And `getsockname()` is `("127.0.0.1", port)` with `port > 0`
And `getsockopt(SOL_SOCKET, SO_ACCEPTCONN) == 1`
When the context exits
Then `sock.fileno() == -1`
And a fresh socket can bind the captured port without raising.

## AC-017-02 — `url_for` names the bound port
Given a socket obtained from `listening_socket()`
When `url_for(sock)` is called
Then the result equals `f"http://127.0.0.1:{sock.getsockname()[1]}"`.

## AC-017-03 — Readiness returns on the first 200 and pauses at most 0.25 s
Given a probe that answers 503, then 503, then 200
And a recording pause function and a monotonic fake clock
When `wait_http_ready(url, 30, get=probe, clock=clock, pause=pauses.append)` is called
Then it returns without raising
And the recorded pauses are `[0.25, 0.25]`
And `readiness.POLL_INTERVAL == 0.25`.

## AC-017-04 — Deadline expiry names the URL and the deadline
Given a probe that always answers 503
And a clock that advances one second per call
When `wait_http_ready("http://127.0.0.1:9/health", 3, get=probe, clock=clock)` is called
Then `TimeoutError` is raised
And the message contains `http://127.0.0.1:9/health` and `3`.

## AC-017-05 — A dead process fails fast and carries the log tail
Given an `alive` callable that returns `False` on its first call
And a `log_path` whose file contains `address already in use`
When `wait_http_ready(url, 30, alive=alive, log_path=log_path, get=probe, clock=clock)` is
called
Then `ServerStartupError` is raised before any pause is recorded
And the message contains `address already in use`.

## AC-017-06 — The readiness deadline is configurable and validated
Given `TEST_READY_DEADLINE` is unset
When `deadline_seconds()` is called
Then it returns `120.0`
Given `TEST_READY_DEADLINE=5`
When `deadline_seconds()` is called
Then it returns `5.0`
Given `TEST_READY_DEADLINE=abc` or `TEST_READY_DEADLINE=0`
When `deadline_seconds()` is called
Then `ValueError` is raised and the message names `TEST_READY_DEADLINE`.
