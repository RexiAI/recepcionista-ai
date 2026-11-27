# Task 3 — Pipeline assembly from tenant config

## AC-011-10 — Providers configured from tenant settings
Given tenant settings stt.model "nova-3", tts.voices {es: "es-ES-Neural2-A", en: "en-US-Neural2-F"}, llm deepseek
When the pipeline factory builds the pipeline
Then the STT is Deepgram with model "nova-3" and language "multi"
And the LLM client is the one from `LlmProviderRegistry.build` with thinking disabled
And the TTS is Google
And audio in/out is μ-law 8 kHz via the Twilio serializer

## AC-011-11 — Secrets read from named env vars
Given `stt.api_key_env` "DG_KEY"=“k1” and `tts.credentials_env` "GCP_CREDS"="c1" in env
When the pipeline is built
Then the Deepgram client receives "k1" and the Google client receives "c1"

## AC-011-12 — Missing secret env var closes the call
Given env var "DG_KEY" is unset
When a call starts for the tenant
Then the socket is closed, an ERROR log names "DG_KEY"
And no log record contains any secret value
And no provider client was constructed

## AC-011-13 — Tools are the spec-010 booking tools
Given a fake LLM that requests tool `find_slots`
When a caller turn is processed
Then the tool runs through `BookingTools.execute` against the tenant calendar fake

## AC-011-36 — STT and TTS built through registries
Given an `SttProviderRegistry` with `deepgram` registered and a `TtsProviderRegistry` with `google` registered
When the pipeline factory builds the pipeline for a tenant with stt.provider `deepgram` and tts.provider `google`
Then each service is the one returned by the registered builder for that name

## AC-011-37 — New vendor needs one registration only
Given a test registers STT builder `fake-stt` and TTS builder `fake-tts`
And a tenant YAML with stt.provider `fake-stt` and tts.provider `fake-tts`
When a call runs through the media-stream route
Then the fake services are used, with no change to route or pipeline code

## AC-011-38 — Unregistered provider rejected at load
Given tenant YAML with stt.provider `nosuch`
When tenant config is loaded
Then loading fails with a message naming `stt` and `nosuch`
And the same holds for tts.provider `nosuch` naming `tts`
