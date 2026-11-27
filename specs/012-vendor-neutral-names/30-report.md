# 012 — Report (stage 5a, Mutation Runner)

Branch: spec/012-vendor-neutral-names. Mode: full. Tier: mvp. No commit/push.

- Verifier verdict (carried forward): PASS, attempt 1, phase 1 (969 passed, 5 deselected).
- Mutation score: skipped — mvp tier (mutation testing is a production-tier gate).
- Equivalent mutants: none (no mutation run).
- Complexity summary (carried): ruff C90 max-complexity 6 clean on all changed files; design-principles gate exit 0, 0 FAIL, 2 WARN.
- Remediation record: none (no BLOCK; Verifier PASS on attempt 1; SPEC_PHASE1_RETRIES=0, SPEC_PHASE2_RETRIES=0).

## Evidence: final test status

command: .venv/bin/python -m pytest -o addopts="" -m "not e2e" -rN -q -p no:cacheprovider --junitxml=/tmp/opencode/pipeline/012-junit.xml
exit: 0
at: 2026-11-27T22:11:32Z
reused-from: 25-verification.md §Evidence: full test suite (test-run hash c3beeea7925ccd2f1a664cfe420ff371ca4cc04474a085af92c7861336fa153d)
(`scripts/test-run-reuse.sh --check` → `REUSE c3beeea7…`; no test code added by this stage.)

## Evidence: bandit

command: uv run bandit -r app/ -q
exit: 0
at: 2026-11-27T22:19:09Z
No issues reported.

## Evidence: mypy

command: uv run mypy app
exit: 0
at: 2026-11-27T22:19:10Z
Success: no issues found in 126 source files

## Notes for reviewers

- **BREAKING env/code rename**: `RECEPTIONIST_META_VERIFY_TOKEN` → `RECEPTIONIST_MESSAGING_VERIFY_TOKEN`; `RECEPTIONIST_META_APP_SECRET` → `RECEPTIONIST_MESSAGING_APP_SECRET`; error code `META_NOT_CONFIGURED` → `MESSAGING_NOT_CONFIGURED`. Example env / deploy refs (`.env.example`, `.github/workflows/deploy.yml`, docs) updated. Operators must rename deployed secrets before rollout.
- **Human-authorized merged-test changes (name-only)**: the list in `10-tasks.md` (s004 AC-002 `api_key_env`; s006 AC-001 key tuple; s007 AC-001 / AC-009 env names and asserted string; s009 AC-009 PLATFORM list) plus the s009 deploy_secrets fixture line ~180. No assertion semantics changed; `tests/support/deploy.py` unchanged.
- **Pre-existing mypy errors**: 6 mypy errors in test files exist on main (not introduced here); `mypy app` is clean. Follow-up spec proposed.
- **Pre-existing WARN**: 2 design-principles WARNs in `app/api/routers/meta_webhooks.py` (duplicated 4-line block line 54; >3 params line 74) on untouched lines; left as is.
- **Out-of-scope follow-ups (not fixed)**: `TWILIO_SAMPLE_RATE`, `META_PREFIX`, test-stub `CALCOM_*` / `TWILIO_TOKEN` names, `whatsapp:` YAML key.
PR: https://github.com/RexiAI/recepcionista-ai/pull/22 (5 commits)
