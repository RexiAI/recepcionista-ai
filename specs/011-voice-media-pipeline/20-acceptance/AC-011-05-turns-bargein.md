# Task 5 — Conversation turns and barge-in

## AC-011-17 — Final transcript produces a spoken reply
Given the disclosure finished and fake LLM replies "¿Qué día le viene bien?"
When a final transcript "quiero cita" with language "es-ES" arrives
Then fake TTS synthesizes "¿Qué día le viene bien?" with voice `tts.voices.es`
And its audio is sent as `media` messages with the call's streamSid

## AC-011-18 — English turn uses English voice
Given a Spanish-locale tenant
When a final transcript with language "en-US" arrives
Then the reply is synthesized with `tts.voices.en`

## AC-011-19 — Unsupported language falls back to tenant locale
Given a Spanish-locale tenant
When a final transcript with language "fr-FR" arrives
Then the reply is synthesized with `tts.voices.es`

## AC-011-20 — Interim transcripts ignored
When only an interim transcript "quie" arrives
Then the fake LLM is not called

## AC-011-21 — Barge-in stops bot audio
Given a bot reply (not the disclosure) is being sent
When caller speech starts
Then no further `media` for that reply is sent
And a `{"event":"clear","streamSid":"MZ1"}` message is sent
And the next final transcript starts a new turn

## AC-011-22 — LLM failure spoken as generic error, call continues
Given the fake LLM returns an error
When a final transcript arrives
Then the tenant-locale generic error message is synthesized and sent
And the socket stays open
