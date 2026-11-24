# 002 — Tasks

Follow-up to spec 001 (`docs/changes/001-bilingual-demo-receptionist.md`).
Stack: Python/FastAPI, tier `mvp`. Scenario IDs: `AC-002-NN`.

## Task 1 — Accent- and case-insensitive text normalization

Scope: `app/domain/urgency.py` (pure domain, no I/O).

- The problem description is normalized before matching: lowercased, whitespace runs
  collapsed to one space, and diacritics removed (Unicode NFKD decomposition with
  combining marks dropped), so `"INUNDACIÓN"`, `"inundación"` and `"inundacion"` all
  normalize to `inundacion`.
- `ñ` handling follows the same NFKD rule (becomes `n`); keyword lists are written in
  normalized form.
- Normalization is applied to the description only; it does not alter any value
  returned in `Classification`.
- Scenarios: `20-acceptance/AC-002-normalization.md`.

## Task 2 — Bilingual gas-smell detection with safety instruction

Scope: `app/domain/urgency.py`.

- Gas-smell phrases (matched on the normalized description, word-bounded):
  - existing: `gas smell`, `smell gas`, `smell of gas`
  - added English: `gas leak`, `smells like gas`, `smell gas`, `leaking gas`
  - added Spanish: `huele a gas`, `olor a gas`, `fuga de gas`, `escape de gas`
- A gas-smell match yields `is_emergency=True` and
  `safety_instruction == SAFETY_INSTRUCTION` (text unchanged from spec 001).
- The word `gas` alone, `gas bill`, and `gasolina` produce no gas match
  (`safety_instruction is None`; not an emergency unless another rule hits).
- Detection ignores the caller's declared language (`CallerDetails.language`): the same
  description classifies identically whether declared EN or ES.
- Scenarios: `20-acceptance/AC-002-gas-smell.md`.

## Task 3 — Spanish equivalents for the other emergency keywords

Scope: `app/domain/urgency.py`.

- Emergency (no safety instruction) when the normalized description contains, word-bounded:
  - active leak: `active leak`, `fuga activa`, `se esta saliendo el agua`
  - flooding: `flooding`, `inundacion`, `se inundo`, `inundado`
  - no water: `no water`, `sin agua`, `no hay agua`
- No-AC-in-heat: emergency only when a no-AC phrase AND a heat word are both present.
  - no-AC phrases: `no ac`, `no a/c`, `no tengo aire`, `sin aire acondicionado`
  - heat words: `heat`, `hot`, `calor`, `caliente`
  - Either list may combine with the other language's list (mixed-language callers).
- A no-AC phrase without a heat word is not an emergency; a heat word alone is not.
- Near misses do not match: `sin cuenta` (and `no account`) never satisfy a no-AC or
  no-water rule.
- Declared `EMERGENCY_NOW` urgency still forces `is_emergency=True` (unchanged).
- Scenarios: `20-acceptance/AC-002-spanish-keywords.md`.

## Task 4 — Keyword lists in one place

Scope: `app/domain/urgency.py`.

- Every keyword/phrase from tasks 2-3 is defined in exactly one module-level constant
  set in `app/domain/urgency.py`; no other module under `app/` contains these phrases
  (checkable with `grep -rn "huele a gas\|inundacion" app/` returning only `urgency.py`).
- `classify_urgency` remains a pure function: no imports from `app.repositories`,
  `app.services`, `app.api`, or any I/O module.
- No dedicated scenario file (structural criterion, checked by the Verifier by reading
  code); behaviour is covered by AC-002 gas-smell and spanish-keywords scenarios.

## Task 5 — Record the backend booking outcome on the call log

Scope: `app/domain/call_log.py`, `app/models/call_log.py`,
`app/repositories/sqlite_call_log.py`, end-of-call webhook handling.

- `CallLogEntry` gains `backend_outcome: CallOutcome | None`.
- When the end-of-call event is logged, `backend_outcome` is taken from the
  `CallResult.status` stored by `/v1/calls/{id}/outcome` for the same call id
  (via the existing `CallSessionStore`); if none is stored, it is `None`.
- The vendor-reported `outcome` field is still persisted unchanged.
- The SQLite row stores `backend_outcome` as a nullable column; round-trip through
  `SqliteCallLogStore.add` / `list_all` preserves `BOOKED`, `NOT_BOOKED`, and `None`.
- Scenarios: `20-acceptance/AC-002-backend-outcome.md`.

## Task 6 — Success rate from backend outcome

Scope: `app/services/report.py`, `app/schemas/reports.py`.

- `booking_success_rate = count(backend_outcome == BOOKED) /
  count(backend_outcome is not None)`; `0.0` when the denominator is 0.
- The vendor-reported `outcome` field is not read by the rate computation.
- New field `calls_without_outcome: int` (JSON alias `callsWithoutOutcome`) =
  count of entries with `backend_outcome is None`.
- `calls` still counts every entry.
- `CostReportOut.from_report` is the only mapper; `GET` report endpoint and CLI both
  render it, so both show `callsWithoutOutcome` and the same `bookingSuccessRate`.
- Scenarios: `20-acceptance/AC-002-success-rate.md`.

## Task 7 — Structured `gasLeakSuspected` from the voice agent (primary layer)

Scope: `app/schemas/calls.py` (`CallerDetailsIn`), `app/domain/caller.py`
(`CallerDetails`), `app/domain/urgency.py` (`classify_urgency`).

- `CallerDetailsIn` accepts optional `gasLeakSuspected` (Python `gas_leak_suspected`),
  type `bool | None`, default `None`; mapped by `to_domain()` onto a new
  `CallerDetails.gas_leak_suspected: bool | None = None`.
- Absent field → `None`; request is accepted (no 422) and behaves exactly as before.
- A value Pydantic cannot coerce to bool (e.g. `"maybe"`, `42`, `{}`) → HTTP 422 via
  the existing request-validation path; no booking or notification side effect runs.
- `classify_urgency`: `gas_leak_suspected is True` → `is_emergency=True` and
  `safety_instruction == SAFETY_INSTRUCTION`, regardless of problem text, declared
  language, or declared urgency.
- `False` or `None` → classification falls back to the keyword backstop (tasks 1-3);
  `False` does NOT suppress a keyword hit (either layer alone flags the emergency).
- `/v1/calls/{id}/outcome` response carries `isEmergency: true` and the safety
  instruction when `gasLeakSuspected: true` is sent.
- Scenarios: `20-acceptance/AC-002-gas-leak-flag.md` (AC-002-35 to AC-002-41).

## Resolved decisions (human review 2026-11-24)

1. Field name `callsWithoutOutcome` — accepted.
2. `/outcome` posted after the end-of-call webhook keeps `backend_outcome=None`;
   no back-fill — accepted.
3. No existing database to preserve; no migration tooling — accepted.
4. Keyword backstop matches only the listed phrases (plus normalization); e.g. bare
   `fuga` or `fuga de agua` is not an emergency — accepted.
5. Emergency detection is two layers: `gasLeakSuspected` (primary, trusted) and the
   keyword rules (backstop). Either alone flags the emergency.
