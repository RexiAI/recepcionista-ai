# AC-003: Twilio webhooks

## AC-003-01 — inbound call dials owner
Given tenant "t1" with telephony.phone_number "+34910000001" and owner_phone "+34600000009"
When a correctly signed POST /v1/webhooks/twilio/voice arrives with To "+34910000001"
Then the response is 200 TwiML with <Dial action=".../v1/webhooks/twilio/dial-status"> containing "+34600000009"

## AC-003-02 — no-answer triggers follow-up
Given tenant "t1"
When a signed dial-status POST arrives with To "+34910000001", From "+34600000001", CallSid "CA1", DialCallStatus "no-answer"
Then the follow-up service is invoked for t1 with call_id "CA1", caller "+34600000001", reason missed_call
And the response is 200 TwiML <Hangup/>

## AC-003-03 — busy triggers follow-up
Given tenant "t1"
When a signed dial-status POST arrives with DialCallStatus "busy"
Then the follow-up service is invoked with reason missed_call

## AC-003-04 — failed triggers follow-up
Given tenant "t1"
When a signed dial-status POST arrives with DialCallStatus "failed"
Then the follow-up service is invoked with reason missed_call

## AC-003-05 — answered call does nothing
Given tenant "t1"
When a signed dial-status POST arrives with DialCallStatus "completed"
Then the follow-up service is not invoked
And the response is 200

## AC-003-06 — invalid signature rejected first
Given any body
When a dial-status POST arrives with a wrong X-Twilio-Signature
Then the response is 403
And no tenant lookup or follow-up occurs

## AC-003-07 — missing auth token fails closed
Given RECEPTIONIST_TWILIO_AUTH_TOKEN is unset
When any Twilio webhook POST arrives
Then the response is 503

## AC-003-08 — unknown called number
Given no tenant has telephony.phone_number "+34910009999"
When a signed dial-status POST arrives with To "+34910009999"
Then the response is 404 UNKNOWN_TENANT
