# AC-017: Stress-proof harness

Script under test: `scripts/stress_tests.py`.

## AC-017-17 — `--list-targets` prints the two named node IDs
When `python scripts/stress_tests.py --list-targets` runs
Then it exits 0
And stdout is exactly one line per default target, containing
`tests/acceptance/test_s011_ac_008_e2e_hygiene.py::test_s011_ac_011_35_missing_credentials_skip_with_reason`
and
`tests/acceptance/test_s009_ac_005_public_endpoints.py::test_s009_ac_009_14_unauthenticated_upgrade_is_rejected_by_the_app`.

## AC-017-18 — A passing matrix exits 0 with a count
Given the cheap node
`tests/unit/test_s008_e2e_harness.py::test_s008_ac_008_04_run_id_shape_and_uniqueness`
When `python scripts/stress_tests.py --runs 2 --workers 2 --load 0 <node>` runs
Then it exits 0
And stdout contains `2/2`.

## AC-017-19 — A failing run exits nonzero and names the target
Given the nonexistent node `tests/unit/test_s008_e2e_harness.py::test_s017_does_not_exist`
When the script runs with `--runs 1 --workers 1 --load 0 <node>`
Then it exits with a nonzero status
And stdout contains the node id and at least one line of pytest's own output.

## AC-017-20 — Invalid dimensions exit 2
When the script is invoked with `--runs 0`, with `--workers 0`, or with `--load -1`
Then it exits 2
And stderr names the rejected option.

## AC-017-21 — Load burners are stopped on exit
Given the cheap node
`tests/unit/test_s008_e2e_harness.py::test_s008_ac_008_04_run_id_shape_and_uniqueness`
When `python scripts/stress_tests.py --runs 1 --workers 1 --load 1 <node>` runs
Then it exits 0
And stdout contains a line matching `load pids: <pid>`
And after the process exits, `os.kill(pid, 0)` raises `ProcessLookupError` for that pid.
