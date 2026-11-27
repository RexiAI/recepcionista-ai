# 012 — Verification (stage 4)

Attempt: 1, phase 1 (full run). Mode: full. SPEC_LOOP_COUNT=0 SPEC_PHASE1_RETRIES=0 SPEC_PHASE2_RETRIES=0.
Branch: spec/012-vendor-neutral-names (worktree /tmp/opencode/ra-012; changes uncommitted, pre-PR).

## Verdict: PASS

Failing gate IDs: none. Warnings: 2 (design-principles WARN, pre-existing code in `meta_webhooks.py`, not introduced by this diff).

## Evidence: scenario traceability

command: .standards/scripts/check-scenario-traceability.sh --spec 012-vendor-neutral-names --json
exit: 0
at: 2026-11-27T22:11:18Z

{
  "checks": [1, 2],
  "passes": ["AC-012-01 — traced to a test", "AC-012-02 — traced to a test", "AC-012-03 — traced to a test", "AC-012-04 — traced to a test", "AC-012-05 — traced to a test", "AC-012-06 — traced to a test", "AC-012-07 — traced to a test", "AC-012-08 — traced to a test", "AC-012-09 — traced to a test", "AC-012-10 — traced to a test", "AC-012-11 — traced to a test", "AC-012-12 — traced to a test", "AC-012-13 — traced to a test", "AC-012-14 — traced to a test", "AC-012-15 — traced to a test", "AC-012-16 — traced to a test", "AC-012-17 — traced to a test"],
  "fails": []
}

Mandatory check (1): all 17 scenarios map to `test_s012_ac_012_01` … `test_s012_ac_012_17` in `tests/acceptance/test_s012_vendor_neutral_names.py` (one function per ID, verified by reading the file).

## Evidence: full test suite

command: .venv/bin/python -m pytest -o addopts="" -m "not e2e" -rN -q -p no:cacheprovider --junitxml=/tmp/opencode/pipeline/012-junit.xml
exit: 0
at: 2026-11-27T22:11:32Z
Test-run hash: c3beeea7925ccd2f1a664cfe420ff371ca4cc04474a085af92c7861336fa153d

SUMMARY: mode=run exit=0 signal=0 log_lines=15 log=/tmp/opencode/pipeline/012-verifier-suite.log
969 passed, 5 deselected in 361.28s (0:06:01)
junit: <testsuite name="pytest" errors="0" failures="0" skipped="0" tests="969" ...>
Pre-run hash equals post-run hash (tree unchanged during run). 0 skipped. 5 deselected = `e2e` marker (project default exclusion).
full log: §Raw log: full test suite

## Evidence: complexity gate

command: .venv/bin/ruff check app/api/routers/meta_webhooks.py app/core/config.py scripts/deploy_secrets.py tests/acceptance/test_s012_vendor_neutral_names.py tests/unit/test_s012_vendor_scan_properties.py tests/support/whatsapp.py tests/acceptance/test_s004_ac_002_calendar_schema.py tests/acceptance/test_s006_ac_001_schema.py tests/acceptance/test_s007_ac_001_webhook_signature.py tests/acceptance/test_s007_ac_009_remove_tenant_secret.py tests/acceptance/test_s009_ac_009_deploy_secrets.py
exit: 0
at: 2026-11-27T22:17:44Z

All checks passed!
(ruff select includes C90, `[tool.ruff.lint.mccabe] max-complexity = 6` in pyproject.toml)

## Evidence: design-principles gate

command: .standards/scripts/check-code-principles.sh --json -BaseRef origin/main
exit: 0
at: 2026-11-27T22:17:53Z

{
  "tier": "mvp",
  "gates": ["complexity", "dry", "yagni", "solid", "component-per-file", "property-tests", "comments", "naming", "null-discipline"],
  "fails": [],
  "warns": [{ "message": "Possible duplication (2x identical 4-line block, first at ./app/api/routers/meta_webhooks.py:54): raise ApiError(400, \"INVALID_PAYLOAD\", \"body is not valid JSON\") from None /if not isinstance(payload, dict): /raise ApiError(400, \"INVALID_PAYLOAD\", \"body must be a JSON object\") /except ValueError:", "file": "./app/api/routers/meta_webhooks.py", "line": "54" }, { "message": "Naming: more than three parameters (InboundConversationService) (./app/api/routers/meta_webhooks.py:74)", "file": "./app/api/routers/meta_webhooks.py", "line": "74" }]
}

WARN flagged to the Architect: both WARN lines point at lines untouched by this spec's diff (only lines 34/36/44/46 changed in that file); not a stop.

## Evidence: scenario-to-behavior spot check

command: .venv/bin/python -m pytest -o addopts="" -q -p no:cacheprovider "tests/acceptance/test_s012_vendor_neutral_names.py::test_s012_ac_012_04_unconfigured_app_secret_answers_503" "tests/acceptance/test_s012_vendor_neutral_names.py::test_s012_ac_012_12_calendar_vendor_words_detected" tests/acceptance/test_s007_ac_001_webhook_signature.py
exit: 0
at: 2026-11-27T22:18:09Z

.............                                                            [100%]
13 passed in 3.47s

- AC-012-04 (Given no messaging app secret / When POST `/v1/webhooks/meta` / Then 503 `MESSAGING_NOT_CONFIGURED`): test builds `wa_app(app_secret=None)`, POSTs, asserts `status_code == 503` and `json()["code"] == "MESSAGING_NOT_CONFIGURED"`. Matches. Production path `_require_signature` raises `ApiError(503, "MESSAGING_NOT_CONFIGURED", ...)` before any parse.
- AC-012-12 (Given files with `CALCOM_API_KEY_X` and `CALENDLY_PAT_X` / When `vendor_violations` / Then both reported): test asserts exact list `["a.yml: CALCOM_API_KEY_X", "b.yml: CALENDLY_PAT_X"]`. Matches.
- Behavior-unchanged check (mandatory 4): merged s007 AC-001 suite (fail closed on unset secret 05, empty secret 10, signature over raw bytes 09, signature before JSON parsing 07, before tenant lookup 06) all pass; `meta_webhooks.py` diff is the two field reads + two error code/message strings only — status codes 503/403/401 and verify-on-raw-body unchanged.

## Findings: no unaccounted behavior

- `git diff origin/main --stat`: 15 tracked files + 2 new test files; every hunk is a rename from R1–R11 or a docs row (Task 4).
- `.github/workflows/deploy.yml` (2 lines, R3/R4 env passthrough) is not listed in the rename table's "Where" column but is required by Task 4 "No file outside docs/changes/ and docs/research/ contains `RECEPTIONIST_META_`" and AC-012-17; names-only, accounted.
- Mandatory check (2) merged-test diff vs origin/main: changed lines are exactly — s004 `api_key_env` R9; s006 key tuple R4; s007 AC-001 05 delenv R4, 05b setenv R4 + attribute R2; s007 AC-009 04 asserted string R4; s009 PLATFORM list R4/R3 and line 180 fixture R4 (human-authorized); `tests/support/whatsapp.py` kwargs R1/R2. No other assertion changed. `tests/support/deploy.py` unchanged — `calcom`/`calendly` already present in `VENDOR_TOKENS` on origin/main (lines 31–32), so the authorized extension was a no-op.
- Mandatory check (3): `grep -rnE "RECEPTIONIST_META_|META_NOT_CONFIGURED|meta_verify_token|meta_app_secret|CALCOM_API_KEY_|CALENDLY_PAT_|WHATSAPP_TOKEN_|META_TOKEN_" app config scripts .env.example .kamal .github docs README.md --exclude-dir=changes --exclude-dir=research` → no matches (exit 1). Spec-012 'Cambios incompatibles' rows (puesta-en-marcha.md:234–237) describe old names descriptively only.
- Out-of-scope (recorded, not fixed): pre-existing DRY/naming WARNs in `meta_webhooks.py`; mypy/bandit not re-run here (not a stage-4 gate).

## Raw log: full test suite

command: .venv/bin/python -m pytest -o addopts="" -m "not e2e" -rN -q -p no:cacheprovider --junitxml=/tmp/opencode/pipeline/012-junit.xml
exit: 0
at: 2026-11-27T22:11:32Z

........................................................................ [  7%]
........................................................................ [ 14%]
........................................................................ [ 22%]
........................................................................ [ 29%]
........................................................................ [ 37%]
........................................................................ [ 44%]
........................................................................ [ 52%]
........................................................................ [ 59%]
........................................................................ [ 66%]
........................................................................ [ 74%]
........................................................................ [ 81%]
........................................................................ [ 89%]
........................................................................ [ 96%]
.................................                                        [100%]
969 passed, 5 deselected in 361.28s (0:06:01)

Telemetry: appended to runs.jsonl (outcome pass), exit 0.

## Post-PR CI check — round 1 (phase 2, attempt 1 of max 3)

PR: https://github.com/RexiAI/recepcionista-ai/pull/22 — head 9400a13bb3b0d9953b442a4bbb9d3e3a66be5af7

### Evidence: post-PR CI checks

command: gh pr checks 22 --repo RexiAI/recepcionista-ai --watch ; gh pr checks 22 --repo RexiAI/recepcionista-ai --json name,state,bucket,workflow,link
exit: 1 (watch: at least one check failed; all terminal, none pending)
at: 2026-11-27T22:27:04Z

| Workflow | Check | Bucket |
|---|---|---|
| CI | Lint & Format | pass |
| CI | Typecheck | pass |
| CI | Security Scan | pass |
| CI | Unit Tests | **fail** |
| CI | Contract Tests / Integration Tests / Build & Release / Docker Build & Push | skipping (downstream of Unit Tests) |
| Security scans | security / CodeQL SAST | pass |
| Security scans | security / Trivy Filesystem Scan | pass |
| Deploy | Build image | pass |
| Deploy | Deploy with Kamal | skipping (PR event — no real deploy) |

command: gh run list --repo RexiAI/recepcionista-ai --commit 9400a13bb3b0d9953b442a4bbb9d3e3a66be5af7 --json databaseId,workflowName,status,conclusion,event
exit: 0

Deploy 46076008282 completed/success (pull_request); Security scans 46076008524 completed/success; CI 46076008188 completed/failure. No zero-job / startup_failure runs.

Failing check IDs (gh api .../commits/9400a13.../check-runs, conclusion==failure): 140763807210 (Unit Tests).

Last log excerpt (gh run view 46076008188 --log-failed):

    FAILED tests/acceptance/test_s009_ac_001_dockerfile.py::test_s009_ac_001_04_no_tenant_files_or_env_files_baked_in - shutil.Error: ... '/home/runner/work/recepcionista-ai/recepcionista-ai/.opencode/commands' ... [Errno 2] No such file or directory (also .opencode/agents, .opencode/skills)
    FAILED tests/acceptance/test_s009_ac_002_kamal_config.py::test_s009_ac_002_04_no_committed_secret_values_or_ip_literals - FileNotFoundError: [Errno 2] No such file or directory: '.../.standards/scripts/check-no-hardcoded-secrets.sh'
    2 failed, 967 passed, 5 deselected in 330.74s

Diagnosis: CI checkout lacks the `.standards` submodule, so `.opencode/{commands,agents,skills}` symlinks dangle and `.standards/scripts/check-no-hardcoded-secrets.sh` is absent. Not caused by spec 012 (no s009 test or Dockerfile/Kamal file touched in those paths): main CI run 46072150436 (head 2f2dfd4) fails with the identical 2 tests. Fix target: CI workflow checkout (submodules) or the two s009 tests' handling of missing submodule — route via orchestrator, out of this spec's rename scope.

**Round 1 verdict: FAIL** — failing gate: post-pr-ci (Unit Tests, check-run 140763807210). Pre-existing on main; not green.
