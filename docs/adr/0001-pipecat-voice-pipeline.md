# ADR 0001 — Adopt Pipecat for the real-time voice pipeline

## Status

Accepted (spec 011, 2026-11-27)

## Context

The `ai_voice` plan needs an AI agent that answers inbound calls. The earlier plan was a hosted
voice platform (Retell/Vapi). `docs/research/voz-ia-self-hosted.md` §0 measured Retell at
0,1067 €/min (Vapi 0,075–0,118 €/min) — about 256 €/month per client at 2.400 min — while every
self-hosted architecture came out 6–10× cheaper. A hybrid architecture (own orchestration +
STT/TTS APIs + DeepSeek LLM) costs ~0,0223 €/min at the target volume with no GPU to operate.

## Decision

Use **Pipecat 1.17.0** (`pipecat-ai`, BSD-2-Clause, pinned in `uv.lock`) as the real-time
pipeline: Twilio Media Streams over WebSocket → **Deepgram** STT → **DeepSeek** LLM (tool
calling) → **Google** TTS. Providers are selected per tenant in YAML (see ADR 0003).

### Alternatives Considered

| Alternative | Pros | Cons |
|-------------|------|------|
| Retell / Vapi (hosted) | Zero ops, fast start | ~0,07–0,12 €/min; voice cost alone exceeds plan margin (`voz-ia-self-hosted.md` §0, §9) |
| LiveKit Agents | Mature, WebRTC-first | Telephony via SIP bridge adds a component; Pipecat has first-class Twilio serializer and native DeepSeek service (`voz-ia-self-hosted.md` table, line ~60) |
| Custom pipeline | No dependency | Must re-build VAD, turn-taking, frame cancellation, provider clients |

## Consequences

- Per-minute cost drops to API rates; we now own latency, turn-taking and uptime.
- Pipecat requires Python ≥ 3.11 (ADR 0002).
- Known gaps at time of writing: no barge-in while the LLM is thinking; Deepgram/Google never
  exercised against real providers; Twilio Media Streams handshake signature unverified against
  live Twilio (see `docs/operations/puesta-en-marcha.md` §Limitaciones conocidas de la voz).

## Compliance

Dependency pinned in `uv.lock`; adapter tests in CI; PR review for provider additions.

## Notes

- 2026-11-27: Decision recorded. Sources: `docs/research/voz-ia-self-hosted.md`,
  https://github.com/pipecat-ai/pipecat, `docs/research/costes-y-precios.md` §3.
