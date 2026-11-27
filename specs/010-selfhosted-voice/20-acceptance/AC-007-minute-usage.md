# AC-007: Monthly voice minute usage

## AC-007-01 — Duration accumulates
Given tenant usage for 2026-11 is 600 seconds
When a call of 125 seconds ends
Then usage for 2026-11 is 725 seconds

## AC-007-02 — Same call counted once
Given call "c1" of 60 seconds was already recorded
When end-of-call for "c1" is processed again
Then usage is unchanged

## AC-007-03 — Month in tenant timezone
Given a tenant in "Europe/Madrid" and a call starting 2026-11-30T23:30Z
When the call ends
Then its seconds are recorded under month 2026-12

## AC-007-04 — Remaining seconds
Given plan.voice_minutes_per_month 90 and usage 5000 seconds
When remaining_seconds is computed
Then it is 400

## AC-007-05 — Remaining floored at zero
Given plan.voice_minutes_per_month 90 and usage 5500 seconds
When remaining_seconds is computed
Then it is 0
