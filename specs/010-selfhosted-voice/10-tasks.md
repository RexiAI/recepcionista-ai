# 010 — Self-hosted voice AI: tasks

Source: `00-informal.md`. Builds on spec 003 (tenant YAML, `plan` block, `VoiceProviderFactory`),
spec 004 (`CalendarGateway` providers), spec 006 (missed-call → WhatsApp follow-up), research
`docs/research/voz-ia-self-hosted.md` (option B). Stack: Python / FastAPI, pydantic v2. Scope amended 2026-11-27 (see `00-informal.md` §Decisions, during build).
Vendor SDKs (Pipecat, Deepgram, DeepSeek, Groq, Google TTS, Twilio) live only in
`app/adapters/voice/selfhosted/`; domain/services depend on ports. Tests use fakes for every vendor;
no test performs network I/O.

## Task 1 — Verify unverified facts (research addendum)
Scenarios: `20-acceptance/AC-001-verify-unverified-facts.md`
- `docs/research/voz-ia-self-hosted.md` gains a section `## Verificación spec 010` containing:
  the exact DeepSeek model id used, with official source URL and check date (YYYY-MM-DD);
  a measured DeepSeek TTFT p50 and p95 in ms with sample size ≥ 20 and date; the Twilio inbound per-minute
  price for a Spanish number, with source URL and date, or the literal `NO PUBLICADO` plus the source checked.
- The DeepSeek model id in `config/tenants/example.yml` equals the one recorded in that section.
- If measured TTFT p95 > 800 ms, `example.yml` documents the `groq` LLM option in a comment (Task 4).

## Task 2 — YAML schema accepts `voice.provider: selfhosted`
Scenarios: `20-acceptance/AC-002-selfhosted-schema.md`
- `voice.provider` ∈ {`in_memory`, `selfhosted`}.
- `voice.provider: selfhosted` requires a `voice.selfhosted` block (frozen, `extra="forbid"` at every level):
  - `telephony`: `provider` ∈ {`twilio`}; `account_sid_env`, `auth_token_env`.
  - `stt`: `provider` ∈ {`deepgram`}; `model` non-empty string; `api_key_env`.
  - `llm`: `provider` ∈ {`deepseek`, `groq`}; `model` non-empty string; `api_key_env`.
  - `tts`: `provider` ∈ {`google`}; `voices` mapping with keys exactly `es` and `en` → non-empty voice names;
    `credentials_env`.
  - `first_response_budget_ms`: integer ≥ 1, default 1500.
- `voice.selfhosted` present with `voice.provider: in_memory` ⇒ error on `voice.selfhosted`;
  missing with `selfhosted` ⇒ error on `voice.selfhosted`.
- Secrets only via `*_env` fields (spec 003 rule; loader checks env vars are set). Any key holding a literal
  secret value (e.g. `api_key`) is rejected as unknown key.
- Zadarma/SIP is not accepted (`telephony.provider: zadarma` ⇒ error on `voice.selfhosted.telephony.provider`).

## Task 3 — `selfhosted` registered in the voice factory
Scenarios: `20-acceptance/AC-003-voice-factory-registration.md`
- Default `VoiceProviderFactory` registers `selfhosted` via one `register` call; builder returns a
  `SelfHostedVoicePlatform` implementing `VoicePlatform`, vendor name `selfhosted`.
- Webhook vendor map includes `selfhosted`; `normalize_end_of_call` maps the platform's end-of-call payload
  (`call_id`, `called_number`, `duration_seconds`, `detected_languages`, `outcome`, `ended_at`) to `EndOfCallEvent`;
  missing/invalid field ⇒ `VoiceParseError` naming the field ⇒ 400 `INVALID_PAYLOAD`.
- Authorized change (human, 2026-11-27): merged spec-003 test AC-008-05
  (`test_ac_008_05_vendor_map_holds_only_in_memory`) asserts the vendor map equals `{"in_memory", "selfhosted"}`.
  Test name and scenario ID unchanged; intent (no Retell/Vapi) preserved; the PR body records the change.

## Task 4 — Swappable LLM provider (DeepSeek default, Groq fallback)
Scenarios: `20-acceptance/AC-004-llm-provider-swap.md`
- An `LlmProviderRegistry` maps `deepseek` and `groq` to client builders; selection by
  `voice.selfhosted.llm.provider`. No `if`/`elif`/`match` over provider names.
- DeepSeek requests disable thinking (request explicitly sets thinking/reasoning off as the DeepSeek API defines,
  per the model id recorded in Task 1) and include the tool definitions from Task 5.
- Switching provider requires only a YAML change (no code change); both builders consume the same tool definitions.

## Task 5 — Booking tools via function calling
Scenarios: `20-acceptance/AC-005-booking-tools.md`
- Two tools exposed to the LLM: `find_slots(date_from, date_to)` and `book_slot(slot_id, caller_name, caller_phone)`.
- `find_slots` calls the tenant's `CalendarGateway.list_free_slots` and returns at most `slots.max_options` slots
  within `slots.booking_horizon_days`; dates are interpreted in tenant `timezone`.
- `book_slot` calls the tenant's `CalendarGateway.book`; a `slot_id` not returned by a prior `find_slots` in the
  same call ⇒ tool result error `UNKNOWN_SLOT`, no booking.
- Calendar `Err` results are returned to the LLM as a tool error result (code), never raised.
- Unknown tool name ⇒ tool error result `UNKNOWN_TOOL`. Malformed arguments ⇒ `INVALID_ARGUMENTS`.
- Same `slot_id` booked twice in one call ⇒ second returns the first booking, `CalendarGateway.book` called once.

## Task 6 — Languages and disclosure
Scenarios: `20-acceptance/AC-006-language-disclosure.md`
- Supported conversation languages: `es` (es-ES and LatAm variants) and `en`.
- The first bot utterance of every call is the existing disclosure text (`app/domain/disclosure.py`) in the
  language of tenant `locale`, before any other content.
- TTS voice for a turn = `tts.voices[<language of the turn>]`; STT detected language `es-*` ⇒ `es`, `en-*` ⇒ `en`;
  any other detected language ⇒ continue in the tenant locale language.

## Task 7 — Monthly voice minute usage per tenant
Scenarios: `20-acceptance/AC-007-minute-usage.md`
- `VoiceUsageStore` port + persistent adapter recording, per (`tenant_id`, month `YYYY-MM`), total used seconds.
- Month is the calendar month of call start in tenant `timezone`.
- At end of call, `duration_seconds` is added (idempotent per `call_id`: the same call is never counted twice).
- `remaining_seconds(tenant, now) = plan.voice_minutes_per_month * 60 − used_seconds`, floored at 0.

## Task 8 — Inbound call routing (Twilio) with minute-limit fallback
Scenarios: `20-acceptance/AC-008-inbound-routing.md`
- Extends the existing `POST /v1/webhooks/twilio/voice` route (no new route). For a tenant whose
  `voice.provider` is `selfhosted`, the Twilio signature (`X-Twilio-Signature`) is validated with the token from that
  tenant's `voice.selfhosted.telephony.auth_token_env`, before any side effect; invalid ⇒ 403, no side effect.
- Tenant resolved by called number (`To`); unknown ⇒ 404 `UNKNOWN_TENANT`.
- `remaining_seconds > 0` at call start ⇒ TwiML `<Connect><Stream>` to the URL in env
  `RECEPTIONIST_VOICE_MEDIA_STREAM_URL`. If that env var is unset or empty and minutes remain ⇒ 503
  `MEDIA_STREAM_NOT_CONFIGURED`, no TwiML stream. (The env var is not required when minutes are exhausted.)
- `remaining_seconds == 0` ⇒ TwiML that does not connect the AI (`<Reject/>`), and the call is handed to the
  spec-006 missed-call → WhatsApp follow-up flow (idempotent per call SID); that follow-up counts against
  `plan.whatsapp_followups_per_month` through spec 006's own enforcement (not re-implemented here). This overrides spec 006's
  "AI voice tenants never get this" for this exhausted-quota case only.
- A call that started with remaining minutes is not cut when the quota runs out mid-call (010 contains no
  quota-based hang-up path).

## Task 9 — End-of-call: call log, owner notification, latency
Scenarios: `20-acceptance/AC-009-end-of-call.md`
- End of a selfhosted call produces the same `CallLogEntry` and owner notification as the existing end-of-call
  handling (same service path, vendor `selfhosted`), and adds the duration to usage (Task 7).
- First-response latency (caller speech end → first bot audio frame) is reported per call through a
  `record_first_response(tenant_id, call_id, ms)` service function (the spec-011 media pipeline calls it) and logged as a
  structured field `first_response_ms`; above `first_response_budget_ms` ⇒ a WARNING log with tenant and call id.
- No secret value appears in any log record.

## Authorized changes to merged tests (human, 2026-11-27)
1. Spec 003 `test_ac_008_05_vendor_map_holds_only_in_memory` (AC-008-05): expected vendor map becomes
   `{"in_memory", "selfhosted"}`; name and ID kept (Task 3).
2. Spec 005 `test_s005_wrong_password_never_authenticates` (property test): add `deadline=None`
   (Argon2 timing flake under load); assertion unchanged.
No other merged test may be changed.

## Out of scope
- Real-time media pipeline (Pipecat orchestration, Deepgram streaming STT, Google TTS over Twilio Media Streams)
  → new spec 011. Here, STT/TTS exist only as config (Task 2) and as ports/pure policy functions (Task 6, Task 9)
  tested with fakes.
- Zadarma + SIP telephony.

## Open questions
None. Resolved 2026-11-25 (human, "todo ok", see `00-informal.md` §Decisions): 010 overrides 006 only for the
exhausted-minutes case (Task 8); quota checked only at call start, in-progress calls never cut (Task 8); month in
tenant timezone, exact seconds, no rounding (Task 7); fallback follow-up counts against
`plan.whatsapp_followups_per_month`, enforced by spec 006 (Task 8); no minutes left ⇒ `<Reject/>` ⇒ WhatsApp
follow-up (Task 8).
