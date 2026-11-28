# AC-013 (Task 1): Type-check tests in CI

## AC-013-01 — mypy clean over app and tests
Given the repository after this change
When `uv run mypy --strict app tests` runs
Then it exits 0 with no errors

## AC-013-02 — CI checks tests
Given `.github/workflows/ci-python.yml`
When the Typecheck step is read
Then its command is `uv run mypy --strict app tests`

## AC-013-03 — no test assertion altered
Given the diff of `tests/` for Task 1
When `assert` lines are compared with main
Then no existing `assert` line is removed or modified
