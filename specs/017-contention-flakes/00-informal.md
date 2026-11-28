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
