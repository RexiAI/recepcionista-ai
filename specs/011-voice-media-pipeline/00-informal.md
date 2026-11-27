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
