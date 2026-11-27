# Task 8 — Real-provider smoke tests (`e2e`)

## AC-011-32 — Deepgram transcribes ES and EN fixtures
Given `RECEPTIONIST_STT_API_KEY` is set
When the ES fixture and the EN fixture are streamed to Deepgram via the pipeline STT
Then each yields a non-empty final transcript tagged es-* and en-* respectively

## AC-011-33 — Google TTS speaks both voices
Given `RECEPTIONIST_TTS_CREDENTIALS` is set
When each configured voice synthesizes a short sentence
Then non-empty audio is returned for both

## AC-011-34 — Full turn with real providers
Given `RECEPTIONIST_STT_API_KEY`, `RECEPTIONIST_TTS_CREDENTIALS` and `RECEPTIONIST_LLM_API_KEY` are set
When a scripted caller audio is fed into the pipeline (disclosure then one turn)
Then outbound audio is produced and `first_response_ms` is recorded and logged

## AC-011-35 — Skip with reason when credentials absent
Given `RECEPTIONIST_STT_API_KEY` is unset
When the e2e suite runs with `-m e2e`
Then the Deepgram tests are reported skipped with a reason naming `RECEPTIONIST_STT_API_KEY`

## AC-011-39 — E2E tests use only role-based env names
Given the files under `tests/e2e/`
When grepped for `DEEPGRAM_|DEEPSEEK_|GOOGLE_|TWILIO_|GROQ_`
Then there is no match
