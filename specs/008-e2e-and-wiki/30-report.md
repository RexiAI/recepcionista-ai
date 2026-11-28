# Report — spec 008-e2e-and-wiki (stage 5a)

Branch: spec/008-e2e-and-wiki. Mode: full. Tier: mvp.

## Verifier verdict (carried forward)

PASS — attempt 1, phase 1 (25-verification.md). 1004 junit tests, 1 named skip (AC-008-07, E2E_RECIPIENT_PHONE unset; executed separately with var set, 3 passed).

## Mutation score

skipped — mvp tier (mutation testing is a production-tier gate, docs/spec-pipeline/coder.md §Conformance tiers).

## Equivalent mutants

none (no mutation run).

## Complexity summary (carried from Refactorer/Verifier)

command: uv run ruff check --select C901 --config 'lint.mccabe.max-complexity=6' app tests scripts
exit: 0
at: 2026-11-28T00:00:39Z

All checks passed. Design principles: 0 FAIL, 99 WARN (all pre-existing, none in branch files).

## Final test status

command: uv run pytest -rs --junitxml=/tmp/pipeline/j.xml
exit: 0
at: 2026-11-27T23:53:55Z
reused-from: 25-verification.md §Evidence: full test suite (test-run hash b48bfce7c71576b4dd29ebee2a694197ccad9bff439fd578591f9c4ace6ca384)

scripts/test-run-reuse.sh --check → REUSE (exit 0, checked 2026-11-28T00:02:25Z). 1003 passed, 1 skipped, 28 deselected.

## Human-authorized change to a merged test

AC-011-35 (`test_s011_ac_011_35_missing_credentials_skip_with_reason`, tests/acceptance/test_s011_ac_008_e2e_hygiene.py): per-skip predicate loosened from "names RECEPTIONIST_STT_API_KEY or RECEPTIONIST_TTS" to regex `missing env var\(s\): [A-Z][A-Z0-9_]*`; the "any RECEPTIONIST_STT_API_KEY" assertion retained. Name and scenario ID unchanged. Authorized per docs/TESTING.md §Tests That Encode a Defect; recorded in 45-decisions.md §PR notes.

## Limitations

- 23 live-provider e2e tests never run: no sandbox credentials available. Their assertions (e.g. AC-008-14) are unexercised. Credential-less lane: 5 passed, 23 skipped, every skip names its missing var.
- `E2E_REQUIRED` repository variable makes skips fail (E2E_REQUIRED=1 ⇒ pytest.fail) — use it in the credentialed CI lane.
- `publish_wiki.sh`: https remote without WIKI_PUSH_TOKEN refuses; ssh/local remotes push with `--push` using the available ssh key (ambient credentials, by design).

## Warnings / follow-ups

- WARN `mypy-tests-e2e`: 14 new mypy errors in this branch's test files (tests/e2e/conftest.py, test_s008_calendar.py ×6, tests/property/test_s008_e2e_properties.py, tests/unit/test_s008_e2e_harness.py ×3, test_s008_repo_hygiene.py, test_s008_workflow.py ×2). CI checks only `mypy --strict app` (passes). Follow-up spec: clean test typing.
- 99 pre-existing design-principles WARNs (none introduced here).

## Remediation record

none — no BLOCK occurred. Verifier passed on attempt 1 (SPEC_PHASE1_RETRIES=0, SPEC_PHASE2_RETRIES=0).
PR: https://github.com/RexiAI/recepcionista-ai/pull/23 (11 commits)
