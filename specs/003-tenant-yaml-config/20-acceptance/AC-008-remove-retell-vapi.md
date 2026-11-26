# AC-008: Remove Retell/Vapi voice adapters

## AC-008-01 — Retell adapter module removed
Given the application package
When `importlib.import_module("app.adapters.voice.retell")` is called
Then ModuleNotFoundError is raised

## AC-008-02 — Vapi adapter module removed
Given the application package
When `importlib.import_module("app.adapters.voice.vapi")` is called
Then ModuleNotFoundError is raised

## AC-008-03 — Old Retell webhook path returns 404
Given a running app with valid tenants
When a correctly signed JSON object is posted to /webhooks/voice/retell/end-of-call
Then the response is 404 with code "UNKNOWN_VOICE_VENDOR"

## AC-008-04 — Old Vapi webhook path returns 404
Given a running app with valid tenants
When a correctly signed JSON object is posted to /webhooks/voice/vapi/end-of-call
Then the response is 404 with code "UNKNOWN_VOICE_VENDOR"

## AC-008-05 — Vendor map holds only in_memory
Given the app container built from valid tenants
When the voice vendor map keys are read
Then they are exactly {"in_memory"}
