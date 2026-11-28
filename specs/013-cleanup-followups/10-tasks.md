# 013 — Cleanup follow-ups: tasks

Verification against code (2026-11-28, worktree `/tmp/opencode/ra-013`): every
item in `00-informal.md` is still open; none dropped.
- `uv run mypy app tests` → `Found 20 errors in 10 files`.
- CI `.github/workflows/ci-python.yml` runs `uv run mypy --strict app` (no `tests`).
- `TWILIO_SAMPLE_RATE`, `META_PREFIX` present; vendor-named stubs in `tests/support`.
- `meta_webhooks.py` logs `phone_number_id` verbatim.
- `pyproject.toml` `target-version = "py310"`; py311 adds 62 findings (48 UP017, 13 UP042, 1 I001).
- `test_s005_ac_003_07_logout` asserts only redirect; CSRF property tests have no `@example`.
- spec 010 defines no AC-001-03 / AC-004-03 scenario (only -01/-02), yet tests
  `test_s010_ac_001_03_*` and `test_s010_ac_004_03_*` exist.

All tasks are behavior-preserving except Task 3 (log output) by design.

## Task 1 — Type-check tests, gate in CI
- `uv run mypy --strict app tests` exits 0.
- No `assert` statement in any test file changes; edits in test files are limited to type annotations, `cast`, `typing` imports, removal of unused `# type: ignore`, explicit re-export/import fixes, and `assert x is not None` narrowing guards **only where they do not replace an existing assertion** (narrowing added before an existing `in` check).
- CI Typecheck step runs `uv run mypy --strict app tests`.
- `pyproject.toml` / mypy config thresholds not loosened (no new global `ignore_errors`, no `disable_error_code`).

## Task 2 — Role-based names for vendor-named constants
- `TWILIO_SAMPLE_RATE` renamed `TELEPHONY_SAMPLE_RATE` (value 8000) in `media_pipeline.py` and its import/uses in `media_session.py`.
- `META_PREFIX` renamed `SIGNATURE_PREFIX` (value `"sha256="`) in `webhook_signatures.py`.
- Test stub constants in `tests/support/` renamed: `TWILIO_TOKEN`→`TELEPHONY_TOKEN`, `TENANT_TWILIO_TOKEN`→`TENANT_TELEPHONY_TOKEN`, `CALCOM_EVENT_TYPE`→`CALENDAR_EVENT_TYPE`, `CALCOM_SLOTS_OK`→`CALENDAR_SLOTS_OK`, `CALCOM_BOOKING_OK`→`CALENDAR_BOOKING_OK`; all importers updated. Values unchanged.
- `grep -rnE "TWILIO_SAMPLE_RATE|META_PREFIX|\bTWILIO_TOKEN|CALCOM_(EVENT_TYPE|SLOTS_OK|BOOKING_OK)" app tests` → no matches.
- Out of scope (unchanged): provider ids (`calcom`), concrete adapter class/module names, vendor webhook paths, and `tests/e2e/harness.py`/`providers.py` constants (`CALCOM_BASE`, `CALCOM_*_VERSION`, `CALCOM_EVENT`) which address the real vendor API/env var, not stubs.

## Task 3 — Sanitize logged phone_number_id
- A pure function (e.g. `safe_log_value(value: str, limit: int = 64) -> str`) in `app/core` replaces every character with Unicode category `Cc` (includes `\r`, `\n`, `\t`, `\x1b`) with `?` and truncates to at most 64 characters, appending `…` when truncated (total ≤ 65).
- `meta_webhooks.py` unknown-id warning logs `safe_log_value(ident)` instead of `ident`.
- Known-id routing unchanged.

## Task 4 — Ruff target py311
- `pyproject.toml` `target-version = "py311"`.
- `uv run ruff check .` and `uv run ruff format --check .` exit 0.
- UP017 (`timezone.utc`→`UTC`) and I001 fixed in code.
- UP042 (`(str, Enum)`→`StrEnum`) is **not** auto-converted: `StrEnum` changes `str()`/`format()` of members (behavior change). It is added to ruff `ignore` with a comment citing this spec. (Specifier default, reversible; human may override at gate.)

## Task 5 — Test-quality items
- `test_s005_ac_003_07_logout` additionally asserts the logout response `set-cookie` header names the admin session cookie and expires it (`Max-Age=0` or an `expires=` date in the past). Existing assertions kept.
- `test_s005_csrf_rejects_any_value_other_than_the_issued_token` gains a `@example` with a non-ASCII value (e.g. `"tökén-ñ"`), and `test_s005_csrf_rejects_a_single_character_change` gains `@example(index=0, char="é")`. Assertions unchanged.
- Renames (body unchanged): `test_s010_ac_001_03_slow_ttft_documents_the_groq_option` → `test_s010_slow_ttft_documents_the_groq_option`; `test_s010_ac_004_03_no_provider_branching_in_selection` → `test_s010_no_provider_branching_in_selection`. (Spec 010 has no -03 scenarios; real scenario IDs AC-001-01/02, AC-004-01/02 stay traced by their existing tests.)

## Authorized changes to merged tests (must be listed in PR body)
| Test | Change | Authorization |
|---|---|---|
| tests flagged by mypy (Task 1: test_s008_workflow, test_s008_repo_hygiene, support/admin.py, test_s007_ac_008_web_inbox, test_s005_ac_005_save, selfhosted/test_s010_session_unit, property/test_s008_e2e_properties, test_s008_e2e_harness, e2e/conftest, e2e/test_s008_calendar) | annotation/type-only | name/annotation-only |
| importers of renamed `tests/support` constants (Task 2) | identifier rename only | name-only |
| `test_s010_ac_001_03_*`, `test_s010_ac_004_03_*` | function rename | name-only |
| `test_s005_ac_003_07_logout` | added cookie-expiry assertion | stricter (authorized) |
| CSRF property tests | added `@example` inputs | stricter (adds cases) |
Any other merged-test change: stop and ask.

## Open questions
None blocking. Task 4 UP042 handling is a specifier default — confirm at gate.
