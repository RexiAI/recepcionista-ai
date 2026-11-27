# AC-009: End-of-call handling and latency

## AC-009-01 — Call log and owner notification
Given a completed selfhosted call that booked a slot
When end-of-call is processed
Then a CallLogEntry with vendor "selfhosted" is stored
And the owner notification is sent to the tenant owner_phone as for existing calls

## AC-009-02 — Latency within budget logged
Given first_response_budget_ms 1500
When record_first_response is called with 900 ms
Then a log record has first_response_ms 900 and no WARNING for latency

## AC-009-03 — Latency over budget warns
Given first_response_budget_ms 1500
When record_first_response is called with 1800 ms
Then a WARNING log names the tenant id and call id with first_response_ms 1800

## AC-009-04 — No secrets in logs
Given env secrets for DeepSeek, Deepgram, Google and Twilio set to known values
When a full call is processed
Then no log record contains any of those values
