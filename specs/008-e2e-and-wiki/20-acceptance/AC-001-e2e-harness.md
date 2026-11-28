# AC-001: E2E harness

## AC-008-01 — Missing credential skips naming the variable
Given `RECEPTIONIST_STT_API_KEY` is unset and `E2E_REQUIRED` is unset
When a test calls `require_env("RECEPTIONIST_STT_API_KEY", "RECEPTIONIST_LLM_API_KEY")` with only the LLM key set
Then the test is skipped with reason `missing env var(s): RECEPTIONIST_STT_API_KEY`
And the reason contains no env var value

## AC-008-02 — E2E_REQUIRED turns a skip into a failure
Given `E2E_REQUIRED=1` and `RECEPTIONIST_STT_API_KEY` is unset
When a test calls `require_env("RECEPTIONIST_STT_API_KEY")`
Then the test fails with reason `missing env var(s): RECEPTIONIST_STT_API_KEY`

## AC-008-03 — E2E tests are excluded from the default run
Given the repository test configuration
When `uv run pytest --collect-only -q` runs
Then no collected test id is under `tests/e2e/`
And `uv run pytest -m e2e --collect-only -q tests/e2e` collects every `test_s008_` E2E test

## AC-008-04 — run_id is unique per test
Given two tests using the `run_id` fixture
When both run
Then each value matches `^e2e-[0-9a-f]{12}$` and the two values differ

## AC-008-05 — Live server readiness is polled
Given the `live_server` fixture
When it starts uvicorn on a free port
Then it returns only after `GET /health` answered 200
And the fixture code contains no fixed `time.sleep` longer than the 0.25 s poll interval

## AC-008-06 — Live server not ready fails with the URL
Given a server that never answers `/health` within the deadline
When the readiness poll expires
Then `TimeoutError` is raised whose message contains the health URL
And the server process is terminated
