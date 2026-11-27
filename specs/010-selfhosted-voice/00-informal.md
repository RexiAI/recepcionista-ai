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
