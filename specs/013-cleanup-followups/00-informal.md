# 013 — Cleanup follow-ups from specs 003–012

Small, behavior-preserving cleanups recorded as follow-ups in earlier specs
(see docs/changes/003…012 "follow-ups").

1. **Type-check the tests in CI.** `uv run mypy app tests` reports 20 errors
   (6 pre-existing on main before spec 008, 14 added by spec 008 in
   tests/e2e and test_s008 files). Fix all of them without changing any test
   assertion, then make the CI Typecheck job check `tests/` too so they
   cannot come back.
2. **Vendor-named code constants.** `TWILIO_SAMPLE_RATE` in
   app/adapters/voice/selfhosted/media_pipeline.py (and its import in
   media_session.py) and `META_PREFIX` in app/core/webhook_signatures.py
   should get role-based names (e.g. telephony sample rate, signature
   prefix). Test stub constants named after vendors (CALCOM_*, TWILIO_TOKEN
   in tests/support) likewise. Provider identifiers (`provider: calcom`),
   class/module names of the concrete adapters, and vendor webhook paths
   stay as they are (spec 012 rule).
3. **Sanitize logged phone_number_id.** app/api/routers/meta_webhooks.py:78
   logs an unknown `phone_number_id` taken from an untrusted (but
   signature-verified) payload verbatim. Log it safely: strip control
   characters / newlines (log injection) and cap length.
4. **Ruff target-version.** pyproject.toml has `target-version = "py310"`
   but the floor is Python 3.11 (ADR 0002). Raise it to py311 and fix any
   new findings.
5. **Small test-quality items** from earlier reviews:
   - AC-003-07: assert the admin session cookie is actually removed
     (Set-Cookie with expiry / Max-Age=0), not just the redirect.
   - CSRF property test: add a non-ASCII `@example`.
   - Rename tests `test_s010_ac_001_03*` and `test_s010_ac_004_03*` if
     their names don't match their scenario (keep scenario IDs).

Any change to a merged test assertion must be listed in the PR body; the
human authorized name-only and type-annotation-only test edits, and the
AC-003-07 strengthening (stricter, not looser). Anything else: stop and ask.
