# AC-001: Tenant config schema

## AC-001-01 — Valid ai_voice tenant is accepted
Given a tenant mapping with every required key, contact_mode "ai_voice", a voice section and a whatsapp section
When it is validated as TenantConfig
Then validation succeeds and tenant_id equals the given value

## AC-001-02 — Valid whatsapp_followup tenant without voice is accepted
Given a valid tenant mapping with contact_mode "whatsapp_followup" and no voice section
When it is validated
Then validation succeeds

## AC-001-03 — Unknown contact_mode rejected
Given a valid tenant mapping with contact_mode "sms"
When it is validated
Then validation fails naming key "contact_mode"

## AC-001-04 — ai_voice without voice rejected
Given a valid tenant mapping with contact_mode "ai_voice" and no voice section
When it is validated
Then validation fails naming key "voice"

## AC-001-05 — Missing whatsapp section rejected
Given a valid tenant mapping with no whatsapp section
When it is validated
Then validation fails naming key "whatsapp"

## AC-001-06 — Invalid IANA timezone rejected
Given a valid tenant mapping with timezone "Mars/Olympus"
When it is validated
Then validation fails naming key "timezone"

## AC-001-07 — Unknown nested key rejected
Given a valid tenant mapping with an extra key "colour" under calendar
When it is validated
Then validation fails naming key "calendar.colour"

## AC-001-08 — Unknown calendar provider rejected
Given a valid tenant mapping with calendar.provider "outlook"
When it is validated
Then validation fails naming key "calendar.provider"

## AC-001-09 — Non-E.164 phone rejected
Given a valid tenant mapping with voice.phone_number "555-1234"
When it is validated
Then validation fails naming key "voice.phone_number"

## AC-001-10 — Slot integers must be at least 1
Given a valid tenant mapping with slots.max_options 0
When it is validated
Then validation fails naming key "slots.max_options"

## AC-001-11 — Env reference must be an env var name
Given a valid tenant mapping with calendar.api_key_env "sk_live_abc"
When it is validated
Then validation fails naming key "calendar.api_key_env"

## AC-001-12 — Not-yet-implemented provider rejected
Given a valid tenant mapping with calendar.provider "calcom"
When it is validated
Then validation fails naming key "calendar.provider"

## AC-001-13 — meta_cloud rejected until implemented
Given a valid tenant mapping with whatsapp.provider "meta_cloud"
When it is validated
Then validation fails naming key "whatsapp.provider"

## AC-001-14 — Valid locale and country accepted
Given a valid tenant mapping with locale "es-ES" and country "ES"
When it is validated
Then validation succeeds

## AC-001-15 — Malformed locale rejected
Given a valid tenant mapping with locale "spanish"
When it is validated
Then validation fails naming key "locale"

## AC-001-16 — Malformed country rejected
Given a valid tenant mapping with country "esp"
When it is validated
Then validation fails naming key "country"

## AC-001-17 — Country not in ISO-3166 list rejected
Given a valid tenant mapping with country "ZZ"
When it is validated
Then validation fails naming key "country"

## AC-001-18 — Locale region not in ISO-3166 list rejected
Given a valid tenant mapping with locale "es-ZZ"
When it is validated
Then validation fails naming key "locale"

## AC-001-19 — retell voice provider rejected
Given a valid tenant mapping with voice.provider "retell"
When it is validated
Then validation fails naming key "voice.provider"

## AC-001-20 — vapi voice provider rejected
Given a valid tenant mapping with voice.provider "vapi"
When it is validated
Then validation fails naming key "voice.provider"

## AC-001-21 — Valid plan accepted
Given a valid tenant mapping with contact_mode "ai_voice" and plan {id "es_whatsapp_voice_60", voice_minutes_per_month 90, whatsapp_followups_per_month 90}
When it is validated
Then validation succeeds

## AC-001-22 — Unknown plan id rejected
Given a valid tenant mapping with plan.id "gold"
When it is validated
Then validation fails naming key "plan.id"

## AC-001-23 — Negative voice minutes rejected
Given a valid tenant mapping with plan.voice_minutes_per_month -1
When it is validated
Then validation fails naming key "plan.voice_minutes_per_month"

## AC-001-24 — Negative WhatsApp followups rejected
Given a valid tenant mapping with plan.whatsapp_followups_per_month -1
When it is validated
Then validation fails naming key "plan.whatsapp_followups_per_month"

## AC-001-25 — ai_voice with zero voice minutes rejected
Given a valid tenant mapping with contact_mode "ai_voice" and plan.voice_minutes_per_month 0
When it is validated
Then validation fails naming key "plan.voice_minutes_per_month"

## AC-001-26 — whatsapp_followup with zero voice minutes accepted
Given a valid tenant mapping with contact_mode "whatsapp_followup", no voice section, plan.id "es_whatsapp_30" and plan.voice_minutes_per_month 0
When it is validated
Then validation succeeds

## AC-001-27 — Missing plan rejected
Given a valid tenant mapping with no plan block
When it is validated
Then validation fails naming key "plan"

## AC-001-28 — telephony.phone_number accepted
Given a valid whatsapp_followup tenant mapping with telephony.phone_number "+34910000000"
When it is validated
Then validation succeeds

## AC-001-29 — Non-E.164 telephony number rejected
Given a valid tenant mapping with telephony.phone_number "910000000"
When it is validated
Then validation fails naming key "telephony.phone_number"

## AC-001-30 — Unknown key under telephony rejected
Given a valid tenant mapping with telephony.provider "twilio"
When it is validated
Then validation fails naming key "telephony.provider"
