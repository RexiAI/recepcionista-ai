# AC-006: Languages and disclosure

## AC-006-01 — Spanish disclosure first
Given a tenant with locale "es-ES"
When a call starts
Then the first bot utterance is the Spanish disclosure text, spoken with tts.voices["es"]

## AC-006-02 — English disclosure first
Given a tenant with locale "en-US"
When a call starts
Then the first bot utterance is the English disclosure text, spoken with tts.voices["en"]

## AC-006-03 — LatAm Spanish maps to es
Given STT detects "es-MX" for a caller turn
When the bot replies
Then the reply uses tts.voices["es"]

## AC-006-04 — Unsupported language falls back to locale
Given a tenant with locale "es-ES" and STT detects "fr-FR"
When the bot replies
Then the reply uses tts.voices["es"]
