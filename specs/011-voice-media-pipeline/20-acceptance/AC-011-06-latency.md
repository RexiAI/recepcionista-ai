# Task 6 — Latency

## AC-011-23 — Per-stage latency logged
Given an injected clock: speech end t=0, final transcript t=0.2 s, reply text t=0.7 s, first TTS frame t=0.9 s
When the turn completes
Then one structured record has stt_ms=200, llm_ms=500, tts_ms=200, tenant_id and call_id

## AC-011-24 — First response reported at call end
Given the same clock and the first reply
When the call ends
Then `report_first_response` is called with first_response_ms=900 for that tenant and call

## AC-011-25 — Over-budget warning
Given first_response_budget_ms 1500 and a first response of 1600 ms
When the call ends
Then a WARNING log with tenant id and call id is emitted

## AC-011-26 — No secrets in logs
Given secret env values set for STT, LLM and TTS
When a full fake call runs
Then no captured log record contains any of those values
