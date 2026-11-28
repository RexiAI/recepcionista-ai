# AC-015: Cancelled turns and per-stage latency

Task 3. A cancelled turn is logged as cancelled; per-stage latency keeps working for the turns that
complete, and a cancelled turn cannot pollute the next turn's numbers.

## AC-015-12 — A cancelled turn is logged as cancelled, not as a slow turn
Given a held-open turn cancelled before any audio
And a following turn that completes and speaks
When the call's log records are read
Then exactly one `turn cancelled` INFO record names the tenant and the call
And the cancelled turn has no `turn latency` record
And the following turn has exactly one `turn latency` record with `stt_ms`, `llm_ms` and `tts_ms`

## AC-015-13 — A turn interrupted while speaking keeps its latency record
Given a reply that already emitted its first audio frame, so its `turn latency` record exists
When the caller speaks and interrupts it
Then a `clear` is sent
And that `turn latency` record is still present exactly once
And one `turn cancelled` record is added
