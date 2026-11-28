# 013 — Decisions

## D1
Condition: AC-013-06 literal grep `CALCOM_(EVENT_TYPE|SLOTS_OK|BOOKING_OK)` also matches the env var name `E2E_CALCOM_EVENT_TYPE_ID` (tests/e2e/harness.py, test_s008_wiki.py, test_s008_workflow.py, test_s008_e2e_harness.py).
Options: rename the env var (breaks spec 008 test-only name and its asserting tests) / treat the grep as word-boundary anchored.
Chosen: word-boundary regex (`\bCALCOM_...`); `E2E_CALCOM_EVENT_TYPE_ID` stays.
Why: it is a spec 008 test-only env var name, out of scope per Task 2; tests assert its literal name.
Reversibility: easy (a later rename spec).
At: 2026-11-28T00:00:00Z

## D2
Condition: ruff UP017 (`timezone.utc` → `UTC`, Task 4) rewrote 4 existing `assert` lines, overlapping Task 1's "no assert modified" rule.
Options: revert and suppress UP017 for those lines / accept the autofix.
Chosen: accept as Task-4-authorized, behavior-equivalent (`UTC is timezone.utc`).
Why: Task 4 requires UP017 fixed in code.
Reversibility: easy.
At: 2026-11-28T00:00:00Z
Lines (for PR body):
- tests/acceptance/test_s010_ac_007_minute_usage.py:62
- tests/property/test_s010_selfhosted_properties.py:89
- tests/unit/domain/test_timestamps.py:14
- tests/unit/selfhosted/test_s010_booking_tools_unit.py:85

## D3
Condition: mypy --strict flags `data.get("on", data.get(True))` in tests/unit/test_s008_workflow.py:35 (call-overload); no type-only rewrite avoids it.
Options: restructure the lookup (changes test logic) / add a targeted ignore.
Chosen: `triggers: Any = ...  # type: ignore[call-overload]` (type-only; assertions untouched).
Why: Task 1 allows annotation/type-only edits; no global mypy relaxation.
Reversibility: easy.
At: 2026-11-28T00:00:00Z

## D4
Condition: ruff target py311 (Task 4) autofixed UP017 on non-assert lines (74 changed lines `timezone.utc` → `UTC` across app/ and tests/, incl. import lines) plus one I001 import reorder.
Options: suppress / accept autofix.
Chosen: accept; no runtime effect (`UTC is timezone.utc`; import order only).
Why: Task 4 requires UP017 and I001 fixed in code.
Reversibility: easy.
At: 2026-11-28T00:00:00Z
