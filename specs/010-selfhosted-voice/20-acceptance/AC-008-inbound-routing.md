# AC-008: Inbound routing with minute-limit fallback

## AC-008-01 — Quota available connects AI
Given a selfhosted tenant with remaining_seconds 400
And RECEPTIONIST_VOICE_MEDIA_STREAM_URL is "wss://media.example/stream"
When Twilio POSTs an inbound call to /v1/webhooks/twilio/voice signed with the tenant's telephony.auth_token_env token
Then the response TwiML contains <Connect><Stream> to "wss://media.example/stream"

## AC-008-02 — Quota exhausted falls back to WhatsApp follow-up
Given a selfhosted tenant with remaining_seconds 0
When Twilio POSTs a validly signed inbound call to /v1/webhooks/twilio/voice with CallSid "CA1"
Then the response TwiML is <Reject/> with no <Stream>
And the spec-006 missed-call follow-up is triggered once for "CA1"

## AC-008-03 — Fallback idempotent
Given the follow-up for CallSid "CA1" was already triggered
When the same inbound webhook is retried
Then no second follow-up is triggered

## AC-008-04 — Invalid signature
Given a selfhosted tenant and an inbound POST to /v1/webhooks/twilio/voice signed with a token other than the tenant's telephony.auth_token_env value
When received
Then the response is 403 and no TwiML stream or follow-up is produced

## AC-008-05 — Unknown called number
Given a validly signed inbound POST whose To matches no tenant
When received
Then the response is 404 UNKNOWN_TENANT

## AC-008-06 — Call not cut mid-call
Given a call connected with remaining_seconds 30
When the call lasts 300 seconds
Then the call is not terminated by the platform for quota and 300 seconds are recorded

## AC-008-07 — Media stream URL unset while minutes remain
Given a selfhosted tenant with remaining_seconds 400
And RECEPTIONIST_VOICE_MEDIA_STREAM_URL is unset
When Twilio POSTs a validly signed inbound call to /v1/webhooks/twilio/voice
Then the response is 503 MEDIA_STREAM_NOT_CONFIGURED and contains no <Stream>
