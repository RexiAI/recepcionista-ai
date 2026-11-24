# 30-report — 001-bilingual-demo-receptionist

Pipeline mode: full. Autopilot: false. Tier: mvp (README.md line 4). Stack: Python/FastAPI.

## Verdict: GREEN

## Verifier verdict (carried forward)
PASS (`25-verification.md`, phase-1 attempt 2).

## Mutation score
skipped — mvp tier (mutation testing is a production-tier gate per docs/spec-pipeline/coder.md §Conformance tiers). No mutation run performed; no survivors; no scope/score to report.

## Equivalent mutants
none (no mutation run).

## Complexity summary (carried from Refactorer / Verifier)
ruff C901 max-complexity 6 over app, tests: exit 0. mypy app: 55 files, no issues.
Design-principles gate: 0 FAIL, 11 WARN (4 DRY import/field-block duplications, 1 LSP isinstance x3 in app/services/booking_service.py, 6 naming >3-params) — flagged to Architect, not blocking.

## Evidence: final test status

command: .standards/scripts/agent-test-summary.sh --run /tmp/pipeline/001-mut-suite.log -- .venv/bin/pytest -q -rs
exit: 0
at: 2026-11-24T08:45:12Z
Test-run hash: 3881da90b9fe2aa3508f810704d9acd278283c5db1b5f03cc6a3aee402782c41
(pre-run and post-run hash identical)

SUMMARY: mode=run exit=0 signal=0 log_lines=9
Reuse check (`test-run-reuse.sh --check 25-verification.md`) returned `RERUN hash-mismatch` (exit 1), so the suite was re-run rather than reused. The Verifier's own run was 163 passed; the .standards submodule pointer moved since (fix 536d67a), which the hash accounts for.
Note: the hash tool printed `fatal: Unable to hash .standards` on stderr (submodule), non-fatal.

## Remediation record
- Phase 1: one BLOCK (gate `traceability`, tooling: standards script did not scan Python tests) — resolved at phase-1 attempt 2 via user-authorized fix in .standards (536d67a, branch fix/traceability-python-tests) and scoped re-verification. Phase 1 budget used 1 of 3 retries... attempts: 2.
- Phase 2: none. Phase 3: none.

## Notes for PR Opener
- Bump `.standards` submodule pointer to 536d67a (or merged successor) so CI reproduces the traceability pass.

PR: https://github.com/RexiAI/recepcionista-ai/pull/6
Commits: 3 (fix remediation, standards bump, spec docs) + this record commit

Round 2 (phase 2): rebased onto origin/main 493b3c8, re-pinned ci-security to 6eb2287; standards pointer kept at ce86d78.
