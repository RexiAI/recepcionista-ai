# AC-006: Voice webhook resolves tenant

## AC-006-01 — Called number captured from in_memory payload
Given a valid in_memory end-of-call payload with called_number "+13055550120"
When InMemoryVoicePlatform normalizes it
Then the EndOfCallEvent has called_number "+13055550120"

## AC-006-02 — Non-E.164 called number is a parse error
Given an in_memory payload with called_number "555-1234"
When InMemoryVoicePlatform normalizes it
Then it returns Err VoiceParseError with field "called_number"

## AC-006-03 — Missing called number returns 400
Given an in_memory payload with no called_number
When it is posted to /webhooks/voice/in_memory/end-of-call with a valid signature
Then the response is 400 with code "INVALID_PAYLOAD" mentioning "called_number"

## AC-006-04 — Unknown tenant returns 404 and is logged
Given no tenant owns "+13055550199"
When a valid signed in_memory payload with called_number "+13055550199" is posted
Then the response is 404 with code "UNKNOWN_TENANT"
And a log record contains "+13055550199" and "in_memory"

## AC-006-05 — Matched tenant's adapters handle the call
Given tenants acme (owner_phone "+13055550111", voice.phone_number "+13055550120") and beta (owner_phone "+13055550112")
And a call session exists for the call id
When a valid signed in_memory payload with called_number "+13055550120" is posted
Then the response is 200 and the owner SMS is sent to "+13055550111"

## AC-006-06 — Signature still checked first
Given an unsigned request with a body for an unknown tenant
When it is posted to /webhooks/voice/in_memory/end-of-call
Then the response is the existing signature-failure status, not 404 UNKNOWN_TENANT
