# AC-001: Voice platform adapter protocol

## AC-001-09 — Vendor payloads normalize to one event
Given a Retell end-of-call payload and a Vapi end-of-call payload describing
  the same call
When each vendor adapter normalizes its payload
Then both produce an EndOfCallEvent with equal call id, duration, cost, detected
  languages, and outcome

## AC-001-10 — Malformed payload yields a typed parse error
Given a vendor payload missing a required field
When the vendor adapter normalizes it
Then a typed parse error is returned
And no EndOfCallEvent is produced
