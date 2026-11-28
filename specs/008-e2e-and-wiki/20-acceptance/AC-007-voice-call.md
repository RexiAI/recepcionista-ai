# AC-007: Voice call with real providers

## AC-008-29 — Live call through Twilio, Deepgram, DeepSeek, Google
Given all voice env vars, `E2E_TELEPHONY_FROM_NUMBER`, `E2E_VOICE_NUMBER` and `E2E_PUBLIC_BASE_URL` set
And `live_server` reachable at `E2E_PUBLIC_BASE_URL`
When Twilio places a call to `E2E_VOICE_NUMBER` whose caller TwiML says a Spanish booking request
Then the media-stream handshake from Twilio passed the signature check
And at least one transcription and one bot audio frame were produced
And usage minutes > 0 are recorded for the tenant
And the Twilio call status becomes `completed` within 120 s by polling

## AC-008-30 — Live call skipped without a public URL
Given `E2E_PUBLIC_BASE_URL` is unset and `E2E_REQUIRED` is unset
When AC-008-29's test runs
Then it is skipped with a reason naming `E2E_PUBLIC_BASE_URL`

## AC-008-31 — Utterance during LLM thinking (known limitation)
Given an in-process call with real STT, LLM and TTS
When a second caller utterance arrives before the first bot audio
Then the call completes without error
And the second utterance is transcribed
And the test docstring states that no `clear` is sent while the LLM is thinking

## AC-008-32 — Spec-011 live smoke tests are part of the E2E run
Given `uv run pytest -m e2e --collect-only -q tests/e2e`
When collection runs
Then `test_s011_ac_011_32`, `test_s011_ac_011_33` and `test_s011_ac_011_34` are collected alongside the `test_s008_` tests
