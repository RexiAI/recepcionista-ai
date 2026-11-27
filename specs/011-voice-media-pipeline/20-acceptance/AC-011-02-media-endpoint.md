# Task 2 — Media-stream WebSocket endpoint

## AC-011-04 — Valid handshake and start accepted
Given a selfhosted tenant "t1" with telephony auth token in env
And a WebSocket handshake to `/v1/voice/media-stream` with a valid `X-Twilio-Signature`
When `connected` and `start` (customParameters.tenant_id "t1", callSid "CA1", streamSid "MZ1") arrive
Then the pipeline is built for "t1" with call_id "CA1"

## AC-011-05 — Invalid signature rejected before side effects
Given a handshake with a wrong `X-Twilio-Signature`
When the socket connects
Then it is closed with code 1008
And no STT, LLM or TTS client was constructed

## AC-011-06 — Missing signature rejected
Given a handshake without `X-Twilio-Signature`
When the socket connects
Then it is closed with code 1008 and no provider client was constructed

## AC-011-07 — Unknown tenant rejected
Given a valid handshake
When `start` carries tenant_id "nope"
Then the socket is closed with code 1008 and no provider client was constructed

## AC-011-08 — Non-selfhosted tenant rejected
Given tenant "t2" whose voice.provider is not `selfhosted`
When `start` carries tenant_id "t2"
Then the socket is closed with code 1008

## AC-011-09 — No start within 10 s
Given a valid handshake
When 10 s pass on the injected clock with no `start`
Then the socket is closed and no call log, usage or session is written
