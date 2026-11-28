Condition: Pipeline mode for /home/dbueno/projects/recepcionista-ai-014/specs/014-booksy-booking-link
Options: lite, full
Chosen: full
Why: classifier: 20 named path(s) include 'app/', outside docs/, specs/, *.md and scripts/
Reversibility: append a new entry with an explicit lite or full token
At: 2026-11-28T12:25:49Z

Condition: whether spec 014 gets real-provider sandbox E2E coverage
Options: skip E2E coverage, full suite and acceptance tests only; add a sandbox E2E test for the inbound booking-link flow (AC-014-14) only; add sandbox E2E for both the inbound flow and the missed-call link follow-up
Chosen: human approved adding a sandbox E2E test, `tests/e2e/test_s014_booking_link.py`, covering AC-014-14 (the `Cita` reply carries `E2E_BOOKING_URL` and the calendar is never called); the missed-call link template stays uncovered until Meta approves it
Why: the inbound flow already runs through the real Meta gateway on every other spec 014 path, so the sandbox lane is the only place the configured URL is observed end to end; the follow-up template cannot be exercised until the operator's re-approved template exists (Task 4, open question 1), and a test that cannot run would be dead weight
Reversibility: revert the test commit and delete this entry; the missed-call half is added as a new test once the template is approved, no other decision changes
At: 2026-11-28T15:55:04Z

