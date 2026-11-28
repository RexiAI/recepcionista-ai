# 016-abandoned-turn-booking-cancel

> Spec pipeline archive. Original source: `specs/016-abandoned-turn-booking-cancel/` (deleted by this script).
> Archived: 2026-11-28

## Original ask

# 016 — Cancel the booking of an abandoned voice turn

Spec 015 left a known limitation: when the caller interrupts (barge-in) a
voice turn that has already executed `book_slot`, the booking stays made in
the tenant's calendar although the caller never heard the confirmation. The
history keeps the tool exchange, but nothing undoes the calendar event, so
the caller may book again (double booking) or end up with a booking they
don't know about.

Wanted:

- A calendar port operation to cancel a booking by its provider reference,
  implemented for every calendar provider in the registry (Cal.com, Calendly,
  in-memory, staff calendar). Use each provider's documented cancel API
  (cite the docs); Calendly cancels via its scheduled-event cancellation
  endpoint. Swapping provider stays a YAML change only.
- When a voice turn is abandoned after a successful `book_slot` whose
  confirmation was never spoken, the booking is cancelled, and the history
  records that it was cancelled, so the next turn knows the slot is free
  again and can offer/book it.
- A booking whose confirmation was (even partially) spoken is NOT cancelled.
  If it's ambiguous, the conservative choice is: keep it and let the model
  confirm on the next turn — the specifier must pick and justify.
- A failed cancel is logged (without customer PII) and recorded in history
  so the model can tell the caller; the call never crashes.
- No new env vars unless needed; any new ones role-based.

Test with in-memory/fake calendars and recorded HTTP stubs; real providers
can't be exercised yet (no sandbox credentials) — add e2e tests that skip
naming the missing vars, consistent with spec 008.

## Tasks

# 016 — Cancel the booking of an abandoned voice turn: tasks

Source: `00-informal.md`. Builds on spec 015 (turn lifecycle, barge-in, `abandon_turn`)
and spec 004 (calendar providers, resilient HTTP client).
Stack: Python / FastAPI, pydantic v2. Tests are ordinary pytest tests, named
`test_s016_ac_016_<n>_<slug>`; scenarios live in `20-acceptance/`, IDs `AC-016-01` .. `AC-016-40`.

## Context to read before Task 1

- `app/domain/ports.py:39-46` — `CalendarGateway` (`list_free_slots`, `book`).
- `app/domain/errors.py:15-22` — `CalendarErrorKind`.
- `app/adapters/calendar/in_memory.py:21-83` — `book` stores `booked`, `descriptions` and a `BusyPeriod`.
- `app/adapters/calendar/staff_calendar.py:45-129` — shared provider behaviour (`_send`, `_unparsable`).
- `app/adapters/calendar/calcom.py:16-69`, `app/adapters/calendar/calendly.py:16-81` — provider calls.
- `app/adapters/calendar/http_client.py` — the shared resilient client (5 s timeout, 3 attempts).
- `app/services/booking_tools.py:72-161` — `BookingTools`, `_booked`, `CallBooking`.
- `app/services/voice_session.py:103-113` — `commit_turn` / `abandon_turn`; `_result()` at 135-139.
- `app/adapters/voice/selfhosted/flow.py:80-84` — `was_cancelled`.
- `app/adapters/voice/selfhosted/processors.py:169-197` — `_run_turn` / `_settle` / `_release` / `_say`.
- `app/core/tenant_factories.py:134-145` — `default_factories()` (in_memory, calcom, calendly).
- `tests/support/whatsapp.py:89-109` — `FakeCalendar`; `tests/support/calendar_stubs.py` — recorded fixtures.
- `tests/e2e/test_s008_calendar.py:66-128` + `tests/e2e/providers.py` — provider e2e shape and cleanup.

Vendor documentation used (cited in code and in the docs task):

- Cal.com cancel: <https://cal.com/docs/api-reference/v2/bookings/cancel-a-booking>
  — `POST /v2/bookings/{bookingUid}/cancel`, header `cal-api-version: 2026-02-25`,
  optional body `{"cancellationReason": "..."}`, `200` on success.
- Calendly cancel: <https://developer.calendly.com/api-docs/calendly-api/scheduled-events/create-scheduled-event-cancellation>
  — `POST /scheduled_events/{uuid}/cancellation`, body `{"reason": "..."}`, `201` on success.
- Calendly invitee reference: <https://developer.calendly.com/api-docs/calendly-api/scheduled-events/create-event-invitee>
  — the `Invitee` object carries a required `event` field, "a reference to the event".

## Resolved readings

Recorded so the Coder does not re-decide them and the human can overrule one in review.
No `BLOCKED` line: none of these is a missing requirement.

1. **Spoken vs unspoken — the line is the commit boundary, and only an abandoned turn
   cancels.** `CallSession.abandon_turn` is the only place a booking is cancelled. A turn
   cancelled while generating (its reply was never committed and never handed to TTS) has
   its successful `book_slot` cancelled. A turn that reached `commit_turn` keeps its booking,
   whether the reply was fully spoken, partially spoken (barge-in mid-sentence) or not yet
   audible (committed, no TTS audio yet).

   Justification: the conversation history is the only record of what the caller was told. A
   committed turn is exactly one whose reply is in that record; dropping the booking after the
   fact would make the record lie and would delete an appointment the caller may have heard and
   will attend. Keeping an unheard booking is recoverable on the next turn — the annotated tool
   result tells the model the slot is booked and it can confirm it with the caller — while a
   wrongly cancelled appointment is not recoverable by the system. The informal spec names this
   direction the conservative one. The committed-but-not-yet-audible window is genuinely
   ambiguous (audio is confirmed asynchronously by the TTS service, after `commit_turn`), so it
   falls on the keep side; making it cancellable would mean cancelling after committing, i.e.
   rewriting a committed reply out of history.

2. **A call that ends mid-turn keeps the booking.** `CallProcessor.cleanup()` hard-cancels the
   in-flight turn (`_discard`) and does not call `abandon_turn`; that stays as it is, and no
   cancellation runs at call end. A caller who hangs up right after asking to book most likely
   wants the booking, and there is no next turn in which the freed slot could be re-offered, so
   cancelling would only delete a real appointment. Out of scope, with a scenario pinning it.

3. **Calendly cancels through the scheduled-event endpoint, resolved from the reference.** `book`
   keeps returning the invitee URI (spec 004 AC-007-03 must not change). `cancel` accepts either a
   scheduled-event URI (posts directly) or any other `https://api.calendly.com` reference (gets
   it, reads the documented `resource.event`, posts the cancellation). No other scheme or host is
   ever requested. The alternative — deriving the event UUID from the invitee path — is an
   inference about URI shape, while `Invitee.event` is a documented required field.

4. **A failed cancel does not change the caller-facing booking state.** The provider still holds
   the booking, so `CallBooking`/`CallResult` stay `BOOKED`; only the history annotation says the
   cancellation failed, which is what lets the model tell the caller on the next turn.

5. **Cancellation runs off the event loop, before the next turn.** `_settle` runs `abandon_turn`
   in a worker thread and only then releases the turn, so the frame loop keeps processing audio
   while a provider cancel is in flight, and a transcript that arrives meanwhile waits for the
   turn task — the next prompt always contains the annotated result. No prompt text changes.

## Task 1 — Calendar port: `cancel(booking_ref)` and its error kinds

Files: `app/domain/ports.py`, `app/domain/errors.py`.
Scenarios: `20-acceptance/AC-016-port.md` (`AC-016-01` .. `AC-016-03`).

- `app/domain/ports.py` declares `CalendarCancelResult = Ok[None] | Err[CalendarError]` beside
  the other result aliases.
- `CalendarGateway` gains exactly
  `def cancel(self, booking_ref: str) -> CalendarCancelResult: ...`
  documented as "cancel the booking whose reference `book` returned; an expected failure is a
  value, never an exception".
- `CalendarErrorKind` gains `CANCEL_FAILED = "CANCEL_FAILED"` and
  `UNKNOWN_BOOKING = "UNKNOWN_BOOKING"`. No existing member changes.
- Every gateway `default_factories()` can build implements `cancel`:
  `InMemoryCalendarGateway` and the shared `StaffCalendarGateway` (therefore both hosted
  providers). The registration set is unchanged — no new provider, no factory edit.
- An empty or whitespace-only `booking_ref` returns `Err(CalendarError(UNKNOWN_BOOKING, ...))`
  with no provider call. The check lives in each implementation before any I/O (in-memory:
  before the dict lookup; staff base: before `_cancel`).
- `BookingService` is not edited: it only uses `list_free_slots` and `book`.

## Task 2 — In-memory calendar: cancelling frees the slot

Files: `app/adapters/calendar/in_memory.py`.
Scenarios: `20-acceptance/AC-016-in-memory-cancel.md` (`AC-016-04` .. `AC-016-07`).

- `InMemoryCalendarGateway.cancel(booking_ref)`:
  - known reference ⇒ remove it from `booked`, remove its `descriptions` entry, remove the
    `BusyPeriod` equal to the booked slot, return `Ok(None)`.
  - unknown reference ⇒ `Err(CalendarError(UNKNOWN_BOOKING, ...))`, no state change.
  - never raises.
- After a successful cancel the slot is offered by `list_free_slots` again and `book` on it
  succeeds.
- Event ids are never reused: a monotonic counter replaces `len(self.booked) + 1`. With no
  cancels the ids are unchanged (`gcal-event-1`, `gcal-event-2`, ...); after a cancel the next
  booking gets a fresh id.
- New additive constructor kwarg `cancel_failure: CalendarError | None = None` (same shape as
  `book_failure`): when set, `cancel` returns `Err(cancel_failure)` and leaves `booked`,
  `descriptions` and the busy periods untouched.
- No new public attribute is required beyond the existing `booked` / `descriptions`.

## Task 3 — Staff-calendar shared cancel + Cal.com adapter

Files: `app/adapters/calendar/staff_calendar.py`, `app/adapters/calendar/calcom.py`.
Scenarios: `20-acceptance/AC-016-calcom-cancel.md` (`AC-016-08` .. `AC-016-13`).

- `StaffCalendarGateway.cancel(booking_ref)` is concrete: blank ⇒ `Err(UNKNOWN_BOOKING)` with no
  request; otherwise `self._cancel(booking_ref)`.
- New abstract `_cancel(booking_ref: str) -> CalendarCancelResult` implemented by both providers.
- New shared `_cancel_send(url, *, headers, json) -> CalendarCancelResult`:
  - one logical request through `self._http.request` (retry/timeout stay the client's job);
  - `response.is_success` ⇒ `Ok(None)`;
  - `404` ⇒ `Err(UNKNOWN_BOOKING)`;
  - any other non-2xx ⇒ `Err(CANCEL_FAILED)`;
  - an `Err` from the client (exhausted retries / transport error) ⇒ `Err(CANCEL_FAILED)`;
  - exactly one `log.warning` per failed cancel naming the tenant id, the upstream status
    (`none` when there was no response) and the error kind. It never logs `response.text`,
    the booking reference, or any caller name/phone/email. (The shared `ResilientHttpClient`
    keeps its pre-existing URL log; that is out of scope.)
  - never raises.
- `CalcomCalendarGateway._cancel(ref)`:
  - `POST https://api.cal.com/v2/bookings/{quote(ref, safe="")}/cancel`;
  - headers `Authorization: Bearer <api key>` (existing `_headers()`) plus
    `cal-api-version: 2026-02-25` from a new module constant `CANCEL_VERSION`;
  - body `{"cancellationReason": CANCELLATION_REASON}`, a new module constant with no caller
    data (no `+`, no `@`, no phone digits);
  - the quoted reference stays inside the `/v2/bookings/<ref>/cancel` path (no query, no extra
    segments);
  - module docstring cites <https://cal.com/docs/api-reference/v2/bookings/cancel-a-booking>.
- `book` and `list_free_slots` are untouched.

## Task 4 — Calendly adapter: cancel by scheduled-event reference

Files: `app/adapters/calendar/calendly.py`.
Scenarios: `20-acceptance/AC-016-calendly-cancel.md` (`AC-016-14` .. `AC-016-21`).

- `CalendlyCalendarGateway._cancel(ref)` resolves the scheduled event from the reference:
  - `ref` is exactly `https://api.calendly.com/scheduled_events/<uuid>` (no further path
    segment) ⇒ use it;
  - `ref` has scheme `https`, host `api.calendly.com` and any other path ⇒ `GET ref`; on
    success read `resource.event`; if it is itself a scheduled-event URI on
    `https://api.calendly.com`, use it, otherwise `Err(UNKNOWN_BOOKING)` with no cancellation
    request;
  - anything else (other scheme, other host, relative path, empty path) ⇒
    `Err(UNKNOWN_BOOKING)` with zero requests;
  - a `GET` that fails with 404 ⇒ `Err(UNKNOWN_BOOKING)`; any other `GET` failure ⇒
    `Err(CANCEL_FAILED)`; an unparsable `GET` body ⇒ `Err(CANCEL_FAILED)`.
- The cancellation is `_cancel_send(f"{event_uri}/cancellation", headers=self._headers(),
  json={"reason": CANCELLATION_REASON})` — `201` ⇒ `Ok(None)`.
- `CANCELLATION_REASON` is a module constant with no caller data; neither the URL nor either
  body contains the caller phone, its digits, or the synthetic email.
- `book` still returns `Ok(<invitee uri>)` from `resource.uri` — spec 004 AC-007-03 is unchanged.
- Module docstring cites both Calendly URLs.

## Task 5 — `BookingTools.cancel_unconfirmed`: cancel and annotate the turn's history

Files: `app/services/booking_tools.py`.
Scenarios: `20-acceptance/AC-016-turn-cancellation.md` (`AC-016-22` .. `AC-016-29`).

- New method
  `cancel_unconfirmed(self, history: Sequence[Mapping[str, Any]]) -> tuple[dict[str, Any], ...]`
  returning the same messages in order, with booking results replaced by annotated copies.
- A *booking result* is a message with `role == "tool"` whose `content` parses as a JSON object
  with a non-empty string `event_id` — and whose object has no `cancelled` key. Anything else
  (including a `find_slots` result carrying `slots`, malformed JSON, non-object JSON) is not a
  booking result and is returned unchanged, never raising.
- For each booking result:
  - call `self._calendar.cancel(event_id)` inside a `try/except Exception`; an exception is
    logged and treated as `Err(CalendarError(CANCEL_FAILED, ...))`;
  - `Ok` ⇒ content `{"event_id": ..., "slot_id": ..., "cancelled": true}`;
    `self._booked.pop(slot_id, None)`; `self.booking = None` when
    `self.booking.event_id == event_id`;
  - `Err` ⇒ content `{"event_id": ..., "slot_id": ..., "cancelled": false,
    "error": error.kind.value}`; `_booked` and `self.booking` are untouched, so the booking
    still stands and a repeated `book_slot` for that slot returns the cached success.
- New dicts are built for annotated messages; the input dicts are not mutated.
- One `log.warning("booking cancel failed: tenant=%s kind=%s", tenant_id, kind)` per failed
  cancel; no caller name, phone, email, or booking reference in that record.
- Removing the `_booked` entry on success is what lets the next turn re-book the same `slot_id`
  (and call `calendar.book` again) instead of returning the stale success.
- `execute`, `_find_slots`, `_book_slot`, `_book` and `_details` keep their current behaviour.

## Task 6 — Abandonment wiring: `abandon_turn` and `_settle`

Files: `app/services/voice_session.py`, `app/adapters/voice/selfhosted/processors.py`.
Scenarios: `20-acceptance/AC-016-session-cancel.md` (`AC-016-30` .. `AC-016-37`).

- `CallSession.abandon_turn(turn, result)` appends
  `self._tools.cancel_unconfirmed(result.history)` instead of `result.history`. With no booking
  in the turn the appended messages are the same objects as before (spec 015 AC-015-02/03 hold).
- `CallProcessor._settle`, abandoned branch:
  `await asyncio.to_thread(self._session.abandon_turn, live.turn, result)` and only then
  `self._release(live)`. While the cancellation runs, `self._live` still points at the turn, so
  `_stop_in_flight` waits for the turn task before `begin_turn` snapshots the history. The
  committed branch keeps `_release(live)` before `_say(...)`.
- `CallSession._result()` needs no edit: a successful cancel clears `BookingTools.booking`, so a
  cancelled call reports `NOT_BOOKED`; a failed cancel leaves it `BOOKED` with the event id.
- `cleanup()` / `_discard` keep hard-cancelling without cancellation (resolved reading 2).
- `system_prompt` is unchanged; the model learns about the cancellation from the tool result.

## Task 7 — Documentation, provider citations, e2e

Files: `docs/research/calendar-provider-access.md`, `README.md`,
`tests/e2e/test_s016_cancel_booking.py`.
Scenarios: `20-acceptance/AC-016-docs-e2e.md` (`AC-016-38` .. `AC-016-40`).

- The research doc gains a `## Cancellation` subsection per provider naming the method, path,
  required header (Cal.com), body key, success status, and the doc URL quoted above.
- README's `## Calendar providers` section gains one bullet: a booking made by a voice turn
  whose confirmation was never spoken is cancelled through the provider's cancel endpoint; a
  failed cancel is logged and recorded in the conversation, never raised to the call; no new
  env var and no new YAML key is introduced.
- `tests/e2e/test_s016_cancel_booking.py` carries `pytestmark = pytest.mark.e2e` and two tests:
  one Cal.com (`require_env(CALENDAR_KEY, CALCOM_EVENT, RECIPIENT)`) and one Calendly
  (`require_env(CALENDAR_KEY_SECONDARY, CALENDLY_EVENT, RECIPIENT)`). Each books a free slot
  through the adapter, calls `cancel`, asserts `Ok(None)`, reads the provider back and sees the
  booking cancelled, and registers cleanup through the existing `cancel_quietly` helper.
  Without credentials both tests skip through `require_env`, naming every missing variable.
- The cancel path reads no environment variable; the only secret remains the value named by
  `calendar.api_key_env`, read once in `tenant_factories._api_key`.

## Merged tests

**No merged test changes.** No existing test asserts that a booking is kept after an abandoned
turn. In particular:

- `tests/acceptance/test_s015_ac_006_bargein_generation.py::test_s015_replaced_turn_keeps_its_tool_exchanges_for_the_next_prompt`
  uses `find_slots`, not `book_slot`; the tool result carries `slots`, not `event_id`, so Task 5
  leaves it unchanged (AC-016-24 pins this).
- Spec 015's `AC-015-02` / `AC-015-03` and their tests pass no booking; the appended history is
  unchanged.
- Spec 004's `AC-007-03` keeps asserting the invitee URI return value; Task 4 does not change
  `book`.
- Test-support files gain methods only: `tests/support/whatsapp.py::FakeCalendar` gains `cancel`
  (recorded refs plus an optional injected error) so the widened `CalendarGateway` protocol still
  type-checks; `tests/support/calendar_stubs.py` gains cancel fixtures. No assertion changes.
- `CallSession.abandon_turn` gains a calendar call; `tests/unit/selfhosted/test_s015_turn_lifecycle.py`
  and `tests/property/test_s015_turn_lifecycle_properties.py` pass `FakeCalendar`, whose new
  `cancel` returns `Ok(None)` only when asked, so their histories are unchanged.

## Acceptance criteria for the whole spec

- `uv run pytest` (default suite, `-m 'not e2e'`) is green.
- `uv run pytest -m e2e --collect-only tests/e2e/test_s016_cancel_booking.py` collects the two
  tests without errors; they skip without credentials.
- `.standards/scripts/check-scenario-traceability.sh --spec 016-abandoned-turn-booking-cancel`
  passes: every `AC-016-NN` appears in a test name.
- `scripts/check-code-principles.sh` reports no new FAIL; ruff `C90` (max complexity 6) stays
  clean; mypy stays clean without new `# type: ignore`.
- `git diff --stat` touches no `config/tenants/*.yml` file and adds no `*_env` key.

## Open questions

None blocking. Two notes for the human, neither changing a requirement:

1. Cal.com's cancel page requires `cal-api-version: 2026-02-25` while the create-booking call
   keeps `2024-08-13`; the spec follows each page rather than one shared version constant.
2. If a provider cancel is slow (up to the client's 3 attempts), the next turn's model request
   waits for it: ordering (the next prompt must know the slot is free) beats latency here. The
   frame loop itself stays free because the cancellation runs in a worker thread.

## Acceptance scenarios

`20-acceptance/` files and their IDs:

- `AC-016-port.md` — AC-016-01 .. AC-016-03 (Task 1)
- `AC-016-in-memory-cancel.md` — AC-016-04 .. AC-016-07 (Task 2)
- `AC-016-calcom-cancel.md` — AC-016-08 .. AC-016-13 (Task 3)
- `AC-016-calendly-cancel.md` — AC-016-14 .. AC-016-21 (Task 4)
- `AC-016-turn-cancellation.md` — AC-016-22 .. AC-016-29 (Task 5)
- `AC-016-session-cancel.md` — AC-016-30 .. AC-016-37 (Task 6)
- `AC-016-docs-e2e.md` — AC-016-38 .. AC-016-40 (Task 7)

## Acceptance scenarios

## AC-016-01 — Every registered calendar provider can cancel
## AC-016-02 — A blank reference is rejected before any provider call
## AC-016-03 — The cancel error kinds have stable codes
## AC-016-04 — Cancelling a booking frees its slot
## AC-016-05 — An unknown reference is a value, not an exception
## AC-016-06 — A cancelled slot can be booked again under a new reference
## AC-016-07 — A configured cancel failure keeps the booking
## AC-016-08 — A Cal.com booking is cancelled with the documented request
## AC-016-09 — The booking reference stays one path segment
## AC-016-10 — A missing booking is UNKNOWN_BOOKING and is not retried
## AC-016-11 — A rejected cancel is CANCEL_FAILED and is not retried
## AC-016-12 — An upstream failure is retried then CANCEL_FAILED
## AC-016-13 — A failed cancel logs no customer data and no upstream body
## AC-016-14 — A scheduled-event reference is cancelled directly
## AC-016-15 — An invitee reference resolves the scheduled event first
## AC-016-16 — An unknown invitee makes no cancellation request
## AC-016-17 — A reference off api.calendly.com is refused before any request
## AC-016-18 — A resolved event off api.calendly.com is refused
## AC-016-19 — The cancellation request carries no customer data
## AC-016-20 — An upstream cancellation failure is CANCEL_FAILED
## AC-016-21 — Booking still returns the invitee reference
## AC-016-22 — A successful cancel annotates the booking tool result
## AC-016-23 — A failed cancel is annotated and the booking stays
## AC-016-24 — A turn with no booking triggers no cancel
## AC-016-25 — A calendar that raises never escapes
## AC-016-26 — The failed-cancel log carries no customer data
## AC-016-27 — The released slot can be booked again
## AC-016-28 — The input history is not mutated
## AC-016-29 — An already-resolved booking is not cancelled twice
## AC-016-30 — An abandoned booking turn cancels and the next prompt sees it
## AC-016-31 — A committed booking is kept
## AC-016-32 — A later abandoned turn keeps an earlier booking
## AC-016-33 — A cancelled booking leaves the call unbooked
## AC-016-34 — A failed cancel leaves the call booked
## AC-016-35 — An interrupted confirmation is kept
## AC-016-36 — The cancellation is recorded before the next turn runs
## AC-016-37 — A call that ends mid-turn keeps the booking
## AC-016-38 — The provider record cites both cancel endpoints
## AC-016-39 — README states the unconfirmed-booking rule and no new config
## AC-016-40 — The e2e tests skip naming the missing variables

## Verification

# 016 — Abandoned voice-turn booking cancel: independent verification

Spec: `specs/016-abandoned-turn-booking-cancel/`
Worktree: `/tmp/opencode/ra-016`
Branch: `spec/016-abandoned-turn-booking-cancel`
Mode: full
Attempt: 1 — phase 1
Telemetry env: `SPEC_LOOP_COUNT=0 SPEC_PHASE1_RETRIES=0 SPEC_PHASE2_RETRIES=0`

## Gate summary

| Gate ID | Check | Result | Exit |
|---|---|---|---|
| `traceability` | scenario traceability (`--spec 016-abandoned-turn-booking-cancel`) | PASS — 40/40 traced, no dangling IDs | 0 |
| `test-suite` | full `uv run pytest` (default `-m 'not e2e'`) | PASS — 1117 passed, 1 skipped (pre-existing env guard, W1), 0 failed | 0 |
| `complexity` | ruff (`C90`, max 6) + ruff + mypy strict + bandit on the change | PASS — all clean | 0 |
| `design-principles` | `.standards/scripts/check-code-principles.sh -BaseRef origin/main` | PASS — 0 FAIL, 19 WARN (recorded, flagged W4) | 0 |
| `spot-check` | 2 random scenarios + 2 mandatory-check scenarios read and executed | PASS — assertions match Given/When/Then (one fixture-literal note, W2) | 0 |
| `unaccounted` | diff skim | no unaccounted production behaviour | — |

Verdict: **PASS** — every gate ran and produced no finding. Failing gate IDs: none.

## Mandatory checks requested by the orchestrator

### 1. All 40 AC-016-NN have a `test_s016_` test

command: `for n in $(seq -w 1 40); do grep -rq "test_s016_ac_016_${n}_" tests/ --include='*.py' || echo "MISSING $n"; done; grep -rho "test_s016_ac_016_[0-9][0-9]_" tests/ --include='*.py' | sort -u | wc -l`
exit: 0
output: `done` then `40` — no `MISSING` line; the traceability script independently reports all 40 traced.

### 2. `tests/` diff vs `origin/main`: no merged assertion changed

command: `git diff origin/main --stat -- tests/`
output:

```
 tests/support/media.py      | 14 +++++++++++++-
 tests/support/selfhosted.py |  9 +++++++--
 tests/support/whatsapp.py   | 12 ++++++++++--
 3 files changed, 30 insertions(+), 5 deletions(-)
```

Read hunk-by-hunk (`git diff origin/main -- tests/`): only additive support changes.
`FakeCalendar` gains `cancel()` (protocol widening) plus `cancel_error` / `cancels`
fields; `sh_app` and `media_app` gain an optional `calendar=` kwarg; `FakeStt` gains
`say_nowait()` for AC-016-36. No existing assertion line was removed or rewritten; no
merged test file other than those three support modules changed. The eight new
`tests/.../test_s016_*` files are untracked additions, not edits.

### 3. Security (SSRF, logs, path quoting)

- **Calendly refuses off-host references with zero requests.** `_hosted()` requires
  scheme exactly `https`, netloc exactly `api.calendly.com`, a non-blank path, and no
  query/fragment; `_scheduled_event()` requires `^/scheduled_events/[^/]+$`.
  AC-016-17 (`https://evil.example/...` → `UNKNOWN_BOOKING`, `recorder.requests == []`),
  AC-016-18 (resolved `resource.event` off-host refused, only the `GET` sent), and the
  parametrised unit test (`scheduled_events/EV1`, bare host, bare host + `/`) all pass,
  each asserting zero requests. Non-http(s) or relative refs are refused by the same
  guard. The resolved address is always on the pinned host (never a caller-supplied
  host), satisfying `docs/SECURITY.md §SSRF` for this outbound path.
- **Cancel logs carry no caller data and no upstream body.**
  `StaffCalendarGateway._cancel_failed` logs only
  `booking cancel failed: tenant=%s status=%s kind=%s`; `BookingTools._cancel_failed`
  logs only `booking cancel failed: tenant=%s kind=%s`. Neither logs `response.text`,
  the booking reference, name, phone or email. AC-016-13 (500 body containing `Marta`,
  `+34600111222`, `marta@example.com`) and AC-016-26 (name/phone/email/`evt-1`) assert
  the forbidden strings absent from `caplog.text`; the transport-error unit test asserts
  `status=none`. Pass.
  Caveat recorded: the shared `ResilientHttpClient` keeps its pre-existing URL log; the
  task explicitly carves that out, and the logged URL contains only the provider booking
  reference (the same value `book` already logged), never caller data.
- **Booking reference is quoted into the Cal.com path.** `CalcomCalendarGateway._cancel`
  uses `f"{BASE_URL}/bookings/{quote(booking_ref, safe='')}/cancel"`. AC-016-09 passes:
  `a/../b?x=1` becomes `a%2F..%2Fb%3Fx%3D1`, stays one segment, `/cancel` suffix, no
  query string.

### 4. Commit-boundary rule: a committed turn's booking is never cancelled

Tests read and executed: AC-016-31 (committed → `calendar.cancels == []`, saved
`BOOKED` with `evt-1`), AC-016-32 (earlier committed booking survives a later abandoned
turn → no cancel), AC-016-35 (barge-in mid-confirmation → no cancel, `BOOKED`), AC-016-37
(call ends mid-turn → no cancel). The abandoned side is pinned by AC-016-30/33/34. The
wiring in `CallProcessor._settle` calls `abandon_turn` only in the `was_cancelled` branch,
and `cleanup()`/`_discard` still do not cancel. Pass.

### 5. No new environment variables and no new YAML keys

command: `git diff origin/main --stat -- config/ .env.example`
output: empty (no diff). `git diff origin/main | grep -E '^\+.*(os\.environ|getenv)'`
found nothing; the only added `api_key_env` text is prose in README/docs. AC-016-39
asserts the README states "no new environment variable" and "no new YAML key". Pass.

### 6. Cited provider documentation URLs present

command: `grep -n "cal.com/docs/api-reference/v2/bookings/cancel-a-booking\|create-scheduled-event-cancellation\|create-event-invitee" docs/research/calendar-provider-access.md app/adapters/calendar/calcom.py app/adapters/calendar/calendly.py`
output:

```
docs/research/calendar-provider-access.md:104:- Source: https://cal.com/docs/api-reference/v2/bookings/cancel-a-booking
docs/research/calendar-provider-access.md:115:- Source: https://developer.calendly.com/api-docs/calendly-api/scheduled-events/create-scheduled-event-cancellation
docs/research/calendar-provider-access.md:116:- Invitee reference: https://developer.calendly.com/api-docs/calendly-api/scheduled-events/create-event-invitee
app/adapters/calendar/calcom.py:3:Cancelling cites <https://cal.com/docs/api-reference/v2/bookings/cancel-a-booking>:
app/adapters/calendar/calendly.py:4:<https://developer.calendly.com/api-docs/calendly-api/scheduled-events/create-scheduled-event-cancellation>
app/adapters/calendar/calendly.py:6:<https://developer.calendly.com/api-docs/calendly-api/scheduled-events/create-event-invitee>
```

AC-016-38 also asserts method, path, body key and success status per subsection; pass.

### 7. E2E collection and credential-free skip (Task 7)

command: `uv run pytest -m e2e --collect-only -q tests/e2e/test_s016_cancel_booking.py`
exit: 0 — `tests/e2e/test_s016_cancel_booking.py: 2` collected.

command: `uv run pytest -m e2e tests/e2e/test_s016_cancel_booking.py -rs -o addopts=`
exit: 0 — `2 skipped`, skip reasons name the missing variables:

```
SKIPPED [1] tests/e2e/test_s016_cancel_booking.py:86: missing env var(s): E2E_CALCOM_EVENT_TYPE_ID, E2E_RECIPIENT_PHONE, RECEPTIONIST_CALENDAR_API_KEY
SKIPPED [1] tests/e2e/test_s016_cancel_booking.py:100: missing env var(s): E2E_CALENDLY_EVENT_TYPE_URI, E2E_RECIPIENT_PHONE, RECEPTIONIST_CALENDAR_API_KEY_SECONDARY
```

Matches AC-016-40 (names both `RECEPTIONIST_CALENDAR_API_KEY` and
`RECEPTIONIST_CALENDAR_API_KEY_SECONDARY`; exit 0).

## Evidence: scenario traceability

command: .standards/scripts/check-scenario-traceability.sh --spec 016-abandoned-turn-booking-cancel --json
exit: 0
at: 2026-11-28T16:55:58Z

```
{
  "checks": [1, 2],
  "passes": ["AC-016-01 — traced to a test", "AC-016-02 — traced to a test", "AC-016-03 — traced to a test", "AC-016-04 — traced to a test", "AC-016-05 — traced to a test", "AC-016-06 — traced to a test", "AC-016-07 — traced to a test", "AC-016-08 — traced to a test", "AC-016-09 — traced to a test", "AC-016-10 — traced to a test", "AC-016-11 — traced to a test", "AC-016-12 — traced to a test", "AC-016-13 — traced to a test", "AC-016-14 — traced to a test", "AC-016-15 — traced to a test", "AC-016-16 — traced to a test", "AC-016-17 — traced to a test", "AC-016-18 — traced to a test", "AC-016-19 — traced to a test", "AC-016-20 — traced to a test", "AC-016-21 — traced to a test", "AC-016-22 — traced to a test", "AC-016-23 — traced to a test", "AC-016-24 — traced to a test", "AC-016-25 — traced to a test", "AC-016-26 — traced to a test", "AC-016-27 — traced to a test", "AC-016-28 — traced to a test", "AC-016-29 — traced to a test", "AC-016-30 — traced to a test", "AC-016-31 — traced to a test", "AC-016-32 — traced to a test", "AC-016-33 — traced to a test", "AC-016-34 — traced to a test", "AC-016-35 — traced to a test", "AC-016-36 — traced to a test", "AC-016-37 — traced to a test", "AC-016-38 — traced to a test", "AC-016-39 — traced to a test", "AC-016-40 — traced to a test"],
  "fails": []
}
```

## Evidence: full test suite

command: .standards/scripts/agent-test-summary.sh --run /tmp/pipeline/016-abandoned-turn-booking-cancel-verifier-tests.log -- uv run pytest
exit: 0
at: 2026-11-28T16:56:01Z
Test-run hash: fca5ac6d64727d45c0d725fad65de25056b1a93fd0e35eef3cb923d482902f7b

```
SUMMARY: mode=run exit=0 signal=0 log_lines=17 log=/tmp/pipeline/016-abandoned-turn-booking-cancel-verifier-tests.log
```

Raw-result line from the captured log: `1117 passed, 1 skipped, 30 deselected in 433.60s (0:07:13)`.
The single skip is the pre-existing, env-guarded spec-008 test
`tests/unit/test_s008_repo_hygiene.py::test_s008_ac_008_07_recipient_phone_absent_from_tracked_files`
(`missing env var(s): E2E_RECIPIENT_PHONE`), also recorded by specs 013 and 015; AC-008-08
asserts that skip. It is unrelated to spec 016 and not hidden (W1).
full log: §Raw log: full test suite

## Evidence: complexity gate

command: uv run ruff check --select C90 app tests
exit: 0
at: 2026-11-28T17:06:31Z

```
All checks passed!
```

Supporting runs on the same change (all exit 0):
- `uv run ruff check app tests` → `All checks passed!`
- `uv run mypy app tests` (strict, `pyproject.toml`) → `Success: no issues found in 325 source files`
- `uv run bandit -r app -q` → no findings
- `uv run ruff check app/adapters/calendar/{calcom,calendly,in_memory,staff_calendar}.py app/adapters/voice/selfhosted/processors.py app/domain/{errors,ports}.py app/services/{booking_tools,voice_session}.py tests/support/{media,selfhosted,whatsapp}.py tests/acceptance/test_s016_*.py tests/e2e/test_s016_*.py tests/property/test_s016_*.py tests/unit/*/test_s016_*.py` → `All checks passed!`

No new `# type: ignore` was needed; C90 (max complexity 6) stays clean.

## Evidence: design-principles gate

command: .standards/scripts/check-code-principles.sh -BaseRef origin/main --json
exit: 0
at: 2026-11-28T17:04:56Z

```
{
  "tier": "mvp",
  "gates": ["complexity", "dry", "yagni", "solid", "component-per-file", "property-tests", "comments", "naming", "null-discipline"],
  "fails": [],
  "warns": [{ "message": "Cyclomatic complexity >6 (python): ./app/services/booking_tools.py:176:190:_find_slots:CC=8 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/services/booking_tools.py", "line": "176" }, { "message": "Possible duplication (3x identical 4-line block, first at ./app/adapters/calendar/calcom.py:72): if isinstance(sent, Err): /return sent /try: /)", "file": "./app/adapters/calendar/calcom.py", "line": "72" }, { "message": "SRP: possible god file (python) — ./app/services/booking_tools.py: 230 lines, 19 methods (split by responsibility)", "file": "./app/services/booking_tools.py", "line": "" }, { "message": "SRP: possible god file (python) — ./app/domain/ports.py: 106 lines, 17 methods (split by responsibility)", "file": "./app/domain/ports.py", "line": "" }, { "message": "LSP: 10 isinstance checks in one file (python) — ./app/services/booking_tools.py (suggests broken substitutability or type dispatch)", "file": "./app/services/booking_tools.py", "line": "" }, { "message": "LSP: 7 isinstance checks in one file (python) — ./app/adapters/voice/selfhosted/processors.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "" }, { "message": "LSP: 4 isinstance checks in one file (python) — ./app/adapters/calendar/staff_calendar.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "" }, { "message": "LSP: 6 isinstance checks in one file (python) — ./app/adapters/calendar/calendly.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/calendar/calendly.py", "line": "" }, { "message": "Naming: more than three parameters (_send) (./app/adapters/calendar/calcom.py:46)", "file": "./app/adapters/calendar/calcom.py", "line": "46" }, { "message": "Naming: more than three parameters (__init__) (./app/adapters/calendar/staff_calendar.py:52)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "52" }, { "message": "Naming: more than three parameters (_fetch_slots) (./app/adapters/calendar/staff_calendar.py:70)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "70" }, { "message": "Naming: more than three parameters (request) (./app/adapters/calendar/staff_calendar.py:118)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "118" }, { "message": "Naming: more than three parameters (request) (./app/adapters/calendar/staff_calendar.py:151)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "151" }, { "message": "Naming: noise word in type name (CallProcessor) (./app/adapters/voice/selfhosted/processors.py:52)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "52" }, { "message": "Naming: more than three parameters (_speak) (./app/adapters/voice/selfhosted/processors.py:204)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "204" }, { "message": "Naming: more than three parameters (send_buttons) (./app/domain/ports.py:64)", "file": "./app/domain/ports.py", "line": "64" }, { "message": "Naming: more than three parameters (send_list) (./app/domain/ports.py:66)", "file": "./app/domain/ports.py", "line": "66" }, { "message": "Naming: more than three parameters (record_call) (./app/domain/ports.py:104)", "file": "./app/domain/ports.py", "line": "104" }, { "message": "Naming: more than three parameters (_book) (./app/services/booking_tools.py:210)", "file": "./app/services/booking_tools.py", "line": "210" }]
}
```

0 FAIL / 19 WARN, change-scoped to the diff. The 19 WARNs are advisory (ADR 0006 D6:
Python findings are warn-only). They reproduce pre-existing shapes (`_find_slots` CC=8,
`booking_tools`/`ports` god-file and `isinstance` counts, provider `_send`/`_cancel_send`
parameter counts) plus one duplication shape at `calcom.py:72` introduced by the shared
cancel send, flagged W4 below.

## Evidence: design-principles gate (whole tree, informational)

command: .standards/scripts/check-code-principles.sh --json
exit: 0
at: 2026-11-28T17:04:42Z

```
{
  "tier": "mvp",
  "gates": ["complexity", "dry", "yagni", "solid", "component-per-file", "property-tests", "comments", "naming", "null-discipline"],
  "fails": [],
  "warns": [ ... 97 entries, excerpt below ... ]
}
```

`"fails": []` verbatim. 97 whole-tree WARNs, all in pre-existing code including files
this diff does not touch (e.g. `./app/services/whatsapp_booking.py:50`,
`./app/core/tenant_config.py:255`, `./app/adapters/messaging/meta_inbound.py:25`,
`./session-start-check.sh:25`, `./scripts/backup-sqlite.sh:6`). Excerpted under
audit-contract §Evidence block format ("a representative excerpt for very long output");
the change-scoped block above carries this diff's complete warn list verbatim. Raw
whole-tree transcript: `/tmp/pipeline/016-principles.json` (scratch).

## Evidence: scenario-to-behavior spot check

command: uv run pytest -v -o addopts= tests/acceptance/test_s016_ac_016_docs_e2e.py::test_s016_ac_016_39_readme_states_the_unconfirmed_booking_rule tests/acceptance/test_s016_ac_016_calendly_cancel.py::test_s016_ac_016_20_upstream_cancellation_failure_is_failed tests/acceptance/test_s016_ac_016_calendly_cancel.py::test_s016_ac_016_17_reference_off_api_calendly_is_refused_before_any_request tests/acceptance/test_s016_ac_016_session_cancel.py::test_s016_ac_016_31_committed_booking_is_kept
exit: 0
at: 2026-11-28T17:05:49Z

```
tests/acceptance/test_s016_ac_016_docs_e2e.py::test_s016_ac_016_39_readme_states_the_unconfirmed_booking_rule PASSED [ 25%]
tests/acceptance/test_s016_ac_016_calendly_cancel.py::test_s016_ac_016_20_upstream_cancellation_failure_is_failed PASSED [ 50%]
tests/acceptance/test_s016_ac_016_calendly_cancel.py::test_s016_ac_016_17_reference_off_api_calendly_is_refused_before_any_request PASSED [ 75%]
tests/acceptance/test_s016_ac_016_session_cancel.py::test_s016_ac_016_31_committed_booking_is_kept PASSED [100%]

============================== 4 passed in 0.14s ===============================
```

Two scenarios drawn at random from `20-acceptance/` (AC-016-39, AC-016-20), plus AC-016-17
and AC-016-31 from the mandatory checks; assertions read against their Given/When/Then:

- **AC-016-39** — Given `README.md`, When the calendar-providers section is read, Then it
  says a booking is cancelled when its turn was abandoned before the confirmation was
  spoken and that no new env var / YAML key is introduced. The test splits the section and
  asserts `"cancelled"`, `"abandoned"`, `"confirmation was never spoken"`,
  `"no new environment variable"`, `"no new YAML key"`. The README hunk contains all five
  sentences. Matches.
- **AC-016-20** — Given a calendly gateway whose cancellation `POST` always replies 500,
  When a scheduled-event reference is cancelled, Then exactly three requests were sent and
  the result is `Err(CANCEL_FAILED)`. The test asserts `len(recorder.requests) == 3` and
  `actual.error.kind is CalendarErrorKind.CANCEL_FAILED`; the shared client retries the
  500 three times and `_cancel_send` maps the exhausted `Err` to `CANCEL_FAILED`. Matches.
- **AC-016-17** — off-host reference → `UNKNOWN_BOOKING` with `recorder.requests == []`.
  Matches the SSRF requirement.
- **AC-016-31** — committed turn → `calendar.cancels == []`, saved `(BOOKED, "evt-1")`.
  Matches the commit-boundary rule.

## No unaccounted behaviour

Skimmed the complete `git diff origin/main` (9 production modules, 3 test-support modules,
README, research doc) and the 12 new test files. Every production hunk traces to a task:
`ports`/`errors` cancel result + kinds (Task 1), in-memory cancel and monotonic ids
(Task 2), staff `_cancel`/`_cancel_send` + Cal.com request (Task 3), Calendly resolve +
hosted guard + cancel (Task 4), `BookingTools.cancel_unconfirmed` and annotations
(Task 5), `abandon_turn`/`_settle` ordering (Task 6), docs/README/e2e (Task 7). Nothing
else was found.

## Warnings recorded (not gate failures)

- **W1 — 1 skipped test.** `tests/unit/test_s008_repo_hygiene.py::test_s008_ac_008_07_recipient_phone_absent_from_tracked_files`
  skips with `missing env var(s): E2E_RECIPIENT_PHONE` when the env var is unset. This is
  a pre-existing spec-008 env guard (AC-008-08 asserts the skip), unrelated to spec 016 and
  outside its scope; specs 013 and 015 recorded the same skip. Flagged, not a stop.
- **W2 — AC-016-21 fixture literal differs from the scenario Given.** The test uses the
  pre-existing `CALENDLY_INVITEE_OK` fixture (`https://api.calendly.com/invitees/INV1`)
  rather than the scenario's `.../scheduled_events/EV1/invitees/INV1`. The asserted
  behaviour (book returns `resource.uri`; spec 004 AC-007-03 unchanged) is correct and
  `book` is untouched by the diff, but the scenario's exact literal is not reproduced.
  Specifier fixture/literal mismatch, not a code defect; flagged for the Architect.
- **W3 — information-barrier breach (process).** The Refactorer disclosed that it opened
  `10-tasks.md`. The barrier says stage 3 judges structure only and must not read the
  requirements. This is a process violation, recorded per the orchestrator's instruction.
  The code was judged on the tests and the diff; every gate above was re-executed
  independently, so no result depends on the Refactorer's claims.
- **W4 — design-principles WARNs.** 0 FAIL; 19 change-scoped WARNs recorded verbatim in
  the evidence block above (complexity/god-file/LSP/duplication/naming), plus 97 whole-tree
  pre-existing WARNs. Notable change-touching shape: `Possible duplication (3x identical
  4-line block, first at ./app/adapters/calendar/calcom.py:72)` — advisory, flagged to the
  Architect, not a stop.

## Verdict

**PASS** — all gates ran (traceability, full suite, complexity, design principles,
spot check) and produced no finding; mandatory checks 1–6 pass. Failing gate IDs: none.
## Raw log: full test suite

command: .standards/scripts/agent-test-summary.sh --run /tmp/pipeline/016-abandoned-turn-booking-cancel-verifier-tests.log -- uv run pytest
exit: 0
at: 2026-11-28T16:56:01Z

........................................................................ [  6%]
........................................................................ [ 12%]
........................................................................ [ 19%]
........................................................................ [ 25%]
........................................................................ [ 32%]
........................................................................ [ 38%]
........................................................................ [ 45%]
........................................................................ [ 51%]
........................................................................ [ 57%]
........................................................................ [ 64%]
........................................................................ [ 70%]
........................................................................ [ 77%]
........................................................................ [ 83%]
........................................................................ [ 90%]
..........s............................................................. [ 96%]
......................................                                   [100%]
1117 passed, 1 skipped, 30 deselected in 433.60s (0:07:13)

## Post-PR CI check — round 1

Round: 1 (phase 2, max 3)
PR: https://github.com/RexiAI/recepcionista-ai/pull/28
Head SHA: `22e8af6e8ae839510b0bf3ec3902718eb97f57c0`
Queried at: 2026-11-28T17:16:00Z
Attempt: 1 — phase 2 (SPEC_LOOP_COUNT=1 SPEC_PHASE1_RETRIES=0 SPEC_PHASE2_RETRIES=0)

command: gh pr checks 28 --repo RexiAI/recepcionista-ai --json name,state,bucket,workflow,link
exit: 0

Workflows for the head commit (gh run list --commit 22e8af6e… --json databaseId,workflowName,status,conclusion), polled to terminal:

| Run ID | Workflow | Conclusion |
|---|---|---|
| 46168946710 | CI | success |
| 46168946897 | Security scans | success |
| 46168946698 | Deploy | success |

3/3 workflows exist and completed.

Per-check results (bucket is the authoritative pass/fail field):

| Check | Workflow | State | Bucket |
|---|---|---|---|
| Unit Tests | CI | SUCCESS | pass |
| Lint & Format | CI | SUCCESS | pass |
| Typecheck | CI | SUCCESS | pass |
| Security Scan | CI | SUCCESS | pass |
| Contract Tests | CI | SUCCESS | pass |
| Integration Tests | CI | SUCCESS | pass |
| security / CodeQL SAST | Security scans | SUCCESS | pass |
| security / Trivy Filesystem Scan | Security scans | SUCCESS | pass |
| Build image | Deploy | SUCCESS | pass |
| Build & Release | CI | SKIPPED | skipping |
| Docker Build & Push | CI | SKIPPED | skipping |
| Deploy with Kamal | Deploy | SKIPPED | skipping |

Failing check IDs: none. The three `skipping` buckets are push-only/skip-by-design
(`Build & Release`, `Docker Build & Push`, `Deploy with Kamal` run on push to the
default branch, not on a pull request); they count as neither pass nor fail and are
not failures.

Unit Tests count (last log excerpt): command `gh run view 46168946710 --repo RexiAI/recepcionista-ai --log`

```
Unit Tests	Run uv run pytest --cov=app --cov-report=term --cov-report=xml --cov-fail-under="$COVERAGE_FLOOR"	2026-11-28T17:14:55.7724898Z 1117 passed, 1 skipped, 30 deselected in 314.81s (0:05:14)
Integration Tests	Run uv run pytest -m 'integration and not e2e'	2026-11-28T17:15:38.0777776Z 31 passed, 1117 deselected in 6.35s
Lint & Format	Run uv run ruff check .	2026-11-28T17:09:30.5517865Z All checks passed!
```

The same single skip as the local Phase-1 run (`test_s008_ac_008_07`,
`E2E_RECIPIENT_PHONE` unset) — pre-existing, not a failure.

Round 1 verdict: **PASS** (9 pass, 3 skipped-by-design, 0 fail, 0 pending).

## Quality gates

# 30-report — 016-abandoned-turn-booking-cancel (stage 5a, Mutation Runner)

Pipeline mode: full. Conformance tier: mvp (README.md line 8). Branch:
`spec/016-abandoned-turn-booking-cancel`. Worktree: `/tmp/opencode/ra-016`.

## Verifier verdict (carried forward)

**PASS** — `25-verification.md`, re-verification **attempt 1, phase 1**. Failing gate IDs: none.
Full suite at verification: **1117 passed, 1 skipped, 30 deselected** (exit 0). The single skip is
the pre-existing env-guarded spec-008 hygiene test (`E2E_RECIPIENT_PHONE` unset; AC-008-08 asserts
the skip), unrelated to spec 016 (W1).

## Mutation score

**skipped — `mvp` tier.** Mutation testing is a `production`-tier gate
(`docs/spec-pipeline/mutation-runner.md`; `docs/spec-pipeline/coder.md` §Conformance tiers). At
`mvp` this stage is skipped entirely: no scope pass, no survivor pass, no mutation-kill tests
written, and no `reports/mutation/mutation.json` exists in this worktree. The skip is recorded as
green, not as a failed score — it consumes no Phase 1/2/3 remediation budget.

## Evidence: mutation score (skipped by tier)

command: none executed — mutation testing is a `production`-tier gate and this project is `mvp`
exit: 0
at: 2026-11-28T17:08:09Z

```
skipped — mvp tier. No Stryker/PiTest/Gremlins run, no scoped score, no survivors.
```

## Evidence: tier determination (why mutation was skipped)

command: grep -in "conformance tier" README.md
exit: 0
at: 2026-11-28T17:08:09Z

```
8:- **Conformance tier: mvp**
```

## Equivalent mutants

none — mutation testing did not run (`mvp` tier), so there are no survivors and therefore no
mutant to classify as equivalent.

## Complexity summary (carried from the Refactorer, re-recorded by the Verifier)

The Refactorer leaves no report artifact by contract (`docs/spec-pipeline/audit-contract.md`); its
claimed checks were re-run by the Verifier, so the numbers below are the independently re-recorded
ones, not the Refactorer's own assertions.

- **Cyclomatic complexity ≤ 6 (`ruff C90`)**: clean.

  command: uv run ruff check --select C90 app tests
  exit: 0
  at: 2026-11-28T17:06:31Z

  ```
  All checks passed!
  ```

- **Lint**: `uv run ruff check app tests` → exit 0, `All checks passed!`
- **Types**: `uv run mypy app tests` (strict) → exit 0, `Success: no issues found in 325 source files`
- **Security static scan**: `uv run bandit -r app -q` → exit 0, no findings
- **Design principles** (`.standards/scripts/check-code-principles.sh -BaseRef origin/main --json`):
  exit 0, **0 FAIL / 19 WARN**, all advisory (ADR 0006 D6: Python findings warn-only). Notable
  change-touching shape: `Possible duplication (3x identical 4-line block, first at
  ./app/adapters/calendar/calcom.py:72)` introduced by the shared cancel send; plus pre-existing
  `_find_slots` CC=8 heuristic, `booking_tools`/`ports` god-file and `isinstance` counts, and
  provider `_send`/`_cancel_send` parameter counts. Recorded (W4), not blocking; no threshold
  changed.

## Final test status (full suite, one final time)

Reuse decision — mutation testing is skipped at `mvp` tier, so no mutation-kill work added tests and
the worktree is unchanged since the Verifier's attempt-1 run. The reuse check passed, so the
Verifier's run is reused verbatim (`docs/spec-pipeline/mutation-runner.md §Full suite, one final
time`, branch 3). **No test command was executed a second time.**

## Evidence: final test status reuse check

command: .standards/scripts/test-run-reuse.sh --check specs/016-abandoned-turn-booking-cancel/25-verification.md
exit: 0
at: 2026-11-28T17:07:58Z

```
REUSE fca5ac6d64727d45c0d725fad65de25056b1a93fd0e35eef3cb923d482902f7b
```

The hash matches the Verifier's `Test-run hash:` exactly — the tree is the one the full suite
already ran on.

## Evidence: full test suite (reused)

command: .standards/scripts/agent-test-summary.sh --run /tmp/pipeline/016-abandoned-turn-booking-cancel-verifier-tests.log -- uv run pytest
exit: 0
at: 2026-11-28T16:56:01Z
reused-from: 25-verification.md §Evidence: full test suite (test-run hash fca5ac6d64727d45c0d725fad65de25056b1a93fd0e35eef3cb923d482902f7b)

```
SUMMARY: mode=run exit=0 signal=0 log_lines=17 log=/tmp/pipeline/016-abandoned-turn-booking-cancel-verifier-tests.log
1117 passed, 1 skipped, 30 deselected in 433.60s (0:07:13)
```

The skipped test remains the documented env-gated spec-008 hygiene check, not a green substitute
for a test.

## Behaviour notes required by the orchestrator

### Commit-boundary rule — a committed turn's booking is never cancelled

The cancel applies **only to a booking made by an abandoned (uncommitted) turn**.
`CallProcessor._settle` routes the abandoned branch (`was_cancelled(result, live.cancel)`) to
`CallSession.abandon_turn`, which calls `BookingTools.cancel_unconfirmed` over the turn's history
and replaces each booking result with an annotated cancelled/failed copy; the committed branch calls
`commit_turn` only and never the cancel path. `cleanup()`/`_discard` still do not cancel. Pinned by
AC-016-30/33/34 (abandoned cancels) and AC-016-31/32/35/37 (committed, earlier committed, barge-in
mid-confirmation, call-end mid-turn — all keep the booking; `calendar.cancels == []`).

### Provider cancel APIs

- **Cal.com v2**: `POST /v2/bookings/{bookingUid}/cancel` with header
  `cal-api-version: 2026-02-25` (the cancel page's version). Booking creation deliberately keeps
  `2024-08-13` and slot reads keep their own version — each endpoint follows its own cited page
  rather than one shared constant (`CANCEL_VERSION = "2026-02-25"`, `BOOKINGS_VERSION =
  "2024-08-13"` in `app/adapters/calendar/calcom.py`). The booking reference is URL-quoted into the
  path (`quote(booking_ref, safe='')`), pinned by AC-016-09.
- **Calendly**: cancellation is `POST /scheduled_events/{uuid}/cancellation`. A booking returns an
  invitee reference, so the adapter first resolves it — `GET` the invitee and read its documented
  `resource.event` scheduled-event URI — then posts the cancellation to that URI. Off-host or
  non-`https://api.calendly.com` references are refused before any request (SSRF guard), pinned by
  AC-016-17/18 and the parametrised unit test, each asserting `recorder.requests == []` or only the
  expected `GET`.
- Sources: `docs/research/calendar-provider-access.md` lines 104–116, cited in both adapter
  docstrings; AC-016-38 pins method, path, body key and success status per subsection.

### Limitation — not exercised against real providers

No sandbox credentials were available (`E2E_CALCOM_EVENT_TYPE_ID`, `E2E_CALENDLY_EVENT_TYPE_URI`,
`E2E_RECIPIENT_PHONE`, `RECEPTIONIST_CALENDAR_API_KEY[_SECONDARY]` unset), so both e2e tests skip
with a named missing-env-var reason and exit 0 (Task 7 / AC-016-40). Live request shapes therefore
rest on the cited provider docs plus the fake HTTP recorder, not on a real Cal.com/Calendly call.
Recorded, not a failure of this stage.

### Limitation — a slow cancel delays the next turn's model request

Cancellation runs in a worker thread (`asyncio.to_thread`), so the frame loop stays free, but
`_settle` awaits `abandon_turn` before the next turn proceeds; a slow provider cancel (up to the
client's 3 attempts) delays the next model request. This ordering is deliberate: the next prompt
must know the slot is free. Recorded as a known trade-off in `10-tasks.md` §Open questions (2).

### Process note W3 — Refactorer information-barrier breach

The Refactorer disclosed that it opened `10-tasks.md`, which the information barrier forbids (stage
3 judges structure only, not requirements). Recorded as a process note. No gate result depends on
the Refactorer's claims: every gate above was independently re-executed by the Verifier.

### Advisory WARNs — 19 change-scoped, 0 FAIL

`.standards/scripts/check-code-principles.sh -BaseRef origin/main --json` exited 0 with 0 FAIL and
19 WARN (complexity/god-file/LSP/duplication/naming shapes), plus 97 whole-tree pre-existing WARNs
in files this diff does not touch. All advisory; recorded, not a stop; flagged to the Architect
(W4).

## Remediation record

- **Phase 1:** no BLOCK occurred. The Verifier returned PASS on **attempt 1** (`25-verification.md`
  header: `Attempt: 1 — phase 1`; telemetry `SPEC_LOOP_COUNT=0 SPEC_PHASE1_RETRIES=0`); the
  orchestrator's `runs.jsonl` entry for this slug records `loopCount: 0`, `phase1Retries: 0`. No
  re-delegation to the Coder or Refactorer was needed.
- **Phase 2:** none — this stage runs pre-PR; `runs.jsonl` records `phase2Retries: 0`.
- **Phase 3:** none — deploy verification is stage 5c, not reached here.
- **Mutation stage:** no BLOCK — the gate is skipped by tier, not failed, so no budget was consumed.

Source: `25-verification.md` attempt information and the orchestrator's `runs.jsonl` entry for
`016-abandoned-turn-booking-cancel`. Nothing here is inferred beyond those artifacts.

## Stage outcome

GREEN (mutation gate skipped by `mvp` tier; reused full suite green). No commit, no push, no PR —
that is stage 5b's job.
PR: https://github.com/RexiAI/recepcionista-ai/pull/28 (8 commits)

## 40-deploy.md

# 40-deploy.md — 016-abandoned-turn-booking-cancel

Stage 5c (Deploy Verifier). Phase-3 attempt count: **0** (phase 3 never started —
the repository is not a frontend/Vercel target, so there is no live preview
deployment to verify).

PR: https://github.com/RexiAI/recepcionista-ai/pull/28
Head SHA verified: `22e8af6e8ae839510b0bf3ec3902718eb97f57c0`

## Evidence: phase-2 precondition (post-PR CI green)

command: gh pr checks 28 --repo RexiAI/recepcionista-ai --json name,state,bucket
exit: 0
at: 2026-11-28T17:16:12Z

```json
[{"bucket":"skipping","name":"Build & Release","state":"SKIPPED"},
 {"bucket":"skipping","name":"Docker Build & Push","state":"SKIPPED"},
 {"bucket":"pass","name":"Integration Tests","state":"SUCCESS"},
 {"bucket":"pass","name":"Contract Tests","state":"SUCCESS"},
 {"bucket":"skipping","name":"Deploy with Kamal","state":"SKIPPED"},
 {"bucket":"pass","name":"Build image","state":"SUCCESS"},
 {"bucket":"pass","name":"security / CodeQL SAST","state":"SUCCESS"},
 {"bucket":"pass","name":"security / Trivy Filesystem Scan","state":"SUCCESS"},
 {"bucket":"pass","name":"Unit Tests","state":"SUCCESS"},
 {"bucket":"pass","name":"Lint & Format","state":"SUCCESS"},
 {"bucket":"pass","name":"Typecheck","state":"SUCCESS"},
 {"bucket":"pass","name":"Security Scan","state":"SUCCESS"}]
```

9 pass, 3 skipped-by-design (push-only jobs), 0 fail, 0 pending. Phase-3
precondition satisfied.

## Evidence: repo classification (frontend vs non-frontend)

command: ls vercel.json package.json angular.json next.config.js; grep -E '"(next|react|@angular/core|@ionic/angular)"' package.json; grep -E '^(name|requires-python|dependencies)' pyproject.toml
exit: 2
at: 2026-11-28T17:16:20Z

```
ls: cannot access 'vercel.json': No such file or directory
ls: cannot access 'package.json': No such file or directory
ls: cannot access 'angular.json': No such file or directory
ls: cannot access 'next.config.js': No such file or directory
no package.json -> no JS framework dependency

name = "receptionist-ai"
requires-python = ">=3.11"
dependencies = [
    "argon2-cffi>=25.1.0",
    "fastapi>=0.115.0",
    "httpx>=0.27.2",
    ...
]
```

No `vercel.json`, no `package.json`, no connected Vercel Git integration. The
repo is a Python/FastAPI backend (`pyproject.toml`, `app/`, `uv.lock`) — one of
the non-frontend stacks named in the stage contract. `exit: 2` is the `ls`
no-match status, not a gate failure.

## Evidence: deploy lane availability

command: ls specs/016-abandoned-turn-booking-cancel/40-deploy.md; test -f config/agent.local.env; ls .kamal
exit: 1
at: 2026-11-28T17:16:38Z

```
ls: cannot access 'specs/016-abandoned-turn-booking-cancel/40-deploy.md': No such file or directory
config/agent.local.env: absent
.kamal: secrets (554 B, unconfigured template), deploy config present
```

- Vercel lane: not applicable — no frontend target, no linked Vercel project, no
  preview deployment produced by a Git integration for this repository.
- Kamal/VPS production lane: the CI `Deploy with Kamal` job is skipped by design
  on a pull request (push-only `if:`), and the per-machine deploy secrets are not
  configured (`config/agent.local.env` absent). This lane is out of phase-3 scope
  anyway: stage 5c verifies the Vercel preview only, and never invokes a deploy of
  any kind.

## Result

| Field | Value |
|---|---|
| Deploy URL | none — no Vercel preview exists for a non-frontend repo |
| Build status | skip |
| Health check | skip |
| E2E verdict | skip |
| Phase-3 attempt count | 0 of 3 |
| Timestamp | 2026-11-28T17:16:38Z |

No `vercel deploy` / `vercel deploy --prod` was run (and none was warranted): the
Vercel Git integration is the sole build/deploy source, and a CLI deploy beside it
would double-build, race the integration for the commit, and orphan deployments.

Working-tree note (observation, not acted on): `runs.jsonl` and
`specs/016-abandoned-turn-booking-cancel/25-verification.md` carry the phase-2
round-1 evidence rows appended after the draft PR opened. They are pipeline-owned
append-only evidence committed by stage 5d's carve-out; this stage neither staged,
stashed, nor committed them, and wrote only this file.

Verdict: SKIPPED — Non-frontend repo — deploy verification not applicable
