# 002 — Bilingual emergency keywords and backend-sourced booking success rate

Follow-up to spec 001 (archived at `docs/changes/001-bilingual-demo-receptionist.md`),
from leads found in the live E2E pass on PR #6.

## Design decision (human review, 2026-11-24)

Keyword matching alone is brittle. Emergency detection is two layers:

1. **Primary — the voice agent's AI decides.** The voice platform's agent
   already understands the conversation and already sends `urgency`. It must
   also send a structured `gasLeakSuspected` boolean (in the call-outcome
   payload the backend receives), defined in the agent's function schema. The
   backend trusts it: `gasLeakSuspected: true` → emergency + the existing
   bilingual safety instruction, in any language or phrasing. The field is
   optional; absent means "not reported", never an error (older agents keep
   working).
2. **Backstop — bilingual keyword rules** (Problem 1 below) stay as a small
   deterministic safety net for when the AI misses or mislabels a gas leak.
   Either layer alone is enough to flag the emergency.

Also decided at review:
- Report field name: `callsWithoutOutcome` (accepted).
- A `/outcome` that arrives after the end-of-call webhook leaves that call
  without a backend outcome; back-filling is out of scope (accepted).
- No existing database to preserve: no migration tooling.
- The keyword backstop matches the listed phrases (plus case/accent
  normalisation) only; broader understanding is the AI layer's job.

## Problem 1 — emergency detection only understands English

The product is bilingual (EN/ES), but `app/domain/urgency.py` only matches English
phrases. A Spanish caller saying "huele a gas en la casa" is classified
`isEmergency: false` with no safety instruction — a safety gap. Common English
variants are missed too ("gas leak", "smells like gas", "leaking gas").

What I want:

- Gas-smell detection that also triggers the existing bilingual safety
  instruction for Spanish phrasings ("huele a gas", "olor a gas", "fuga de gas",
  "escape de gas") and the missing English ones ("gas leak", "smells like gas",
  "smell gas", "leaking gas").
- Spanish equivalents for the other emergency keywords: active leak
  ("fuga activa", "se está saliendo el agua"), flooding ("inundación",
  "se inundó", "inundado"), no water ("sin agua", "no hay agua"), and no AC in
  heat ("no tengo aire", "sin aire acondicionado" together with heat words
  "calor", "caliente").
- Matching is case- and accent-insensitive ("inundacion" == "inundación").
- Detection runs on the problem description regardless of the caller's declared
  language (callers mix languages).
- No false positives on near misses: "gas" alone (e.g. "gas bill", "gasolina")
  is not an emergency; "sin cuenta" must not match "sin aire"-style rules.
- Keep it a pure domain function; the keyword lists live in one place.

## Problem 2 — booking success rate trusts the vendor

The cost report's booking success rate is computed from the outcome the voice
vendor reports in the end-of-call webhook. If the vendor says "booked" but the
backend's own booking returned NOT_BOOKED, the report still counts it as a
success (seen in E2E run C: rate 1.0 with every booking NOT_BOOKED).

What I want:

- The success rate is computed from the backend's own recorded booking outcome
  (BOOKED / NOT_BOOKED from `/v1/calls/{id}/outcome`), not the vendor-reported
  field.
- Calls with an end-of-call event but no backend outcome are counted separately
  (like `callsWithoutCost`) and excluded from the rate's denominator.
- HTTP report and CLI report keep showing identical numbers (one mapper).

## Out of scope

- Languages other than English and Spanish.
- Backend-side ML/LLM classification (the AI judgement lives in the voice agent, not the backend).
- Writing the vendor-console agent prompt itself (the backend only defines and accepts the field).
- Changing the safety instruction text.
