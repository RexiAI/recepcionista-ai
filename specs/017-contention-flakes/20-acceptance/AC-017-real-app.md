# AC-017: `real_app` starts on an owned socket and reports timeouts honestly

Fixture under test: `tests/support/serving.py::real_app`.

## AC-017-07 — The app serves on its owned port
Given an existing temporary directory
When `real_app(tmp_path)` is entered
Then the yielded URL starts with `http://127.0.0.1:` and its port is greater than zero
And `httpx.get(url + "/health", timeout=10).status_code == 200`.

## AC-017-08 — Slow startup past the deadline raises `TimeoutError`, never `AttributeError`
Given `app.main._lifespan` replaced by a lifespan that awaits 0.5 s before yielding
And `readiness.PROBE_TIMEOUT` monkeypatched to 0.05
When `real_app(tmp_path, ready_deadline=0.1)` is entered
Then `TimeoutError` is raised within five seconds
And the message contains `http://127.0.0.1:`
And the raised exception is not `AttributeError`
And `"server.servers"` does not occur in `inspect.getsource(serving.real_app)`.

## AC-017-09 — Concurrent instances use distinct ports
Given two existing temporary directories
When two `real_app` contexts are entered together
Then the two URLs differ and their ports differ
And `/health` on both URLs answers 200.

## AC-017-10 — Teardown stops the server and releases the port
Given a URL captured from `real_app`
When the `real_app` context exits
Then `socket.create_connection((host, port), timeout=1)` raises `OSError`.
