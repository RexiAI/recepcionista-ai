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
