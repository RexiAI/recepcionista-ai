# 011-voice-media-pipeline

> Spec pipeline archive. Original source: `specs/011-voice-media-pipeline/` (deleted by this script).
> Archived: 2026-11-27

## Original ask

# 011 — Real-time voice media pipeline (Pipecat)

## Why
Spec 010 built the self-hosted voice provider's config, DeepSeek LLM client, booking tools, minute tracking and Twilio
routing, all tested with fakes. No real audio flows yet: a real call has no speech in or out.

## What
- Pipecat pipeline served at `RECEPTIONIST_VOICE_MEDIA_STREAM_URL` (WebSocket) for Twilio Media Streams.
- STT: Deepgram Nova-3 streaming (multi-language ES/EN). TTS: Google Neural2 (ES/EN voices). LLM: the spec-010 DeepSeek client
  (thinking disabled) with the spec-010 booking tools. Barge-in supported.
- AI/recording disclosure spoken first (spec 010 disclosure rules).
- End of call reports usage to the spec-010 usage store and the existing end-of-call flow.
- Latency budget: first bot audio < 1.5 s after caller stops speaking; log per-stage latency.
- Secrets via env references only (Deepgram, Google). Pin Pipecat and extras via uv.
- Tests: pipeline wiring with fakes in CI; real-provider smoke tests marked `e2e`, skipped with reason when keys absent
  (per .standards/language-specific/python/TESTING.md §E2E).
- License check: Pipecat BSD-2 (docs/research/voz-ia-self-hosted.md).

## Decisions (human, 2026-11-27, human gate)
- D1, D2, D3 and the specifier's additions (signature check on WS handshake, 10 s start timeout, uninterruptible
  disclosure) approved.
- Env var names must NOT be tied to vendors. Swapping one provider must be a YAML change only:
  - YAML chooses provider per role: `voice.selfhosted.stt.provider`, `.tts.provider`, `.llm.provider`, `.telephony.provider`,
    each with its own `*_env` reference (existing spec-003 pattern: YAML names the env var, never the secret).
  - Default/example env var names are role-based, vendor-neutral: `RECEPTIONIST_STT_API_KEY`, `RECEPTIONIST_TTS_CREDENTIALS`,
    `RECEPTIONIST_LLM_API_KEY`, `RECEPTIONIST_TELEPHONY_ACCOUNT_SID`, `RECEPTIONIST_TELEPHONY_AUTH_TOKEN`.
  - STT and TTS services are built through factory registries (`register(name, builder)`, no if/else), like spec 003;
    this spec registers `deepgram` (STT) and `google` (TTS). Adding another vendor = one registration, no route/pipeline change.
  - E2E smoke tests read the same role-based env vars (skip with reason naming the missing var).
  - If merged spec-010 code/config uses vendor-specific env names (e.g. in example.yml or LLM config), migrate them to the
    role-based names; any merged test assertion affected must be listed explicitly as an authorized change (IDs kept).
- (2026-11-27) Human: "sigue con el resto" — Task 9 migration list and its 5 authorized merged-test edits (env-var name
  strings only, names/IDs kept) approved as part of the vendor-neutral decision. Spec-006 global
  `RECEPTIONIST_TWILIO_AUTH_TOKEN` and error code `TWILIO_NOT_CONFIGURED` stay; renaming them is a follow-up spec.
- (2026-11-27, later) Human: rename the spec-006 telephony names too, in THIS spec: setting `RECEPTIONIST_TWILIO_AUTH_TOKEN`
  → `RECEPTIONIST_TELEPHONY_AUTH_TOKEN` (env + Settings field) and public error code `TWILIO_NOT_CONFIGURED`
  → `TELEPHONY_NOT_CONFIGURED`; update example.yml comment, README/docs references (not archived docs/changes),
  and merged tests asserting those names (authorized; names/IDs kept; listed in PR body). BREAKING config + API error code.

## Tasks

# 011 — Real-time voice media pipeline (Pipecat): tasks

Builds on spec 010 (merged, `docs/changes/010-selfhosted-voice.md`): `app/core/selfhosted_config.py`
(`SelfHostedSettings`, `first_response_budget_ms` default 1500), `app/adapters/voice/selfhosted/llm.py`
(`DeepSeekClient`, `LlmProviderRegistry`), `app/services/voice_session.py` (`CallSession`: `opening`,
`respond`, `voice_for`, `mark_caller_speech_end`, `mark_first_audio`, `finish`), `app/services/booking_tools.py`,
`app/services/first_response.py`, `app/services/voice_usage.py`, `app/api/routers/twilio_webhooks.py`
(`<Connect><Stream url=RECEPTIONIST_VOICE_MEDIA_STREAM_URL>` with `<Parameter name="tenant_id">`).

Test naming: every scenario test is named `test_s011_ac_011_NN_<slug>`. Real-provider tests carry
`@pytest.mark.e2e`, live under `tests/e2e/`, are excluded by default (`-m 'not e2e'`), and call
`pytest.skip(reason)` naming the missing env var when a credential is absent
(`.standards/language-specific/python/TESTING.md §E2E`).

Spec-level decisions (approved at human gate 2026-11-27, `00-informal.md` §Decisions human gate):
- D1. The media WebSocket is served by the same FastAPI app at `/v1/voice/media-stream`;
  `RECEPTIONIST_VOICE_MEDIA_STREAM_URL` is the public `wss://` URL of that route (deployment config, unchanged).
- D2. End of call reuses the existing end-of-call service path in-process (no HTTP self-call):
  `CallSession.finish` + `EndOfCallHandler` + `VoiceUsageService.record_call`, vendor `selfhosted`.
- D3. The "< 1.5 s" target is the existing `first_response_budget_ms` (default 1500): measured and logged
  per call, WARNING above budget (spec 010 Task 9). It is not a CI pass/fail gate; the e2e smoke test asserts
  that a value is recorded and logs it.

## Task 1 — Pinned Pipecat dependency and license record
Scenarios: `20-acceptance/AC-011-01-dependencies.md`
- `pyproject.toml` declares `pipecat-ai` with extras covering Deepgram STT, Google TTS, Silero VAD and the
  WebSocket/Twilio transport, pinned with `==` (exact version); `uv.lock` contains the resolved entry.
- No `pipecat-ai` extra for a provider not used by this spec (e.g. elevenlabs, cartesia, openai TTS) is declared.
- `pyproject.toml` registers the `e2e` marker and `addopts` contains `-m 'not e2e'`.
- `docs/research/voz-ia-self-hosted.md` (or `docs/adr/`) records the pinned Pipecat version, its license
  `BSD-2-Clause`, and the check date.

## Task 2 — Media-stream WebSocket endpoint and handshake checks
Scenarios: `20-acceptance/AC-011-02-media-endpoint.md`
- WebSocket route `/v1/voice/media-stream` accepts Twilio Media Streams JSON messages (`connected`, `start`,
  `media`, `mark`, `stop`).
- The handshake `X-Twilio-Signature` is validated with the token from the tenant's
  `voice.selfhosted.telephony.auth_token_env` **before** any provider connection is opened; invalid or missing ⇒
  socket closed with code 1008, no STT/LLM/TTS client constructed.
- Tenant is taken from the `start` message `customParameters.tenant_id`; unknown tenant, or tenant whose
  `voice.provider` is not `selfhosted` ⇒ close 1008, no provider client constructed.
- `start.callSid` is the `call_id` for the whole call; `start.streamSid` is used on every outbound message.
- A socket that sends no `start` within 10 s ⇒ closed, nothing recorded.

## Task 3 — Pipeline assembly from tenant config
Scenarios: `20-acceptance/AC-011-03-pipeline-assembly.md`
- A pure factory builds the pipeline from `SelfHostedSettings`: Twilio serializer (μ-law 8 kHz in/out) →
  VAD → STT → LLM step → TTS → transport out.
- STT: Deepgram, model = `stt.model`, language `multi` (ES/EN code-switching), API key read from the env var
  named by `stt.api_key_env`.
- LLM: the client returned by spec-010 `LlmProviderRegistry.build(config)` (DeepSeek with thinking disabled by
  default); turns go through `CallSession.respond`, so tools are the spec-010 `BookingTools` (no second tool
  implementation).
- STT and TTS services are built through factory registries `SttProviderRegistry` / `TtsProviderRegistry`
  (`register(name, builder)`, `is_registered(name)`, `build(config)`), same shape as spec-010 `LlmProviderRegistry`;
  no if/else or match on vendor name in the pipeline, the route or the factory. This spec registers `deepgram`
  (STT) and `google` (TTS). Adding a vendor = one `register` call; no route/pipeline change.
- Tenant YAML `voice.selfhosted.{stt,tts}.provider` naming an unregistered provider ⇒ tenant config rejected at
  load with a message naming the role and provider (same behaviour spec 010 has for `llm.provider`).
- TTS: Google; voice per turn = `CallSession.voice_for(detected_language)`; credentials read from the env var
  named by `tts.credentials_env`.
- Secrets come only from env vars named in tenant config; an unset/empty env var at call start ⇒ socket closed,
  ERROR log naming the env var name (never a value), no partial pipeline.
- Provider clients are injected through ports so CI tests use fakes; no network in non-e2e tests.

## Task 4 — Disclosure first
Scenarios: `20-acceptance/AC-011-04-disclosure.md`
- After `start`, the first audio sent to Twilio is TTS of `CallSession.opening()` (disclosure in tenant locale
  language, voice from `tts.voices`).
- Caller speech received before the disclosure finishes is not sent to the LLM and does not interrupt the
  disclosure (disclosure is not interruptible).

## Task 5 — Conversation turns and barge-in
Scenarios: `20-acceptance/AC-011-05-turns-bargein.md`
- A final STT transcript ⇒ `CallSession.respond(text, detected_language)`; the reply text is synthesized with the
  returned voice and streamed to Twilio as `media` messages.
- STT detected language maps to voice per spec 010 (`es-*` ⇒ `tts.voices.es`, `en-*` ⇒ `tts.voices.en`, other ⇒
  tenant locale).
- Barge-in: caller speech start (VAD) while bot audio is playing (after the disclosure) ⇒ outbound audio for that
  reply stops and a Twilio `clear` message with the call's `streamSid` is sent; the next final transcript starts a
  new turn.
- Interim (non-final) transcripts never trigger `respond`.
- LLM failure ⇒ `CallSession` returns the existing generic-error message; it is spoken, the call continues.

## Task 6 — Per-stage and first-response latency
Scenarios: `20-acceptance/AC-011-06-latency.md`
- For each turn the pipeline logs one structured record with integer ms fields `stt_ms` (speech end → final
  transcript), `llm_ms` (respond start → reply text), `tts_ms` (text → first TTS audio frame), plus `tenant_id`
  and `call_id`.
- Caller speech end ⇒ `CallSession.mark_caller_speech_end()`; first outbound audio frame of a reply ⇒
  `CallSession.mark_first_audio()`. Time comes from an injected clock.
- At call end the first-response value is reported via `report_first_response` (WARNING above
  `first_response_budget_ms`, spec 010 Task 9).
- No log record contains a secret value.

## Task 7 — End of call
Scenarios: `20-acceptance/AC-011-07-end-of-call.md`
- On Twilio `stop` or socket disconnect: provider streams are closed, `CallSession.finish(sessions)` runs, then the
  existing end-of-call path runs with vendor `selfhosted`: one `CallLogEntry`, the owner notification, and
  `VoiceUsageService.record_call` with `duration_seconds` = whole seconds from `start` to end (injected clock).
- Runs exactly once per `call_id` even if both `stop` and disconnect occur; usage stays idempotent per `call_id`
  (spec 010).
- A failure in a provider stream mid-call still runs end-of-call.
- No quota-based hang-up (spec 010 Task 8 rule kept).

## Task 8 — Real-provider smoke tests (`e2e`)
Scenarios: `20-acceptance/AC-011-08-e2e-smoke.md`
- `tests/e2e/test_s011_*`: Deepgram STT transcribes a fixed ES and a fixed EN audio fixture; Google TTS returns
  non-empty audio for both configured voices; one full pipeline turn with real providers and a scripted caller audio
  produces outbound audio and a recorded `first_response_ms`.
- Tests read only the role-based env vars: `RECEPTIONIST_STT_API_KEY`, `RECEPTIONIST_TTS_CREDENTIALS`,
  `RECEPTIONIST_LLM_API_KEY`, and (only tests that touch telephony) `RECEPTIONIST_TELEPHONY_ACCOUNT_SID`,
  `RECEPTIONIST_TELEPHONY_AUTH_TOKEN`. Providers are taken from `config/tenants/example.yml` roles. Each test skips
  with a reason naming every missing var. No `tests/e2e/` file contains `DEEPGRAM_`, `DEEPSEEK_`, `GOOGLE_`,
  `TWILIO_` or `GROQ_`.

## Task 9 — Migrate merged config/tests to role-based, vendor-neutral env var names
Scenarios: `20-acceptance/AC-011-09-env-migration.md`
Grep of `app/ config/ tests/ docs/` (excluding `docs/research/`, historical) for `DEEPSEEK_|DEEPGRAM_|GOOGLE_|TWILIO_|GROQ_`, 2026-11-27.
Files to change:
- `config/tenants/example.yml` `voice.selfhosted`: `account_sid_env: TWILIO_ACCOUNT_SID_EXAMPLE` ⇒
  `RECEPTIONIST_TELEPHONY_ACCOUNT_SID`; `auth_token_env: TWILIO_AUTH_TOKEN_EXAMPLE` ⇒ `RECEPTIONIST_TELEPHONY_AUTH_TOKEN`;
  `stt.api_key_env: DEEPGRAM_API_KEY_EXAMPLE` ⇒ `RECEPTIONIST_STT_API_KEY`; `llm.api_key_env: DEEPSEEK_API_KEY_EXAMPLE` ⇒
  `RECEPTIONIST_LLM_API_KEY`; Groq comment `GROQ_API_KEY_EXAMPLE` ⇒ `RECEPTIONIST_LLM_API_KEY` (comment keeps the
  word `groq`, so `test_s010_ac_001_*` line `"groq" in comments` is unaffected); `tts.credentials_env:
  GOOGLE_TTS_CREDENTIALS_EXAMPLE` ⇒ `RECEPTIONIST_TTS_CREDENTIALS`.
- `tests/support/selfhosted.py` (fixture env names only, secret values unchanged): `S010_TWILIO_SID` ⇒
  `S010_TELEPHONY_ACCOUNT_SID`; `S010_TWILIO_AUTH_TOKEN` (`SELFHOSTED_TOKEN_ENV`) ⇒ `S010_TELEPHONY_AUTH_TOKEN`;
  `S010_DEEPGRAM_KEY` ⇒ `S010_STT_API_KEY`; `S010_DEEPSEEK_KEY` ⇒ `S010_LLM_API_KEY`; `S010_GROQ_KEY` ⇒
  `S010_LLM_FALLBACK_API_KEY`; `S010_GOOGLE_CREDS` ⇒ `S010_TTS_CREDENTIALS`. Constant `TENANT_TWILIO_TOKEN` (a value,
  not an env name) unchanged.
- Any operator doc under `docs/operations/` or `README.md` that lists the selfhosted voice env vars uses the role-based
  names (grep found none today; criterion holds if one is added).

Authorized changes to merged tests (env-var **name** literals only; test names, IDs and assertions otherwise unchanged):
1. `tests/acceptance/test_s010_ac_002_selfhosted_schema.py` lines 88 and 98 (AC-002-10 unset secret env var fails
   startup): `"S010_DEEPSEEK_KEY"` ⇒ `"S010_LLM_API_KEY"` in `delenv` and in the asserted message.
2. `tests/acceptance/test_s010_ac_004_llm_swap.py` line 46 (AC-004-02 Groq selected): `"S010_GROQ_KEY"` ⇒
   `"S010_LLM_FALLBACK_API_KEY"`.
3. `tests/acceptance/test_s010_ac_009_end_of_call.py` line 126 (no secret in logs): key `"S010_DEEPSEEK_KEY"` ⇒
   `"S010_LLM_API_KEY"` (asserted value unchanged).
4. `tests/unit/selfhosted/test_s010_llm_unit.py` line 94: asserted `"S010_DEEPSEEK_KEY"` ⇒ `"S010_LLM_API_KEY"`.
5. `tests/unit/selfhosted/test_s010_inbound_unit.py` lines 23 and 27: `"S010_TWILIO_AUTH_TOKEN"` ⇒
   `"S010_TELEPHONY_AUTH_TOKEN"` (or the `SELFHOSTED_TOKEN_ENV` constant).
No other merged test may change. Merged tests reading `example.yml` (`test_s003_ac_002`, `test_s003_ac_007`,
`test_s005_ac_001`, `test_s005_ac_007`, `test_s006_ac_001`, `test_s007_ac_009`, `test_s010_ac_001`,
`test_s004_ac_008`) must pass unchanged.

Migrated by Task 10 instead (human, 2026-11-27 later); originally excluded here: global setting `RECEPTIONIST_TWILIO_AUTH_TOKEN`
(`app/core/config.py` `twilio_auth_token`, `example.yml` comment line 37, `docs/changes/006-*.md`) and API error code
`TWILIO_NOT_CONFIGURED` (`app/api/routers/twilio_webhooks.py:50`). These are the WhatsApp/owner-dial webhook token and a
public error code, not role env refs; renaming them is a follow-up spec if wanted.

## Task 10 — Rename spec-006 telephony names (BREAKING config + API error code)
Scenarios: `20-acceptance/AC-011-10-telephony-rename.md`
Decision: `00-informal.md` (2026-11-27, later). Grep 2026-11-27 of `app/ config/ tests/ README.md docs/ .env.example`
(excluding `docs/changes/`, `docs/research/`) for `RECEPTIONIST_TWILIO_AUTH_TOKEN|TWILIO_NOT_CONFIGURED|twilio_auth_token`.
- `app/core/config.py:28` Settings field `twilio_auth_token` ⇒ `telephony_auth_token` (env, via prefix
  `RECEPTIONIST_`, becomes `RECEPTIONIST_TELEPHONY_AUTH_TOKEN`). `RECEPTIONIST_TWILIO_AUTH_TOKEN` is no longer read
  (no alias; a set old var alone leaves the setting unset ⇒ fail-closed 503 below).
- `app/api/routers/twilio_webhooks.py:50` error code `TWILIO_NOT_CONFIGURED` ⇒ `TELEPHONY_NOT_CONFIGURED`
  (status 503 unchanged); lines 59 and 104 read `settings.telephony_auth_token`.
- `config/tenants/example.yml:37` comment ⇒ `RECEPTIONIST_TELEPHONY_AUTH_TOKEN`.
- `.env.example:17` ⇒ `# RECEPTIONIST_TELEPHONY_AUTH_TOKEN=`.
- `README.md`, `docs/operations/*`: no current match; any future mention uses the new names.
- No file in the grep scope (outside `docs/changes/`, `docs/research/`) contains `RECEPTIONIST_TWILIO_AUTH_TOKEN`,
  `TWILIO_NOT_CONFIGURED` or `twilio_auth_token` after the change.
- Note: the example tenant's `voice.selfhosted.telephony.auth_token_env` (Task 9) and the global setting now share
  the name `RECEPTIONIST_TELEPHONY_AUTH_TOKEN`; intended for the single-Twilio-account default, tenants may name a
  different var.
- PR body lists this as BREAKING (`feat!:`/`BREAKING CHANGE:` footer) and lists the authorized test changes below.

Authorized changes to merged tests/helpers (keyword/name literals only; test names, IDs, assertions otherwise unchanged):
1. `tests/support/whatsapp.py:204` `twilio_auth_token=twilio_token` ⇒ `telephony_auth_token=twilio_token`.
2. `tests/support/selfhosted.py:169` `twilio_auth_token=TWILIO_TOKEN` ⇒ `telephony_auth_token=TWILIO_TOKEN`.
No merged test asserts the literal `TWILIO_NOT_CONFIGURED` or `RECEPTIONIST_TWILIO_AUTH_TOKEN` today (grep, 2026-11-27);
any such assertion found during build is authorized to change only that literal and must be added to the PR body.
(`S010_TWILIO_AUTH_TOKEN` occurrences are covered by Task 9.)

## Out of scope
- Zadarma/SIP, self-hosted STT/TTS engines, call recording storage, outbound calls, LLM fallback switching at
  runtime, CI latency gate.

## Open questions
None. D1–D3, additions and role-based env naming resolved at human gate 2026-11-27.

## Acceptance scenarios

## AC-011-01 — Pipecat pinned exactly with needed extras
## AC-011-02 — e2e excluded by default
## AC-011-03 — License recorded
## AC-011-04 — Valid handshake and start accepted
## AC-011-05 — Invalid signature rejected before side effects
## AC-011-06 — Missing signature rejected
## AC-011-07 — Unknown tenant rejected
## AC-011-08 — Non-selfhosted tenant rejected
## AC-011-09 — No start within 10 s
## AC-011-10 — Providers configured from tenant settings
## AC-011-11 — Secrets read from named env vars
## AC-011-12 — Missing secret env var closes the call
## AC-011-13 — Tools are the spec-010 booking tools
## AC-011-14 — First audio is the disclosure in tenant language
## AC-011-15 — English tenant
## AC-011-16 — Disclosure not interruptible
## AC-011-17 — Final transcript produces a spoken reply
## AC-011-18 — English turn uses English voice
## AC-011-19 — Unsupported language falls back to tenant locale
## AC-011-20 — Interim transcripts ignored
## AC-011-21 — Barge-in stops bot audio
## AC-011-22 — LLM failure spoken as generic error, call continues
## AC-011-23 — Per-stage latency logged
## AC-011-24 — First response reported at call end
## AC-011-25 — Over-budget warning
## AC-011-26 — No secrets in logs
## AC-011-27 — Stop triggers end-of-call path
## AC-011-28 — Stop plus disconnect handled once
## AC-011-29 — Disconnect without stop
## AC-011-30 — Provider failure mid-call still ends the call cleanly
## AC-011-31 — Quota exhaustion mid-call does not hang up
## AC-011-32 — Deepgram transcribes ES and EN fixtures
## AC-011-33 — Google TTS speaks both voices
## AC-011-34 — Full turn with real providers
## AC-011-35 — Skip with reason when credentials absent
## AC-011-36 — STT and TTS built through registries
## AC-011-37 — New vendor needs one registration only
## AC-011-38 — Unregistered provider rejected at load
## AC-011-39 — E2E tests use only role-based env names
## AC-011-40 — Example config uses role-based env names
## AC-011-41 — No vendor-named voice env refs remain
## AC-011-42 — Swapping a provider is a YAML change only
## AC-011-43 — Setting read from the new env var
## AC-011-44 — Old env var no longer read
## AC-011-45 — Unconfigured webhook returns the new error code
## AC-011-46 — Signature still verified with the renamed setting
## AC-011-47 — Old names gone from config and docs

## Verification

# Verification — 011-voice-media-pipeline

Verifier attempt 1, phase 1 (SPEC_LOOP_COUNT=0, SPEC_PHASE1_RETRIES=0, SPEC_PHASE2_RETRIES=0). Mode: full. Worktree /tmp/opencode/ra-011, branch spec/011-voice-media-pipeline.

## Verdict: FAIL

Failing gate IDs: `traceability`, `test-suite`, `env-docs` (mandatory check 4).

1. **traceability** — exit 1: AC-011-19 has no test whose name references it. Behavior IS exercised by the parametrized `test_s011_ac_011_18_19_turn_voice_follows_detected_language` (case `fr-FR` → `ES_VOICE`), but the combined name does not satisfy the gate. Script is authority. Fix: split/rename so `ac_011_19` appears in a test id (Coder).
2. **test-suite** — exit 1: `test_s011_ac_011_47_old_names_gone_and_new_name_documented` FAILS. Old literal `TWILIO_NOT_CONFIGURED` now appears in docs added by doc-updater: `docs/adr/0003-role-based-provider-secrets.md:21` and `docs/operations/puesta-en-marcha.md:224` (breaking-change table). The claimed "853 passed" is false on this tree. Fix the docs (reword without the literal) or obtain spec owner authorization to add those files to the test's skip list — do not edit the assertion unilaterally.
3. **env-docs** — "Variables de entorno" table (`docs/operations/puesta-en-marcha.md`) "Si falta" column mismatches code:
   - `RECEPTIONIST_STT_API_KEY`, `RECEPTIONIST_LLM_API_KEY`, `RECEPTIONIST_TTS_CREDENTIALS`, `RECEPTIONIST_TELEPHONY_ACCOUNT_SID`: doc says "Voz IA no operativa". Code: `app/core/tenant_loader.py:19,87-92` (`_ENV_SECTIONS` includes `voice`) raises `TenantConfigError` "env var X is unset or empty" → `app/core/container.py:40` app **refuses to start** for any tenant with `voice.selfhosted` referencing them.
   - `RECEPTIONIST_TELEPHONY_AUTH_TOKEN`: doc says voice webhook 503 `TELEPHONY_NOT_CONFIGURED`. Code: as platform setting (`app/core/config.py:28` `telephony_auth_token`) missing → 503 `TELEPHONY_NOT_CONFIGURED` on `/voice` for non-AI numbers **and** on `/dial-status` (`twilio_webhooks.py:50,59,137`); same 503 also when `RECEPTIONIST_PUBLIC_BASE_URL` missing. When referenced as a tenant's `telephony.auth_token_env`, missing → startup failure (loader), not 503. Row should distinguish both.
   - `RECEPTIONIST_WEBHOOK_SECRET`: doc "Webhooks rechazados (fail closed)" — imprecise; code (`app/api/security.py`, `app/core/security.py:18`) returns **503 `WEBHOOK_SECRET_NOT_CONFIGURED`**. Minor; state code.
   Docs are not code, but findings must be fixed (doc-updater) before PASS.

Non-failing items (recorded, human-visible):
- **Deviation (ADR 0002):** `requires-python` raised `>=3.10` → `>=3.11`; mypy `python_version` 3.10 → 3.11; `uv.lock` re-resolved (+2113/−644, 109 packages; `uv lock --check` exit 0). `.python-version` = 3.12 (unchanged vs origin/main). Ruff `target-version = "py310"` unchanged — now below the floor; ADR 0002 documents follow-up.
- Mandatory check 2 (merged tests): `git diff origin/main -- tests` touches only the 7 files authorized in Task 9 items 1–5 and Task 10 items 1–2; every hunk is an env-var-name / keyword literal swap. PASS.
- Mandatory check 5 (vendor env vars): grep of `app/` and `tests/e2e/` for env reads of `DEEPSEEK_|DEEPGRAM_|GOOGLE_|TWILIO_|GROQ_` names: 0 hits. PASS. (Vendor names remain only as provider values/fixture secret values, e.g. `"deepgram-secret-value"`.)
- bandit: clean. e2e with role vars unset: 5 skipped with reasons. PASS.
- design-principles: 0 FAIL, 98 WARN (spec-011 WARNs listed below, flagged to Architect).

## Evidence: scenario traceability

command: .standards/scripts/check-scenario-traceability.sh --spec 011-voice-media-pipeline --json
exit: 1
at: 2026-11-27T12:12:21Z

{
  "checks": [1, 2],
  "passes": ["AC-011-01 — traced to a test", "AC-011-02 — traced to a test", "AC-011-03 — traced to a test", "AC-011-04 — traced to a test", "AC-011-05 — traced to a test", "AC-011-06 — traced to a test", "AC-011-07 — traced to a test", "AC-011-08 — traced to a test", "AC-011-09 — traced to a test", "AC-011-10 — traced to a test", "AC-011-11 — traced to a test", "AC-011-12 — traced to a test", "AC-011-13 — traced to a test", "AC-011-14 — traced to a test", "AC-011-15 — traced to a test", "AC-011-16 — traced to a test", "AC-011-17 — traced to a test", "AC-011-18 — traced to a test", "AC-011-20 — traced to a test", "AC-011-21 — traced to a test", "AC-011-22 — traced to a test", "AC-011-23 — traced to a test", "AC-011-24 — traced to a test", "AC-011-25 — traced to a test", "AC-011-26 — traced to a test", "AC-011-27 — traced to a test", "AC-011-28 — traced to a test", "AC-011-29 — traced to a test", "AC-011-30 — traced to a test", "AC-011-31 — traced to a test", "AC-011-32 — traced to a test", "AC-011-33 — traced to a test", "AC-011-34 — traced to a test", "AC-011-35 — traced to a test", "AC-011-36 — traced to a test", "AC-011-37 — traced to a test", "AC-011-38 — traced to a test", "AC-011-39 — traced to a test", "AC-011-40 — traced to a test", "AC-011-41 — traced to a test", "AC-011-42 — traced to a test", "AC-011-43 — traced to a test", "AC-011-44 — traced to a test", "AC-011-45 — traced to a test", "AC-011-46 — traced to a test", "AC-011-47 — traced to a test"],
  "fails": ["AC-011-19 — scenario defined in specs/011-voice-media-pipeline/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced."]
}

## Evidence: full test suite

command: uv run pytest
exit: 1
at: 2026-11-27T12:12:39Z
Test-run hash: 8b06b93b6c68e5dd54d1a98ee7e77dcd5a6386cb88cfd6371d467656afad0c64

E       AssertionError: assert ['docs/adr/00...T_CONFIGURED'] == []
tests/acceptance/test_s011_ac_010_telephony_rename.py:68: AssertionError
FAILED tests/acceptance/test_s011_ac_010_telephony_rename.py::test_s011_ac_011_47_old_names_gone_and_new_name_documented
SUMMARY: mode=run exit=1 signal=3 log_lines=33 log=/tmp/opencode/pl/suite.log
full log: §Raw log: full test suite

### Additional gate: bandit

command: uv run bandit -q -r app/
exit: 0
at: 2026-11-27T12:15:18Z

(no issues)

### Additional gate: e2e (role env vars RECEPTIONIST_STT/LLM/TTS/TELEPHONY_* unset — verified via env)

command: uv run pytest tests/e2e -m e2e -rs
exit: 0
at: 2026-11-27T12:16:33Z

sssss                                                                    [100%]
=========================== short test summary info ============================
SKIPPED [2] tests/e2e/support.py:62: missing env var(s): RECEPTIONIST_STT_API_KEY
SKIPPED [2] tests/e2e/support.py:62: missing env var(s): RECEPTIONIST_TTS_CREDENTIALS
SKIPPED [1] tests/e2e/support.py:62: missing env var(s): RECEPTIONIST_STT_API_KEY, RECEPTIONIST_TTS_CREDENTIALS, RECEPTIONIST_LLM_API_KEY
5 skipped in 0.12s

## Evidence: complexity gate

command: uv run ruff check .   (C90 enabled, mccabe max-complexity = 6)
exit: 0
at: 2026-11-27T12:15:18Z

All checks passed!

## Evidence: design-principles gate

command: .standards/scripts/check-code-principles.sh --json
exit: 0
at: 2026-11-27T12:15:18Z

FAIL count: 0; WARN count: 98
WARN lines (verbatim, all):
WARN: Cyclomatic complexity >6 (python): ./app/services/whatsapp_booking.py:50:59:_price_line:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Cyclomatic complexity >6 (python): ./app/services/booking_tools.py:107:121:_find_slots:CC=8 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Cyclomatic complexity >6 (python): ./app/core/tenant_config.py:255:263:_routing_problems:CC=8 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Cyclomatic complexity >6 (python): ./app/adapters/voice/selfhosted/llm.py:104:118:build:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:25:37:_reply:CC=12 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:37:44:_profile_name:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:69:82:inbound_events:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:50): to: str, /template_name: str, /params: Mapping[str, str], /self,
WARN: Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:51): template_name: str, /params: Mapping[str, str], /buttons: Sequence[Button] = (), /to: str,
WARN: Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:49): self, /to: str, /template_name: str, /def send_template(
WARN: Possible duplication (3x identical 4-line block, first at ./app/adapters/calendar/calcom.py:59): if isinstance(sent, Err): /return sent /try: /)
WARN: Possible duplication (2x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:12): validate_rows, /) /from app.domain.ports import MessagingResult /validate_buttons,
WARN: Possible duplication (2x identical 4-line block, first at ./app/api/routers/inbox.py:119): tenant = _tenant(container, token) /conv = _handed_off(store, tenant, digits) /form = await _form(request) /) -> Response:
WARN: Possible duplication (2x identical 4-line block, first at ./app/api/routers/inbox.py:116): store: ConversationStoreDep, /lang: LangQuery = None, /) -> Response: /container: ContainerDep,
WARN: Possible duplication (2x identical 4-line block, first at ./app/api/routers/inbox.py:114): request: Request, /container: ContainerDep, /store: ConversationStoreDep, /digits: str,
WARN: Possible duplication (2x identical 4-line block, first at ./app/api/routers/meta_webhooks.py:54): raise ApiError(400, "INVALID_PAYLOAD", "body is not valid JSON") from None /if not isinstance(payload, dict): /raise ApiError(400, "INVALID_PAYLOAD", "body must be a JSON object") /except ValueError:
WARN: Possible duplication (2x identical 4-line block, first at ./app/adapters/voice/in_memory.py:48): parsed = parse_payload(_Payload, payload) /if isinstance(parsed, Err): /return parsed /def normalize_end_of_call(self, payload: Mapping[str, Any]) -> EndOfCallResult:
WARN: SRP: possible god file (python) — ./app/services/voice_session.py: 176 lines, 16 methods (split by responsibility)
WARN: SRP: possible god file (python) — ./app/core/tenant_config.py: 304 lines, 18 methods (split by responsibility)
WARN: SRP: possible god file (python) — ./app/core/tenant_factories.py: 145 lines, 18 methods (split by responsibility)
WARN: SRP: possible god file (python) — ./app/domain/ports.py: 102 lines, 16 methods (split by responsibility)
WARN: OCP: 4-branch if/elif chain (python) — ./app/adapters/voice/selfhosted/processors.py (consider polymorphism or a dispatch dict)
WARN: LSP: 5 isinstance checks in one file (python) — ./app/services/booking_tools.py (suggests broken substitutability or type dispatch)
WARN: LSP: 3 isinstance checks in one file (python) — ./app/services/booking_service.py (suggests broken substitutability or type dispatch)
WARN: LSP: 7 isinstance checks in one file (python) — ./app/adapters/voice/selfhosted/processors.py (suggests broken substitutability or type dispatch)
WARN: LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/staff_calendar.py (suggests broken substitutability or type dispatch)
WARN: LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/http_client.py (suggests broken substitutability or type dispatch)
WARN: LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/calendly.py (suggests broken substitutability or type dispatch)
WARN: Comments: comment restates the following line (./session-start-check.sh:25)
WARN: Comments: comment restates the following line (./session-start-check.sh:43)
WARN: Comments: comment restates the following line (./session-end-check.sh:14)
WARN: Comments: comment restates the following line (./session-end-check.sh:38)
WARN: Naming: more than three parameters (_send) (./app/adapters/calendar/calcom.py:33)
WARN: Naming: more than three parameters (_attempt) (./app/adapters/calendar/http_client.py:83)
WARN: Naming: more than three parameters (__init__) (./app/adapters/calendar/staff_calendar.py:48)
WARN: Naming: more than three parameters (_fetch_slots) (./app/adapters/calendar/staff_calendar.py:66)
WARN: Naming: more than three parameters (request) (./app/adapters/calendar/staff_calendar.py:108)
WARN: Naming: more than three parameters (send_buttons) (./app/adapters/messaging/in_memory.py:41)
WARN: Naming: more than three parameters (send_list) (./app/adapters/messaging/in_memory.py:46)
WARN: Naming: more than three parameters (send_buttons) (./app/adapters/messaging/meta_cloud.py:68)
WARN: Naming: more than three parameters (send_list) (./app/adapters/messaging/meta_cloud.py:75)
WARN: Naming: more than three parameters (_post) (./app/adapters/messaging/meta_cloud.py:108)
WARN: Naming: more than three parameters (__init__) (./app/adapters/voice/selfhosted/llm.py:28)
WARN: Naming: more than three parameters () (./app/adapters/voice/selfhosted/llm.py:68)
WARN: Naming: more than three parameters (CallSession) (./app/adapters/voice/selfhosted/media_pipeline.py:96)
WARN: Naming: more than three parameters (CallFlow) (./app/adapters/voice/selfhosted/media_pipeline.py:97)
WARN: Naming: noise word in type name (CallProcessor) (./app/adapters/voice/selfhosted/processors.py:76)
WARN: Naming: more than three parameters (__init__) (./app/adapters/voice/selfhosted/processors.py:79)
WARN: Naming: more than three parameters (_speak) (./app/adapters/voice/selfhosted/processors.py:143)
WARN: Naming: noise word in type name (VadProcessor) (./app/adapters/voice/selfhosted/vad_processor.py:19)
WARN: Naming: more than three parameters (_ignore) (./app/adapters/voice/selfhosted/vad_processor.py:50)
WARN: Naming: more than three parameters (__init__) (./app/api/errors.py:12)
WARN: Naming: more than three parameters (_forms) (./app/api/inbox_pages.py:72)
WARN: Naming: more than three parameters () (./app/api/routers/admin/preview.py:24)
WARN: Naming: more than three parameters (datetime) (./app/api/routers/admin/preview.py:46)
WARN: Naming: more than three parameters (render_settings) (./app/api/routers/admin/settings_routes.py:60)
WARN: Naming: more than three parameters (_conversation_page) (./app/api/routers/inbox.py:132)
WARN: Naming: more than three parameters (InboundConversationService) (./app/api/routers/meta_webhooks.py:74)
WARN: Naming: more than three parameters (_check_signature) (./app/api/routers/twilio_webhooks.py:59)
WARN: Naming: more than three parameters (_check_signature) (./app/api/routers/twilio_webhooks.py:105)
WARN: Naming: more than three parameters (_serve) (./app/api/routers/voice_media.py:124)
WARN: Naming: more than three parameters (CallEnd) (./app/api/routers/voice_media.py:150)
WARN: Naming: more than three parameters (run_media_call) (./app/api/routers/voice_media.py:151)
WARN: Naming: single-character identifier (s) (./app/api/routers/voice_media.py:158)
WARN: Naming: more than three parameters (Factories) (./app/core/tenant_factories.py:136)
WARN: Naming: more than three parameters () (./app/core/tenant_loader.py:19)
WARN: Naming: more than three parameters (send_buttons) (./app/domain/ports.py:60)
WARN: Naming: more than three parameters (send_list) (./app/domain/ports.py:62)
WARN: Naming: more than three parameters (record_call) (./app/domain/ports.py:100)
WARN: Naming: more than three parameters (record_activity) (./app/repositories/conversation_store.py:63)
WARN: Naming: more than three parameters (LoggedMessage) (./app/repositories/conversation_store.py:113)
WARN: Naming: more than three parameters (record_onboarding) (./app/repositories/conversation_store.py:126)
WARN: Naming: more than three parameters (record_call) (./app/repositories/voice_usage.py:18)
WARN: Naming: more than three parameters (_add_seconds) (./app/repositories/voice_usage.py:36)
WARN: Naming: more than three parameters (record_followup) (./app/repositories/whatsapp_store.py:38)
WARN: Naming: more than three parameters (create_token) (./app/repositories/whatsapp_store.py:71)
WARN: Naming: more than three parameters (get_choice) (./app/repositories/whatsapp_store.py:84)
WARN: Naming: more than three parameters (_set_booked) (./app/repositories/whatsapp_store.py:98)
WARN: Naming: more than three parameters () (./app/services/admin_auth.py:68)
WARN: Naming: more than three parameters (_book) (./app/services/booking_tools.py:141)
WARN: Naming: more than three parameters (__init__) (./app/services/end_of_call.py:29)
WARN: Naming: more than three parameters (record_first_response) (./app/services/first_response.py:43)
WARN: Naming: more than three parameters (report_first_response) (./app/services/first_response.py:49)
WARN: Naming: more than three parameters (_quota_exhausted) (./app/services/followup.py:55)
WARN: Naming: more than three parameters (notify_owner_text) (./app/services/followup.py:62)
WARN: Naming: more than three parameters (record_followup) (./app/services/followup.py:77)
WARN: Naming: more than three parameters (reply) (./app/services/inbox.py:62)
WARN: Naming: more than three parameters (_payload) (./app/services/media_call.py:79)
WARN: Naming: more than three parameters (notify_owner_text) (./app/services/outbound.py:23)
WARN: Naming: more than three parameters (should_connect) (./app/services/selfhosted_inbound.py:27)
WARN: Naming: more than three parameters (handle) (./app/services/selfhosted_inbound.py:31)
WARN: Naming: more than three parameters (_row) (./app/services/slot_offer.py:59)
WARN: Naming: more than three parameters (create_token) (./app/services/slot_offer.py:61)
WARN: Naming: more than three parameters (select) (./app/services/whatsapp_booking.py:79)
WARN: Naming: more than three parameters (decline) (./app/services/whatsapp_booking.py:90)
WARN: Naming: more than three parameters (notify_owner_text) (./app/services/whatsapp_booking.py:122)
WARN: Naming: more than three parameters (_route) (./app/services/whatsapp_conversation.py:101)
WARN: Naming: more than three parameters (notify_owner_text) (./app/services/whatsapp_conversation.py:135)

## Evidence: scenario-to-behavior spot check

command: manual read of tests/acceptance/test_s011_ac_005_turns_bargein.py::test_s011_ac_011_21_barge_in_stops_bot_audio_and_clears and tests/acceptance/test_s011_ac_010_telephony_rename.py::test_s011_ac_011_46_signature_verified_with_renamed_setting against 20-acceptance/
exit: 0
at: 2026-11-27T12:16:33Z

AC-011-21 (barge-in): test sends reply, starts VAD mid-reply, asserts clear sent, zero media after clear, clear == {"event":"clear","streamSid":"MZ1"}, next transcript yields new TTS call "Perfecto.". Matches Given/When/Then.
AC-011-46 (renamed setting): telephony_auth_token="tok" → valid signature 200 with owner dial; token "other" → 403. Matches.
AC-011-18/19: parametrized en-US→EN_VOICE, fr-FR→ES_VOICE; asserts tts.calls[1][1]. Behavior matches; naming is the traceability finding above.

## Finding: no unaccounted behavior

Skim: no logic found outside tasks/scenarios. New docs (docs/adr/0001-0003, docs/operations/*) are doc-updater output, not code; their defects are recorded under env-docs and test-suite above.

## Raw log: full test suite

command: uv run pytest
exit: 1
at: 2026-11-27T12:12:39Z

........................................................................ [  8%]
........................................................................ [ 16%]
........................................................................ [ 25%]
........................................................................ [ 33%]
........................................................................ [ 42%]
........................................................................ [ 50%]
........................................................................ [ 59%]
..........................................................F............. [ 67%]
........................................................................ [ 75%]
........................................................................ [ 84%]
........................................................................ [ 92%]
.............................................................            [100%]
=================================== FAILURES ===================================
__________ test_s011_ac_011_47_old_names_gone_and_new_name_documented __________

    def test_s011_ac_011_47_old_names_gone_and_new_name_documented() -> None:
        old = (OLD_ENV, OLD_CODE, OLD_FIELD)
        hits = [
            f"{p.relative_to(ROOT)}: {name}"
            for p in _scanned_files()
            for name in old
            if name in p.read_text(encoding="utf-8", errors="ignore")
        ]
>       assert hits == []
E       AssertionError: assert ['docs/adr/00...T_CONFIGURED'] == []
E         
E         Left contains 4 more items, first extra item: 'docs/adr/0003-role-based-provider-secrets.md: RECEPTIONIST_TWILIO_AUTH_TOKEN'
E         Use -v to get more diff

tests/acceptance/test_s011_ac_010_telephony_rename.py:68: AssertionError
=========================== short test summary info ============================
FAILED tests/acceptance/test_s011_ac_010_telephony_rename.py::test_s011_ac_011_47_old_names_gone_and_new_name_documented
1 failed, 852 passed, 5 deselected in 149.71s (0:02:29)

---

# Re-verification — attempt 2, phase 1 (scoped)

Env: SPEC_LOOP_COUNT=1 SPEC_PHASE1_RETRIES=1 SPEC_PHASE2_RETRIES=0. Re-ran only previously failing gates: `traceability`, `test-suite`, `env-docs`. Unchanged gates (complexity, design-principles, bandit, e2e-skip, spot check) stand from attempt 1.

## Verdict (attempt 2): PASS

Failing gate IDs: none. Prior failures resolved at attempt 2, phase 1.

## Evidence: scenario traceability (attempt 2)

command: .standards/scripts/check-scenario-traceability.sh --spec 011-voice-media-pipeline --json
exit: 0
at: 2026-11-27T12:21:38Z

{"passes":47,"fails":[]}
(AC-011-18 → test_s011_ac_011_18_english_turn_uses_english_voice; AC-011-19 → test_s011_ac_011_19_unsupported_language_falls_back_to_tenant_locale)

## Evidence: full test suite (attempt 2)

command: uv run pytest
exit: 0
at: 2026-11-27T12:21:39Z
Test-run hash: 7bf98f277977d2c853ad9fbfb15f9aa3aabf0c2b4046eb6299f3e126468e9e17

SUMMARY: mode=run exit=0 signal=0 log_lines=13 log=/tmp/opencode/pl/s2.log
853 passed, 5 deselected in 150.61s (0:02:30)
full log: §Raw log: full test suite (attempt 2)

Count reconciliation: attempt 1 collected 853 (852 passed + 1 failed). The old AC-011-18/19 test was parametrized with 2 ids; splitting into 2 plain tests keeps 853. 853 includes the 4 property tests. Consistent with Refactorer and Coder claims.

Flakiness check (test_s011_ac_011_47 ×3):
command: uv run pytest -q tests/acceptance/test_s011_ac_010_telephony_rename.py -k ac_011_47  (×3)
exit: 0, 0, 0
at: 2026-11-27T12:24:49Z
Result: 1 passed each run. Attempt-1 failure was deterministic (doc literals), now fixed; `grep TWILIO_NOT_CONFIGURED docs` outside docs/changes, docs/research: 0 hits.

## Evidence: env-docs (attempt 2)

command: manual row-by-row check of docs/operations/puesta-en-marcha.md §Variables de entorno against app/core/config.py, app/core/tenant_loader.py, app/api/routers/twilio_webhooks.py, app/api/security.py, app/api/routers/meta_webhooks.py, app/api/routers/voice_media.py, app/main.py
exit: 0
at: 2026-11-27T12:24:49Z

- WEBHOOK_SECRET → 503 WEBHOOK_SECRET_NOT_CONFIGURED (security.py:23, core/security.py:18). Match.
- TELEPHONY_AUTH_TOKEN → 503 TELEPHONY_NOT_CONFIGURED (twilio_webhooks.py:50, used at :59 dial-status and :104 voice); tenant auth_token_env → startup TenantConfigError (tenant_loader.py:19,87-92); media handshake uses tenant token (voice_media.py:90-94, close 1008). Match.
- TELEPHONY_ACCOUNT_SID, STT_API_KEY, LLM_API_KEY, TTS_CREDENTIALS → startup TenantConfigError (_ENV_SECTIONS includes voice). Match.
- PUBLIC_BASE_URL → 503 TELEPHONY_NOT_CONFIGURED via _check_signature. Match.
- META_VERIFY_TOKEN / META_APP_SECRET → 503 META_NOT_CONFIGURED (meta_webhooks.py:36,46). Match.
- VOICE_MEDIA_STREAM_URL → 503 MEDIA_STREAM_NOT_CONFIGURED (twilio_webhooks.py:128); handshake rejected (voice_media.py:91). Match.
- DATABASE_URL default sqlite:///./receptionist.db; TENANTS_DIR default config/tenants (config.py:41, tenant_loader.py:17); MESSAGE_LOG_RETENTION_DAYS default 90, max 365 (config.py:8,10). Match.
- ADMIN_SESSION_SECRET → TenantConfigError if any tenant has admin (main.py:73-78). Match.
- Note on tenant *_env → _check_env_refs startup failure. Match.
Mismatches: 0.

## Raw log: full test suite (attempt 2)

command: uv run pytest
exit: 0
at: 2026-11-27T12:21:39Z

........................................................................ [  8%]
........................................................................ [ 16%]
........................................................................ [ 25%]
........................................................................ [ 33%]
........................................................................ [ 42%]
........................................................................ [ 50%]
........................................................................ [ 59%]
........................................................................ [ 67%]
........................................................................ [ 75%]
........................................................................ [ 84%]
........................................................................ [ 92%]
.............................................................            [100%]
853 passed, 5 deselected in 150.61s (0:02:30)

---

# Post-PR CI check

## Round 1 (phase 2, round 1 of max 3)

Env: SPEC_LOOP_COUNT=2 SPEC_PHASE1_RETRIES=1 SPEC_PHASE2_RETRIES=0. PR https://github.com/RexiAI/recepcionista-ai/pull/19, head 0aa5516d67755074e6ca96653fa5cd99d4a6387b (PR headRefOid matches).

command: gh pr checks 19 --repo RexiAI/recepcionista-ai --watch --interval 30 ; gh pr checks 19 --repo RexiAI/recepcionista-ai --json name,state,bucket,workflow,link
exit: 0
at: 2026-11-27T12:31:38Z

| Check | Workflow | State | Bucket |
|---|---|---|---|
| Lint & Format | CI | SUCCESS | pass |
| Typecheck | CI | SUCCESS | pass |
| Security Scan | CI | SUCCESS | pass |
| Unit Tests | CI | SUCCESS | pass |
| Contract Tests | CI | SUCCESS | pass |
| Integration Tests | CI | SUCCESS | pass |
| Docker Build & Push | CI | SKIPPED | skipping (PR event; runs on push to main) |
| Build & Release | CI | SKIPPED | skipping (PR event; runs on push to main) |
| security / CodeQL SAST | Security scans | SUCCESS | pass |
| security / Trivy Filesystem Scan | Security scans | SUCCESS | pass |

command: gh run list --repo RexiAI/recepcionista-ai --commit 0aa5516d67755074e6ca96653fa5cd99d4a6387b --json databaseId,workflowName,status,conclusion,event
exit: 0
at: 2026-11-27T12:31:38Z

[{"conclusion":"success","databaseId":45998973303,"event":"pull_request","status":"completed","workflowName":"CI"},{"conclusion":"success","databaseId":45998973830,"event":"pull_request","status":"completed","workflowName":"Security scans"}]

Pending: 0. Failing: 0. Failing check IDs: none.

Watched items (from `gh run view 45998973303 --log`):
- Python: setup-python "Resolved .python-version as 3.12", "Successfully set up CPython (3.12.16)" — satisfies floor >=3.11.
- Deps: `uv sync --locked --all-extras --dev` — "Downloading pipecat-ai (12.0MiB)", "Installed 104 packages in 1.09s", "+ pipecat-ai==1.17.0". No torch in log (0 matches). Unit job total 31 s (12:28:56→12:29:27).
- e2e excluded: CI runs `pytest tests/unit` only ("257 passed in 9.05s", coverage 84.77% ≥ 80); tests/e2e never invoked; pyproject addopts also has `-m 'not e2e'`.

Out-of-scope finding (record, not a CI failure; propose follow-up spec): `.github/workflows/ci-python.yml` (unchanged on this branch vs origin/main) runs only `tests/unit` (257 tests). `tests/acceptance` and `tests/property` — incl. all 47 AC-011 tests and 4 property tests — are NOT run in CI; contract job prints "No contract tests configured"; integration job is a no-op ("no tests ran" / directory absent). The 853-test suite is verified only locally (phase-1 evidence above). Pre-existing CI gap, not introduced by spec 011.

Round 1 verdict: PASS (all checks terminal; every non-skipped check bucket=pass).
last log excerpt: "257 passed in 9.05s" / "Required test coverage of 80% reached. Total coverage: 84.77%"

## Quality gates

# Report — 011-voice-media-pipeline

Pipeline mode: full. Conformance tier: mvp. Branch: spec/011-voice-media-pipeline.

## Verifier verdict (carried forward)

PASS (25-verification.md, re-verification attempt 2, phase 1). Attempt 1 FAILed on `traceability`, `test-suite`, `env-docs`; all three resolved at attempt 2.

## Mutation score

skipped — mvp tier (mutation testing is a production-tier gate, docs/spec-pipeline/coder.md §Conformance tiers). No survivors, no equivalent mutants.

## Equivalent mutants

none (mutation not run).

## Complexity summary (carried from Refactorer / Verifier)

command: uv run ruff check .   (C90 enabled, mccabe max-complexity = 6)
exit: 0
at: 2026-11-27T12:15:18Z

Design-principles gate: 0 FAIL, 98 WARN (spec-011 WARNs listed in 25-verification.md, flagged to Architect). bandit clean.

## Final test status

command: uv run pytest
exit: 0
at: 2026-11-27T12:27:46Z
Test-run hash: 7bf98f277977d2c853ad9fbfb15f9aa3aabf0c2b4046eb6299f3e126468e9e17
result: 853 passed, 5 deselected (own re-run; reuse check returned RERUN exit-nonzero because the recorded first evidence block was attempt 1's failing run). Hash identical before and after the run.

## Remediation record

- Phase 1: BLOCKs `traceability`, `test-suite`, `env-docs` — resolved at phase-1 attempt 2.
- Phase 2: none. Phase 3: none.

## Deviations and follow-ups

- **Python floor 3.11 (ADR 0002):** `requires-python` `>=3.10` → `>=3.11`; mypy `python_version` 3.11; `uv.lock` re-resolved (109 packages; `uv lock --check` exit 0). Follow-up: ruff `target-version = "py310"` is now below the floor and still needs raising.
- **Known voice limitations (to be validated in spec 008):**
  - no barge-in while the LLM is thinking;
  - disclosure-TTS failure is ignored by the caller;
  - Twilio Media Streams signature scheme unverified live;
  - Deepgram and Google providers never run live.
- **Docs added:** ADR 0001–0003, `docs/operations/` (incl. puesta-en-marcha).

PR: https://github.com/RexiAI/recepcionista-ai/pull/19 (10 task commits + docs commit + 1 record commit)

## 40-deploy.md

# 40-deploy — Deploy verification (stage 5c)

## Classification check
command: ls vercel.json package.json; git ls-files '*package.json'
exit: 2 (no vercel.json, no package.json, no frontend framework dependency)
at: 2026-11-27T12:31:57Z

Repo is Python/FastAPI backend (pyproject.toml, uv.lock). No Vercel project linked.

Deploy URL: n/a
Build status: skip
Health check status: skip
E2E verdict: skip
Timestamp: 2026-11-27T12:31:57Z
Phase-3 attempts: 0

Verdict: SKIPPED — Non-frontend repo — deploy verification not applicable

## 45-decisions.md

Condition: Pipeline mode for /tmp/opencode/ra-011/specs/011-voice-media-pipeline
Options: lite, full
Chosen: full
Why: classifier: 37 named path(s) include '/v1/voice/media-stream', outside docs/, specs/, *.md and scripts/
Reversibility: append a new entry with an explicit lite or full token
At: 2026-11-27T11:29:28Z

