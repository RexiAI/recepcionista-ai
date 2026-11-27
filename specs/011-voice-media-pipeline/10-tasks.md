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
