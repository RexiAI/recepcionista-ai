# 004 — Calendar providers: Cal.com and Calendly: tasks

Source: `00-informal.md` incl. "## Decisions (human, 2026-11-25)". Builds on spec 003
(`TenantConfig`, `TenantConfigError`, `CalendarProviderFactory`, `CalendarGateway` port).
Stack: Python / FastAPI, pydantic v2. Booksy is NOT implemented (stays rejected by the schema).
Tests use recorded/stubbed HTTP only; no test calls a real provider (real sandboxes: spec 008).

## Task 1 — Provider access verification record
Scenarios: `20-acceptance/AC-001-provider-access-record.md`
- `docs/research/calendar-provider-access.md` exists with one section per provider (`Cal.com`, `Calendly`).
- Each section has a line `Verdict: AVAILABLE` or `Verdict: BLOCKED`, a `Checked:` ISO date, the plan
  checked (Cal.com: cloud free plan, API v2; Calendly: Free), and at least one source URL.
- Cal.com section states whether a free-plan API key can call the slots and create-booking endpoints.
  If `BLOCKED`: the section says so, no paid plan is purchased, and Task 6 stays implemented against
  recorded fixtures but the doc names the blocker (the adapter is not removed).
- Calendly section states the Free-plan limit of one event type and that multi-staff tenants need a paid plan.
- The doc lists, per provider, the HTTP status + error body shape that means "slot no longer available";
  those shapes are the ones the recorded fixtures for Tasks 6/7 use.
- No API key, token or real tenant id appears in the doc or in any committed fixture.

## Task 2 — Schema: `calcom` / `calendly` calendar settings
Scenarios: `20-acceptance/AC-002-calendar-schema.md`
- `calendar.provider` ∈ {`in_memory`, `calcom`, `calendly`}. `booksy` stays rejected (error on `calendar.provider`).
- For `calcom` and `calendly`, `calendar` requires `api_key_env` (env var name, spec 003 rule) and
  `booking_email_domain` (lowercase hostname, ≥2 labels, matching
  `^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$`); missing/invalid ⇒ error naming the key.
- For `in_memory`, `api_key_env` and `booking_email_domain` are optional (extra keys still forbidden).
- Each `staff` entry gains `event_type_id` (non-empty string). Required for every staff entry when
  provider is `calcom` or `calendly`; error names `staff.<index>.event_type_id`.
  For `calcom` it must be all digits (`^[0-9]+$`); for `calendly` it must start with
  `https://api.calendly.com/event_types/`.
- `calcom`/`calendly` tenant with an empty `staff` list ⇒ error on `staff`.

## Task 3 — Calendar port: per-staff slots
Scenarios: `20-acceptance/AC-003-calendar-port-staff.md`
- `Slot` gains optional `staff_id: str | None = None` (the staff `provider_id`); existing construction rule unchanged.
- `CalendarGateway.list_free_slots(start, end, staff_id: str | None = None)`: with `staff_id`, only that
  staff member's slots; with `None`, slots of every configured staff member, merged and sorted by `start`
  (ties by `staff_id`). Every returned slot from `calcom`/`calendly` carries its `staff_id`.
- Unknown `staff_id` ⇒ `Err` with new kind `UNKNOWN_STAFF`, no HTTP call. New kinds `UNKNOWN_STAFF` and `INVALID_ATTENDEE` are added to `CalendarErrorKind`.
- `end <= start`, or `end - start` greater than `slots.booking_horizon_days` ⇒ `Err` kind `INVALID_RANGE`, no HTTP call.
- `book(slot, details)` books with the staff member named by `slot.staff_id`; `staff_id is None` on a
  `calcom`/`calendly` gateway ⇒ `Err` `UNKNOWN_STAFF`, no HTTP call.
- `InMemoryCalendarGateway` accepts and ignores `staff_id`; existing in-memory behavior and tests unchanged.
- `BookingService` keeps compiling against the port (passes no `staff_id`); no other service behavior changes.

## Task 4 — Synthetic attendee identity
Scenarios: `20-acceptance/AC-004-synthetic-attendee.md`
- One pure function builds the attendee for both adapters from `CallerDetails` + `booking_email_domain`:
  - `email` = E.164 phone without `+`, `@`, domain (e.g. `+34600111222` + `book.example.com` ⇒
    `34600111222@book.example.com`).
  - `name` = caller name.
  - `notes` contains the real E.164 phone verbatim. `notes` is used by the Cal.com adapter only;
    the Calendly adapter never sends `notes` (decision 2026-11-26).
- The customer is never asked for an email: no new email field on `CallerDetails` or any inbound flow.
- Phone not E.164 ⇒ `Err` kind `INVALID_ATTENDEE`, no HTTP call.

## Task 5 — Shared resilient HTTP client for calendar providers
Scenarios: `20-acceptance/AC-005-resilient-http.md`
- One client used by both adapters (no per-adapter retry copy). Per-request timeout 5 s
  (`docs/RESILIENCE.md` external default).
- Retries: max 3 attempts total. Retried: 5xx, 429, connection error, timeout. Never retried: any other 4xx.
- Backoff before attempt n (n=2,3): `100 ms * 2^(n-2)` + jitter in `[0, 100 ms)`, capped at 10 s;
  on 429 with a numeric `Retry-After` (seconds), wait that value instead, capped at 10 s.
- Sleep and jitter source are injectable so tests assert delays without real sleeping.
- After the last failed attempt the client returns an error value; it never raises to the adapter's caller.
- `POST` create-booking calls are retried only on 5xx/429/timeout/connection error, same budget.
- Authorization header value is never logged.

## Task 6 — Cal.com adapter (API v2)
Scenarios: `20-acceptance/AC-006-calcom-adapter.md`
- `CalcomCalendarGateway` implements `CalendarGateway`; bearer auth with the value of the env var named by
  `calendar.api_key_env` (read at build time).
- `list_free_slots` calls the Cal.com v2 slots endpoint once per staff `event_type_id` in range, parses
  slots into `Slot(start, start + slot_length, staff_id)` as timezone-aware UTC datetimes.
- `book` calls Cal.com v2 create-booking with the staff's `event_type_id`, slot start (UTC),
  attendee name/email from Task 4, attendee time zone = tenant `timezone`, and the notes; success ⇒
  `Ok(<booking uid>)`.
- Slot-unavailable response (per Task 1 record) ⇒ `Err` kind `SLOT_TAKEN`.
- Any other failure (non-retryable 4xx, exhausted retries, unparsable body) ⇒ `Err` kind `UNAVAILABLE`
  with a static `detail` that contains no upstream body text; full upstream body logged server-side with
  the Authorization header masked.
- No exception escapes either method.

## Task 7 — Calendly adapter (API v2)
Scenarios: `20-acceptance/AC-007-calendly-adapter.md`
- `CalendlyCalendarGateway` implements `CalendarGateway`; bearer auth from `calendar.api_key_env`.
- `list_free_slots` calls `GET /event_type_available_times` per staff `event_type_id`; ranges longer than
  7 days are split into consecutive ≤7-day windows (Calendly limit), results concatenated without duplicates.
- `book` calls `POST /invitees` with `event_type` (staff URI), `start_time` (UTC ISO-8601),
  `invitee` {name, email (Task 4), timezone = tenant `timezone`}; 201 ⇒ `Ok(<invitee uri>)`.
- The customer phone is never sent to Calendly (decision 2026-11-26; Calendly texts that number):
  no `text_reminder_number`, no `questions_and_answers`/notes/location carrying it, and the phone digits
  appear in the request body only inside the synthetic `invitee.email`.
- Slot-unavailable response (per Task 1 record) ⇒ `Err` `SLOT_TAKEN`; "event type requires payment" 400 and
  every other failure ⇒ `Err` `UNAVAILABLE` with static detail, no upstream text; full body logged masked.
- No exception escapes either method.

## Task 8 — Factory registration, example config, docs
Scenarios: `20-acceptance/AC-008-registration-docs.md`
- Default `CalendarProviderFactory` registers `calcom` and `calendly` (one `register` call each);
  spec 003's "every schema-accepted provider is registered" check stays green.
- Building a `calcom`/`calendly` gateway whose `api_key_env` is unset is already a startup
  `TenantConfigError` (spec 003 loader); the builder reads the value once.
- `config/tenants/example.yml` documents (as comments) a `calcom` and a `calendly` calendar block,
  including `booking_email_domain` and per-staff `event_type_id`; the active block stays `in_memory` so it validates.
- README states: Cal.com and Calendly supported; customer emails are synthetic
  (`<digits>@<booking_email_domain>`; real phone in Cal.com booking notes only, never sent to Calendly;
  confirmations via WhatsApp);
  Calendly Free allows one event type, so multi-staff tenants need a paid Calendly plan; Booksy unsupported.

## Open questions (non-blocking)
1. `BookingService` still books "next available, any staff"; letting the customer choose staff is left to the
   flow specs (005/006/007). Default: no service change here beyond compiling.
2. Synthetic-domain mailbox: whether `booking_email_domain` must receive mail (provider confirmation emails)
   is an ops concern; default: not handled in this spec.
