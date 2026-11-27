# Task 9 — Migrate to role-based, vendor-neutral env var names

## AC-011-40 — Example config uses role-based env names
Given `config/tenants/example.yml`
When `voice.selfhosted` is read
Then telephony.account_sid_env is `RECEPTIONIST_TELEPHONY_ACCOUNT_SID`, telephony.auth_token_env is `RECEPTIONIST_TELEPHONY_AUTH_TOKEN`
And stt.api_key_env is `RECEPTIONIST_STT_API_KEY`, llm.api_key_env is `RECEPTIONIST_LLM_API_KEY`
And tts.credentials_env is `RECEPTIONIST_TTS_CREDENTIALS`

## AC-011-41 — No vendor-named voice env refs remain
Given `config/tenants/`, `tests/support/selfhosted.py` and `tests/**/test_s010_*.py`
When grepped for `DEEPGRAM_|DEEPSEEK_|GOOGLE_|GROQ_|TWILIO_` inside `*_env` values or env-name literals
Then there is no match

## AC-011-42 — Swapping a provider is a YAML change only
Given a tenant whose YAML changes llm.provider from `deepseek` to `groq` and keeps llm.api_key_env `RECEPTIONIST_LLM_API_KEY`
When the tenant config is loaded and the LLM client built
Then a Groq client is built reading `RECEPTIONIST_LLM_API_KEY`, with no code change
