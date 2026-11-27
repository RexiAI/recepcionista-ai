# 010-selfhosted-voice

> Spec pipeline archive. Original source: `specs/010-selfhosted-voice/` (deleted by this script).
> Archived: 2026-11-27

## Original ask

# 010 — Self-hosted voice AI (replaces Retell/Vapi)

## Why
Retell/Vapi cost ≈0.107 €/min, which makes Spanish plans (30–60 €/month) impossible.
Research (`docs/research/voz-ia-self-hosted.md`) shows a hybrid self-hosted stack at ≈0.017–0.037 €/min.

## What
- New voice provider `selfhosted` registered in the voice factory (spec 003) and accepted by the YAML schema.
- Stack (option B of the research): Pipecat orchestration on our VPS; STT Deepgram Nova-3 (streaming, multi-language);
  LLM DeepSeek API (thinking disabled, function calling for slot lookup + booking via the tenant calendar provider);
  TTS Google Neural2; telephony Twilio Media Streams for MVP. Zadarma + SIP is a later step.
- Languages: Spanish (Spain + LatAm) and English; disclosure of AI/recording at call start (existing disclosure rules).
- Latency budget: first response < 1.5 s; if DeepSeek TTFT > 800 ms, LLM provider must be swappable (Groq fallback) via YAML.
- Per-tenant voice minute limit from the tenant plan (spec 003 `plan`); when exceeded, calls fall back to
  missed-call → WhatsApp follow-up instead of AI voice. Minutes tracked per tenant per month.
- Secrets (DeepSeek, Deepgram, Google, Twilio) via env references only.
- End-of-call: same call log + owner notification as today.

## Unverified (must be checked in the first task)
DeepSeek model name and TTFT; Twilio inbound per-minute price for Spain.

## Decisions (human, 2026-11-25 "todo ok")
- 010 overrides 006 only for exhausted-minutes case (approved).
- Limit checked only at call start; never cut a call in progress. Month in tenant timezone, exact seconds.
- Fallback follow-up counts against `plan.whatsapp_followups_per_month` (enforced by 006).
- No minutes left ⇒ `<Reject/>` (missed call) ⇒ WhatsApp follow-up.

## Decisions (human, 2026-11-27, during build)
- Authorized change of merged spec-003 test AC-008-05 (`test_ac_008_05_vendor_map_holds_only_in_memory`): expected
  vendor map becomes `{"in_memory", "selfhosted"}` (intent preserved: no Retell/Vapi). Name/ID kept; PR body records it.
- Authorized: merged spec-005 property test `test_s005_wrong_password_never_authenticates` gets `deadline=None`
  (Argon2 timing flake under load); assertion unchanged.
- Scope: 010 delivers config, ports, DeepSeek LLM client, booking tools, minute tracking, Twilio routing and fallback,
  all tested with fakes. The real-time media pipeline (Pipecat + Deepgram STT + Google TTS over Twilio Media Streams)
  is a NEW spec 011, not part of 010.
- Approved deviations: extend existing `/v1/webhooks/twilio/voice` route; per-tenant `telephony.auth_token_env`;
  `RECEPTIONIST_VOICE_MEDIA_STREAM_URL` (503 when unset and minutes remain).

## Tasks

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

## Acceptance scenarios

## AC-001-01 — Research addendum present
## AC-001-02 — Example config uses the verified model id
## AC-002-01 — Valid selfhosted tenant accepted
## AC-002-02 — selfhosted without block rejected
## AC-002-03 — Block with in_memory rejected
## AC-002-04 — Unsupported LLM provider rejected
## AC-002-05 — Groq LLM accepted
## AC-002-06 — Zadarma telephony rejected
## AC-002-07 — Literal secret rejected
## AC-002-08 — Missing TTS language voice rejected
## AC-002-09 — Budget zero rejected
## AC-002-10 — Unset secret env var fails startup
## AC-003-01 — Factory builds selfhosted platform
## AC-003-02 — End-of-call payload normalized
## AC-003-03 — Missing called_number rejected
## AC-004-01 — DeepSeek selected from YAML
## AC-004-02 — Groq selected from YAML
## AC-005-01 — find_slots returns limited free slots
## AC-005-02 — find_slots clamps to booking horizon
## AC-005-03 — book_slot books a found slot
## AC-005-04 — Unknown slot rejected
## AC-005-05 — Calendar error returned to LLM
## AC-005-06 — Duplicate booking idempotent
## AC-005-07 — Unknown tool
## AC-005-08 — Malformed arguments
## AC-006-01 — Spanish disclosure first
## AC-006-02 — English disclosure first
## AC-006-03 — LatAm Spanish maps to es
## AC-006-04 — Unsupported language falls back to locale
## AC-007-01 — Duration accumulates
## AC-007-02 — Same call counted once
## AC-007-03 — Month in tenant timezone
## AC-007-04 — Remaining seconds
## AC-007-05 — Remaining floored at zero
## AC-008-01 — Quota available connects AI
## AC-008-02 — Quota exhausted falls back to WhatsApp follow-up
## AC-008-03 — Fallback idempotent
## AC-008-04 — Invalid signature
## AC-008-05 — Unknown called number
## AC-008-06 — Call not cut mid-call
## AC-008-07 — Media stream URL unset while minutes remain
## AC-009-01 — Call log and owner notification
## AC-009-02 — Latency within budget logged
## AC-009-03 — Latency over budget warns
## AC-009-04 — No secrets in logs

## Verification

# 25 — Verification: 010-selfhosted-voice

Attempt 1, phase 1 (full run). Mode: full. SPEC_LOOP_COUNT=0 SPEC_PHASE1_RETRIES=0 SPEC_PHASE2_RETRIES=0.
Worktree: /tmp/opencode/ra-010, branch spec/010-selfhosted-voice. Working tree carries the uncommitted spec-010 implementation (expected pre-PR; .standards bumped to 4c9d350 intentionally).

**Verdict: PASS** — every gate ran, exit 0, no FAIL findings. Failing gate IDs: none. WARNs flagged to the Architect (below).

## Evidence: scenario traceability

command: .standards/scripts/check-scenario-traceability.sh --spec 010-selfhosted-voice --json
exit: 0
at: 2026-11-27T09:32:35Z

{
  "checks": [1, 2],
  "passes": ["AC-001-01 — traced to a test", "AC-001-02 — traced to a test", "AC-002-01 — traced to a test", "AC-002-02 — traced to a test", "AC-002-03 — traced to a test", "AC-002-04 — traced to a test", "AC-002-05 — traced to a test", "AC-002-06 — traced to a test", "AC-002-07 — traced to a test", "AC-002-08 — traced to a test", "AC-002-09 — traced to a test", "AC-002-10 — traced to a test", "AC-003-01 — traced to a test", "AC-003-02 — traced to a test", "AC-003-03 — traced to a test", "AC-004-01 — traced to a test", "AC-004-02 — traced to a test", "AC-005-01 — traced to a test", "AC-005-02 — traced to a test", "AC-005-03 — traced to a test", "AC-005-04 — traced to a test", "AC-005-05 — traced to a test", "AC-005-06 — traced to a test", "AC-005-07 — traced to a test", "AC-005-08 — traced to a test", "AC-006-01 — traced to a test", "AC-006-02 — traced to a test", "AC-006-03 — traced to a test", "AC-006-04 — traced to a test", "AC-007-01 — traced to a test", "AC-007-02 — traced to a test", "AC-007-03 — traced to a test", "AC-007-04 — traced to a test", "AC-007-05 — traced to a test", "AC-008-01 — traced to a test", "AC-008-02 — traced to a test", "AC-008-03 — traced to a test", "AC-008-04 — traced to a test", "AC-008-05 — traced to a test", "AC-008-06 — traced to a test", "AC-008-07 — traced to a test", "AC-009-01 — traced to a test", "AC-009-02 — traced to a test", "AC-009-03 — traced to a test", "AC-009-04 — traced to a test"],
  "fails": []
}

Reconciliation: 45 scenario headings in 20-acceptance/ (AC-001..AC-009, incl. AC-008-07) = 45 passes, 0 fails — matches the Specifier's count of 45.
Collision check (IDs shared with archived specs): every one of the 45 IDs has a `test_s010_ac_NNN_NN` test (grep of `def test_s010_` names: all 45 present). Two extra s010 test names, `test_s010_ac_001_03_slow_ttft_documents_the_groq_option` and `test_s010_ac_004_03_no_provider_branching_in_selection`, carry IDs with no scenario in 20-acceptance/; they trace to 10-tasks.md Task 1 bullet "If measured TTFT p95 > 800 ms … groq" and Task 4 bullet "Switching provider requires only a YAML change". WARN (naming), not a FAIL.

## Evidence: full test suite

command: uv run pytest -q
exit: 0
at: 2026-11-27T09:24:47Z
Test-run hash: 63c30555476a00a8d4bf2e6cda22bdf34c7b8f6ce0a86089c95520e221350081

SUMMARY: mode=run exit=0 signal=0 log_lines=17 log=/tmp/pipeline/010-verifier-suite.log
Pre-run hash identical (63c30555…0081) — tree unchanged during run.
Real count (re-run with summary line, `uv run pytest -o addopts="" -q -p no:warnings`, exit 0, 2026-11-27T09:31:38Z): `786 passed in 120.73s (0:02:00)` — 0 failed, 0 skipped. Claim "786 green" confirmed.
full log: §Raw log: full test suite

## Evidence: complexity gate

command: uv run ruff check --select C901 <36 changed/new app/*.py files vs origin/main> (pyproject: mccabe max-complexity = 6)
exit: 0
at: 2026-11-27T09:31:38Z

All checks passed!

command: uv run ruff check .
exit: 0
at: 2026-11-27T09:31:38Z

All checks passed!

command: uv run bandit -q -r app/
exit: 0
at: 2026-11-27T09:31:38Z

(no output — no issues)

command: uv run mypy app
exit: 0
at: 2026-11-27T09:31:39Z

Success: no issues found in 119 source files

## Evidence: design-principles gate

command: .standards/scripts/check-code-principles.sh --json
exit: 0
at: 2026-11-27T09:31:39Z

{"tier":"mvp","gates":["complexity","dry","yagni","solid","component-per-file","property-tests","comments","naming","null-discipline"],"fails":[], "warns":[84 entries]}
FAIL lines: none.
WARN lines on files changed/added by spec 010 (verbatim):
WARN: Cyclomatic complexity >6 (python): ./app/services/booking_tools.py:107:121:_find_slots:CC=8 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Cyclomatic complexity >6 (python): ./app/core/tenant_config.py:255:263:_routing_problems:CC=8 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Cyclomatic complexity >6 (python): ./app/adapters/voice/selfhosted/llm.py:104:118:build:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: SRP: possible god file (python) — ./app/services/voice_session.py: 176 lines, 16 methods (split by responsibility)
WARN: SRP: possible god file (python) — ./app/core/tenant_config.py: 304 lines, 18 methods (split by responsibility)
WARN: SRP: possible god file (python) — ./app/core/tenant_factories.py: 145 lines, 18 methods (split by responsibility)
WARN: SRP: possible god file (python) — ./app/domain/ports.py: 102 lines, 16 methods (split by responsibility)
WARN: LSP: 5 isinstance checks in one file (python) — ./app/services/booking_tools.py (suggests broken substitutability or type dispatch)
WARN: Naming: more than three parameters (__init__) (./app/adapters/voice/selfhosted/llm.py:28)
WARN: Naming: more than three parameters () (./app/adapters/voice/selfhosted/llm.py:68)
WARN: Naming: more than three parameters (_check_signature) (./app/api/routers/twilio_webhooks.py:59)
WARN: Naming: more than three parameters (_check_signature) (./app/api/routers/twilio_webhooks.py:105)
WARN: Naming: more than three parameters (Factories) (./app/core/tenant_factories.py:136)
WARN: Naming: more than three parameters () (./app/core/tenant_loader.py:19)
WARN: Naming: more than three parameters (send_buttons) (./app/domain/ports.py:60)
WARN: Naming: more than three parameters (send_list) (./app/domain/ports.py:62)
WARN: Naming: more than three parameters (record_call) (./app/domain/ports.py:100)
WARN: Naming: more than three parameters (record_call) (./app/repositories/voice_usage.py:18)
WARN: Naming: more than three parameters (_add_seconds) (./app/repositories/voice_usage.py:36)
WARN: Naming: more than three parameters (_book) (./app/services/booking_tools.py:141)
WARN: Naming: more than three parameters (record_first_response) (./app/services/first_response.py:43)
WARN: Naming: more than three parameters (report_first_response) (./app/services/first_response.py:49)
WARN: Naming: more than three parameters (should_connect) (./app/services/selfhosted_inbound.py:27)
WARN: Naming: more than three parameters (handle) (./app/services/selfhosted_inbound.py:31)
(Remaining 62 WARNs are on files untouched by this spec.) Note: heuristic CC WARNs (_find_slots CC=8, _routing_problems CC=8, llm build CC=7) are contradicted by the real linter (ruff mccabe max 6, exit 0); per ADR 0006 the heuristic is warn-phase. Flagged to Architect.
Property tests: 5 `@given` properties in tests/property/test_s010_selfhosted_properties.py (claim "5 properties" confirmed).

## Evidence: scenario-to-behavior spot check

command: manual read of scenario vs test assertions (AC-008-07, AC-005-06), both tests passed in the suite run above
exit: 0
at: 2026-11-27T09:33:00Z

AC-008-07 (remaining 400 s, media URL unset → 503 MEDIA_STREAM_NOT_CONFIGURED, no <Stream>): test_s010_ac_008_07 sets media_url=None, uses 5000 of 5400 s (90 min plan → 400 s remaining), asserts status 503, code MEDIA_STREAM_NOT_CONFIGURED, "<Stream" not in body. Matches Given/When/Then.
AC-005-06 (duplicate book_slot returns first booking, book called once): test_s010_ac_005_06 calls book_slot("s1") twice after find_slots, asserts first == second and len(calendar.booked) == 1. Matches.

## Finding: no unaccounted behavior

- Merged-test changes vs origin/main (`git diff --stat origin/main -- tests`): exactly 2 files, both authorized in 10-tasks.md §Authorized changes: tests/acceptance/test_s003_ac_008_remove_retell_vapi.py (AC-008-05 vendor map now {"in_memory","selfhosted"}) and tests/property/test_s005_admin_properties.py (`@settings(deadline=None)` on wrong-password property). No other merged test changed.
- Task 1 evidence: docs/research/voz-ia-self-hosted.md §Verificación spec 010 cites sources (api-docs.deepseek.com pricing + thinking_mode, twilio.com/en-us/voice/pricing/es), dates 2026-11-27, TTFT p50 507 ms / p95 752 ms n=24; Twilio ES inbound recorded as NO PUBLICADO. Secret-pattern grep (sk-, gsk_, AKIA, Twilio SID, 40+ char tokens) on doc and config/tenants/example.yml: no hits beyond a GitHub URL.
- No real media pipeline claimed: app/ has no Pipecat/Deepgram streaming/WebSocket implementation; only `SttVendor = Literal["deepgram"]` config, the env-supplied stream URL, and the 503 when unset — consistent with 10-tasks.md §Out of scope (→ spec 011).
- WARN: two s010 test names use non-scenario IDs (AC-001-03, AC-004-03); behavior traces to Task 1 / Task 4 bullets. Suggest renaming in a follow-up; not a gate failure.

## Gate summary

| Gate | Exit | Result |
|---|---|---|
| traceability | 0 | PASS (45/45) |
| test-suite | 0 | PASS (786 passed, 0 skipped) |
| complexity (ruff C901 ≤6, ruff, bandit, mypy) | 0 | PASS |
| design-principles | 0 | PASS (0 FAIL, WARNs flagged) |
| spot-check | — | PASS |
| unaccounted | — | PASS (1 naming WARN) |

Verdict: **PASS**. Failing gate IDs: none.

## Raw log: full test suite

command: uv run pytest -q
exit: 0
at: 2026-11-27T09:24:47Z

........................................................................ [  9%]
........................................................................ [ 18%]
........................................................................ [ 27%]
........................................................................ [ 36%]
........................................................................ [ 45%]
........................................................................ [ 54%]
........................................................................ [ 64%]
........................................................................ [ 73%]
........................................................................ [ 82%]
........................................................................ [ 91%]
..................................................................       [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/fastapi/testclient.py:1
  /tmp/opencode/ra-010/.venv/lib/python3.12/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html

## Post-PR CI check

Round 1 of max 3, phase 2. PR: https://github.com/RexiAI/recepcionista-ai/pull/18, head 2afafa0113ad5d203ca439675c51d818f0c6661b.

command: gh pr checks 18 --watch --interval 30; gh pr checks 18 --json name,state,bucket,workflow,link; gh run list --commit 2afafa0113ad5d203ca439675c51d818f0c6661b --json databaseId,workflowName,status,conclusion
exit: 0
at: 2026-11-27T09:37:51Z

| Check | Workflow | bucket | Result |
|---|---|---|---|
| Lint & Format | CI | pass | PASS |
| Typecheck | CI | pass | PASS |
| Unit Tests | CI | pass | PASS |
| Integration Tests | CI | pass | PASS |
| Contract Tests | CI | pass | PASS |
| Security Scan | CI | pass | PASS |
| security / CodeQL SAST | Security scans | pass | PASS |
| security / Trivy Filesystem Scan | Security scans | pass | PASS |
| Build & Release | CI | skipping | SKIPPED (not counted as pass; job runs on push to main only) |
| Docker Build & Push | CI | skipping | SKIPPED (not counted as pass; job runs on push to main only) |

Runs for head SHA: CI 45975073687 completed/success; Security scans 45975074038 completed/success.
Pending: 0. Failing check IDs: none. Last log excerpt: n/a (no failures).

Phase-2 verdict: **PASS** (round 1).

## Quality gates

# 30 — Report: 010-selfhosted-voice

Mode: full. Tier: mvp. Branch: spec/010-selfhosted-voice.

| Row | Value |
|---|---|
| Verifier verdict (carried forward) | PASS, attempt 1 (`25-verification.md`) |
| Mutation score | skipped — mvp tier (mutation testing is a production-tier gate) |
| Equivalent mutants | none (no mutation run) |
| Complexity summary (carried) | ruff C901 ≤6 PASS on 36 changed files; WARN-only CC>6 heuristics: `_find_slots` CC=8, `_routing_problems` CC=8, `llm.py build` CC=7; design-principles 0 FAIL, WARNs flagged |

## Evidence: mutation score

command: none — skipped, mvp tier
exit: 0
at: 2026-11-27T09:35:13Z

## Evidence: final test status

command: uv run pytest -q   (via scripts/agent-test-summary.sh --run /tmp/pipeline/010-mut-suite.log)
exit: 0
at: 2026-11-27T09:35:13Z
Test-run hash: 63c30555476a00a8d4bf2e6cda22bdf34c7b8f6ce0a86089c95520e221350081
Note: `test-run-reuse.sh --check` returned `RERUN hash-mismatch` (`fatal: Unable to hash .standards` — submodule); suite was therefore re-run. Pre- and post-run hash identical to the Verifier's (tree unchanged). Verifier's count: 786 passed.

## Remediation record

none — no BLOCK occurred. Verifier PASS at attempt 1 (phase 1, 0 retries; SPEC_PHASE1_RETRIES=0, SPEC_PHASE2_RETRIES=0).

## Scope and notes

- Real media pipeline is out of scope for this spec → spec 011.
- DeepSeek TTFT measured on a workstation, not the VPS: p50 507 ms / p95 752 ms.
- Follow-up: rename `test_s010_ac_001_03_slow_ttft_documents_the_groq_option` and `test_s010_ac_004_03_no_provider_branching_in_selection` — their IDs have no scenario in `20-acceptance/` (Verifier WARN, naming).

PR: https://github.com/RexiAI/recepcionista-ai/pull/18 (9 task commits + chore bump + test marker + 1 record commit)

## 40-deploy.md

# Deploy verification (stage 5c)

Repo classification: non-frontend (Python/FastAPI backend; no vercel.json, no package.json, no frontend framework dependency, no Vercel Git integration)
PR: https://github.com/RexiAI/recepcionista-ai/pull/18
Deploy URL: n/a
Build: skip
Health check: skip
E2E: skip
Timestamp: 2026-11-27T09:38:16Z
Phase-3 attempts: 0

Verdict: SKIPPED — Non-frontend repo — deploy verification not applicable

## 45-decisions.md

Condition: Pipeline mode for /tmp/opencode/ra-010/specs/010-selfhosted-voice
Options: lite, full
Chosen: full
Why: classifier: 15 named path(s) include 'app/adapters/voice/selfhosted/', outside docs/, specs/, *.md and scripts/
Reversibility: append a new entry with an explicit lite or full token
At: 2026-11-27T07:43:59Z

