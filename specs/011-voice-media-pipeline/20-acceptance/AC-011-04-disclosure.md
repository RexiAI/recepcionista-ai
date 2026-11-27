# Task 4 — Disclosure first

## AC-011-14 — First audio is the disclosure in tenant language
Given tenant locale "es-ES" and fake TTS
When `start` arrives
Then the first text sent to TTS is `DISCLOSURE_ES` with voice `tts.voices.es`
And its audio is the first `media` message sent to Twilio

## AC-011-15 — English tenant
Given tenant locale "en-US"
When `start` arrives
Then the first text sent to TTS is `DISCLOSURE_EN` with voice `tts.voices.en`

## AC-011-16 — Disclosure not interruptible
Given the disclosure audio is still playing
When caller speech starts and a final transcript "hola" arrives
Then no `clear` message is sent, the disclosure audio completes
And the fake LLM received no turn from "hola" during the disclosure
