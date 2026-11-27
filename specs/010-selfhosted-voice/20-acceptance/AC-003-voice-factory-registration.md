# AC-003: selfhosted registered in voice factory

## AC-003-01 — Factory builds selfhosted platform
Given the default VoiceProviderFactory and a valid selfhosted tenant
When the voice platform is built
Then it is a SelfHostedVoicePlatform with vendor name "selfhosted"

## AC-003-02 — End-of-call payload normalized
Given a selfhosted end-of-call payload with call_id, called_number, duration_seconds, detected_languages, outcome, ended_at
When POSTed to /webhooks/voice/selfhosted/end-of-call with a valid signature
Then an EndOfCallEvent with those values is handled for the tenant owning called_number

## AC-003-03 — Missing called_number rejected
Given a selfhosted end-of-call payload without called_number
When POSTed with a valid signature
Then the response is 400 INVALID_PAYLOAD

