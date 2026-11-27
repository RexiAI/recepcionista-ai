# AC-002: YAML schema accepts selfhosted voice

## AC-002-01 — Valid selfhosted tenant accepted
Given a valid tenant mapping with voice.provider "selfhosted" and a complete voice.selfhosted block
When validated
Then validation succeeds and first_response_budget_ms is 1500

## AC-002-02 — selfhosted without block rejected
Given voice.provider "selfhosted" and no voice.selfhosted
When validated
Then validation fails naming key "voice.selfhosted"

## AC-002-03 — Block with in_memory rejected
Given voice.provider "in_memory" and a voice.selfhosted block
When validated
Then validation fails naming key "voice.selfhosted"

## AC-002-04 — Unsupported LLM provider rejected
Given voice.selfhosted.llm.provider "openai"
When validated
Then validation fails naming key "voice.selfhosted.llm.provider"

## AC-002-05 — Groq LLM accepted
Given voice.selfhosted.llm.provider "groq"
When validated
Then validation succeeds

## AC-002-06 — Zadarma telephony rejected
Given voice.selfhosted.telephony.provider "zadarma"
When validated
Then validation fails naming key "voice.selfhosted.telephony.provider"

## AC-002-07 — Literal secret rejected
Given voice.selfhosted.stt contains key "api_key" with value "abc"
When validated
Then validation fails naming key "voice.selfhosted.stt.api_key"

## AC-002-08 — Missing TTS language voice rejected
Given voice.selfhosted.tts.voices has only key "es"
When validated
Then validation fails naming key "voice.selfhosted.tts.voices"

## AC-002-09 — Budget zero rejected
Given voice.selfhosted.first_response_budget_ms 0
When validated
Then validation fails naming key "voice.selfhosted.first_response_budget_ms"

## AC-002-10 — Unset secret env var fails startup
Given a selfhosted tenant file whose llm.api_key_env names an unset env var
When tenant configs are loaded
Then TenantConfigError names the file, key "voice.selfhosted.llm.api_key_env" and the env var name, not a value
