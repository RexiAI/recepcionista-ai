# 012-vendor-neutral-names

> Spec pipeline archive. Original source: `specs/012-vendor-neutral-names/` (deleted by this script).
> Archived: 2026-11-27

## Original ask

# 012 — Remaining vendor-named configuration → role-based names

## Why
Human principle (2026-11-27): `.env` and tenant YAML must be configurable and never hardcoded to a provider.
Spec 011 renamed the voice/telephony names; spec 009's specifier found remaining vendor-named configuration:
- `RECEPTIONIST_META_APP_SECRET`, `RECEPTIONIST_META_VERIFY_TOKEN` (app/core/config.py) and error code `META_NOT_CONFIGURED`.
- Example env-var names in `config/tenants/example.yml` comments/values (e.g. `CALCOM_API_KEY_EXAMPLE`, any `*_EXAMPLE` with a vendor word).

## What
- Rename to role-based names, e.g. `RECEPTIONIST_MESSAGING_APP_SECRET`, `RECEPTIONIST_MESSAGING_VERIFY_TOKEN`,
  `MESSAGING_NOT_CONFIGURED`; calendar/messaging example env names like `RECEPTIONIST_CALENDAR_API_KEY`,
  `RECEPTIONIST_MESSAGING_ACCESS_TOKEN`. Old names are not read (breaking, like spec 011).
- Provider identifiers stay where they ARE the choice (YAML `provider: calcom`, registry keys) and webhook route paths that
  receive a specific vendor's format may keep the vendor path segment.
- A repo-wide test scans app/core/config.py, config/, .env.example, deploy config and docs/operations for env-var
  names containing vendor words and fails (allowlist only provider identifiers and vendor-format route paths).
- Update docs/operations "Variables de entorno" + "Cambios incompatibles", docs/adr/0003, README.
- Merged tests asserting old names: authorized change of the name string only (IDs kept), listed in PR body.

## Tasks

# 012 — Vendor-neutral configuration names: tasks

Source: `00-informal.md`. Breaking rename, same model as spec 011: old names are not read, no alias, no fallback.
Behavior (status codes, validation, signature checks, defaults) is unchanged — only names change.

## Rename table (exact)

| # | Kind | Old | New | Where |
|---|---|---|---|---|
| R1 | Settings field | `meta_verify_token` | `messaging_verify_token` | `app/core/config.py`, `app/api/routers/meta_webhooks.py`, `scripts/deploy_secrets.py`, `tests/support/whatsapp.py` |
| R2 | Settings field | `meta_app_secret` | `messaging_app_secret` | same as R1 |
| R3 | Platform env var | `RECEPTIONIST_META_VERIFY_TOKEN` | `RECEPTIONIST_MESSAGING_VERIFY_TOKEN` | derived from R1 via `env_prefix`; `.env.example`, `.kamal/secrets`, `config/tenants/example.yml`, docs |
| R4 | Platform env var | `RECEPTIONIST_META_APP_SECRET` | `RECEPTIONIST_MESSAGING_APP_SECRET` | derived from R2; same files as R3 |
| R5 | API error code | `META_NOT_CONFIGURED` | `MESSAGING_NOT_CONFIGURED` | `app/api/routers/meta_webhooks.py` (both raises), docs |
| R6 | Error message | `meta verify token is not configured` / `meta app secret is not configured` | `messaging verify token is not configured` / `messaging app secret is not configured` | `app/api/routers/meta_webhooks.py` |
| R7 | Example per-tenant env name | `CALCOM_API_KEY_EXAMPLE`, `CALENDLY_PAT_EXAMPLE` | `CALENDAR_API_KEY_EXAMPLE` | `config/tenants/example.yml` comments |
| R8 | Example per-tenant env name | `WHATSAPP_TOKEN_EXAMPLE` | `MESSAGING_ACCESS_TOKEN_EXAMPLE` | `config/tenants/example.yml` comment |
| R9 | Example per-tenant env name | `CALCOM_API_KEY_ACME` | `CALENDAR_API_KEY_ACME` | `docs/operations/puesta-en-marcha.md`, `docs/operations/datos-del-cliente.md` |
| R10 | Example per-tenant env name | `CALCOM_API_KEY_PELUQUERIA_LOLA` | `CALENDAR_API_KEY_PELUQUERIA_LOLA` | `docs/operations/datos-del-cliente.md` |
| R11 | Example per-tenant env name | `META_TOKEN_PELUQUERIA_LOLA` | `MESSAGING_ACCESS_TOKEN_PELUQUERIA_LOLA` | `docs/operations/datos-del-cliente.md` |

**Unchanged (explicitly kept):** YAML provider identifiers (`provider: calcom | calendly | meta_cloud | in_memory`),
adapter registry keys, class names (`CalcomCalendarGateway`, …), the route path `/v1/webhooks/meta` and module
`meta_webhooks.py`, header names (`x-hub-signature-256`, `X-Twilio-Signature`), the `whatsapp:` YAML block key and
`*_env` key names (`api_key_env`, `access_token_env`), the other error codes (`INVALID_VERIFY_TOKEN`, `INVALID_SIGNATURE`).

## Authorized merged-test changes (name strings only; test IDs/function names kept)

| File | Test / line | Change |
|---|---|---|
| `tests/acceptance/test_s009_ac_009_deploy_secrets.py` | `PLATFORM` list (lines 23–24) | R4, R3 strings |
| `tests/acceptance/test_s009_ac_009_deploy_secrets.py` | `test_s009_ac_009_27_canonical_settings_names_are_allowed` | fixture string R4 |
| `tests/acceptance/test_s007_ac_009_remove_tenant_secret.py` | `test_ac_009_04_example_documents_the_global_secret` | asserted string R4 |
| `tests/acceptance/test_s007_ac_001_webhook_signature.py` | `test_ac_001_05_unconfigured_secret_fails_closed` | `delenv` name R4 |
| `tests/acceptance/test_s007_ac_001_webhook_signature.py` | `test_ac_001_05b_secret_is_read_from_the_environment` | `setenv` name R4, attribute R2 |
| `tests/acceptance/test_s006_ac_001_schema.py` | key tuple (line 90) | string R4 |
| `tests/acceptance/test_s004_ac_002_calendar_schema.py` | `provider_data` `api_key_env` value | R9 string |
| `tests/support/whatsapp.py` | `Settings(...)` kwargs (lines 205–206) | R1, R2 kwargs |
| `tests/support/deploy.py` | `VENDOR_TOKENS` | add `calcom`, `calendly` (extends scan; no removals) |

Any other merged test needing a change is NOT authorized — stop and report. The PR body lists this table.

## Tasks

### Task 1 — Rename platform settings, env vars, and error code (R1–R6)
- `Settings` declares `messaging_verify_token: str | None = None` and `messaging_app_secret: str | None = None`; it declares no field whose name contains `meta`.
- `RECEPTIONIST_MESSAGING_VERIFY_TOKEN` / `RECEPTIONIST_MESSAGING_APP_SECRET` populate those fields; `RECEPTIONIST_META_*` populate nothing.
- `app/api/routers/meta_webhooks.py` raises `ApiError(503, "MESSAGING_NOT_CONFIGURED", ...)` at both former sites with the R6 messages; the string `META_NOT_CONFIGURED` appears nowhere under `app/`.
- Status codes and the 403/401 paths are unchanged.
- `scripts/deploy_secrets.py` platform list contains `messaging_app_secret`, `messaging_verify_token` and no `meta_*` entry.

### Task 2 — Rename in deploy/env artifacts and tenant example (R3, R4, R7, R8)
- `.env.example` and `.kamal/secrets` contain `RECEPTIONIST_MESSAGING_VERIFY_TOKEN` and `RECEPTIONIST_MESSAGING_APP_SECRET`, and no `RECEPTIONIST_META_` substring.
- `config/tenants/example.yml` contains `CALENDAR_API_KEY_EXAMPLE`, `MESSAGING_ACCESS_TOKEN_EXAMPLE`, `RECEPTIONIST_MESSAGING_VERIFY_TOKEN`, `RECEPTIONIST_MESSAGING_APP_SECRET`, and none of the R3/R4/R7/R8 old names.
- `config/tenants/example.yml` still loads and validates as before.

### Task 3 — Repo-wide vendor-name scan test
- New test scans `app/core/config.py`, every file under `config/` (incl. `deploy.yml`, `tenants/*.yml`), `.env.example`, `.kamal/secrets`, `docs/operations/*.md` with `vendor_violations` from `tests/support/deploy.py`.
- `VENDOR_TOKENS` additionally contains `calcom` and `calendly`.
- The scan returns `[]` on the repo. Lowercase provider identifiers and route paths are not env-var-shaped (`IDENTIFIER` regex is uppercase), so they are not flagged; no extra allowlist entries are added beyond the existing canonical-settings / `GITHUB_` / `RUNNER_` rule.
- A fixture containing `CALCOM_API_KEY_X` is reported as a violation.

### Task 4 — Documentation (R3–R5, R9–R11)
- `docs/operations/puesta-en-marcha.md` "Variables de entorno" lists `RECEPTIONIST_MESSAGING_VERIFY_TOKEN` and `RECEPTIONIST_MESSAGING_APP_SECRET` with "Si falta" `503 MESSAGING_NOT_CONFIGURED`.
- "Cambios incompatibles" gains spec-012 rows: messaging verify token var renamed, messaging app secret var renamed, error code now `MESSAGING_NOT_CONFIGURED`, example per-tenant names now role-based — each with operator action. Rows name the old vendor variable only descriptively (as spec 011 did), so the scan stays green; the existing 007 row names the new variable.
- `docs/operations/datos-del-cliente.md` uses R9–R11 new names.
- `docs/adr/0003*` and `README.md` contain no R3/R4/R5 old names; if they document platform env vars, they use the new names.
- No file outside `docs/changes/` and `docs/research/` contains `RECEPTIONIST_META_` or `META_NOT_CONFIGURED`.

## Out of scope (follow-up candidates)
- Python constants `TWILIO_SAMPLE_RATE` (`app/adapters/voice/selfhosted/`), `META_PREFIX` (`app/core/webhook_signatures.py`) — code constants describing a vendor wire format, not configuration.
- Test fixture constants `CALCOM_*`, `TWILIO_TOKEN`, `TENANT_TWILIO_TOKEN` in `tests/support/` — test data, not config.
- `whatsapp:` YAML block key and `meta_webhooks.py` module name — schema/route rename would exceed "names of env vars / error codes".

## Decisions (recorded, human pre-approved "ok to all")
- Per-tenant example names use no `RECEPTIONIST_` prefix (`CALENDAR_API_KEY_<TENANT>`), because `RECEPTIONIST_*` is the platform `Settings` namespace and the scan allowlists exactly those; the informal `RECEPTIONIST_CALENDAR_API_KEY` was an "e.g.".
- Calcom and Calendly examples share `CALENDAR_API_KEY_EXAMPLE` (blocks are alternatives).

## Open questions
None.

## Acceptance scenarios

## AC-012-01 — Messaging app secret read from the new env var
## AC-012-02 — Messaging verify token read from the new env var
## AC-012-03 — Old names are not read
## AC-012-04 — Unconfigured app secret answers 503 MESSAGING_NOT_CONFIGURED
## AC-012-05 — Unconfigured verify token answers 503 MESSAGING_NOT_CONFIGURED
## AC-012-06 — Old error code is gone from app code
## AC-012-07 — Deploy secrets list uses the new fields
## AC-012-08 — .env.example and .kamal/secrets use new names
## AC-012-09 — Tenant example uses role-based example names
## AC-012-10 — Provider identifiers kept
## AC-012-11 — Repo configuration and ops docs are vendor-neutral
## AC-012-12 — Calendar vendor words are detected
## AC-012-13 — Lowercase provider identifiers and route paths are not flagged
## AC-012-14 — Env var reference lists new names
## AC-012-15 — Breaking changes record spec 012
## AC-012-16 — Client data guide uses role-based example names
## AC-012-17 — Old names absent repo-wide outside history

## Verification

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

## Post-PR CI check — round 2 (phase 2, attempt 2 of max 3)

PR: https://github.com/RexiAI/recepcionista-ai/pull/22 — head 72a0c7fe56c466a14e62a549f3e6971038494716 (fix: `submodules: true` in test-job checkouts)

### Evidence: post-PR CI checks

command: gh pr checks 22 --repo RexiAI/recepcionista-ai --watch ; gh pr checks 22 --repo RexiAI/recepcionista-ai --json name,state,bucket,workflow
exit: 0
at: 2026-11-27T22:42:54Z

| Workflow | Check | Bucket |
|---|---|---|
| CI | Lint & Format | pass |
| CI | Typecheck | pass |
| CI | Security Scan | pass |
| CI | Unit Tests | pass |
| CI | Integration Tests | pass |
| CI | Contract Tests | pass |
| CI | Build & Release | skipping (`if: push && default branch`, ci-python.yml:194) |
| CI | Docker Build & Push | skipping (`if: push && default branch`, ci-python.yml:220) |
| Security scans | security / CodeQL SAST | pass |
| Security scans | security / Trivy Filesystem Scan | pass |
| Deploy | Build image | pass |
| Deploy | Deploy with Kamal | skipping (`if: push && default branch`, deploy.yml:60 — no real deploy on PR) |

command: gh run list --repo RexiAI/recepcionista-ai --commit 72a0c7fe56c466a14e62a549f3e6971038494716 --json databaseId,workflowName,status,conclusion,event,headSha
exit: 0

CI 46077434617 completed/success; Security scans 46077434873 completed/success; Deploy 46077434438 completed/success — all event pull_request, headSha 72a0c7f…. No zero-job / startup_failure runs. Failing check IDs: none.

Unit Tests log excerpt (gh run view 46077434617 --log):

    Submodule '.standards' (git@github.com:RexiAI/my-engineering-standards.git) registered for path '.standards'
    Submodule path '.standards': checked out '4c9d3500a8578480d49f06b246a6ad86f9b03957'
    970 passed, 5 deselected in 405.10s (0:06:45)

No FAILED/ERROR lines and no skipped count in the summary, so test_s009_ac_001_04 and test_s009_ac_002_04 (the round-1 failures) ran and passed. The log runs pytest with -q, so per-test names are not printed. The count is 970 here vs 969 locally because CI tests the PR merge ref 441346c (head merged with main), not the head alone.

**Round 2 verdict: PASS** — every check terminal; all non-skipped checks pass. Skips are push-only jobs.

## Quality gates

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

## 40-deploy.md

# 40-deploy — Deploy verification (stage 5c)

PR: https://github.com/RexiAI/recepcionista-ai/pull/22 (phase-2 CI PASS, round 2)

## Classification
command: ls vercel.json package.json .vercel
exit: 2
at: 2026-11-27T22:43:09Z
raw: no such file or directory (all three). Python/FastAPI backend (pyproject.toml, Dockerfile); no Vercel project linked.

- Deploy URL: n/a
- Build status: skip
- Health check status: skip
- E2E verdict: skip
- Timestamp: 2026-11-27T22:43:09Z
- Phase-3 attempts: 0
- Note: Kamal/VPS lane has no secrets configured; nothing to verify there.

Verdict: SKIPPED — Non-frontend repo — deploy verification not applicable

## 45-decisions.md

Condition: Pipeline mode for /tmp/opencode/ra-012/specs/012-vendor-neutral-names
Options: lite, full
Chosen: full
Why: classifier: 28 named path(s) include '.kamal/secrets', outside docs/, specs/, *.md and scripts/
Reversibility: append a new entry with an explicit lite or full token
At: 2026-11-27T21:46:29Z

