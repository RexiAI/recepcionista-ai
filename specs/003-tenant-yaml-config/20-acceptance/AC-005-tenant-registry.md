# AC-005: Per-tenant containers and resolution

## AC-005-01 — Resolve by called number
Given tenants acme (voice.phone_number "+13055550120") and beta (voice.phone_number "+13055550121")
When the registry resolves by_called_number("+13055550121")
Then the beta container is returned

## AC-005-02 — Resolve by WhatsApp phone_number_id
Given tenant acme with whatsapp.phone_number_id "1001"
When the registry resolves by_whatsapp_phone_number_id("1001")
Then the acme container is returned

## AC-005-03 — No match returns None, no default fallback
Given tenants acme and default loaded
When the registry resolves by_called_number("+13055550199") which no tenant owns
Then None is returned

## AC-005-04 — whatsapp_followup tenant has no voice adapter
Given tenant beta with contact_mode "whatsapp_followup" and no voice section
When its container is built
Then building succeeds and beta is not resolvable by any called number

## AC-005-05 — Policy keys no longer in Settings
Given the Settings model
When its fields are inspected
Then it has database_url and webhook_secret and has none of owner_phone, slot_length_minutes, booking_horizon_days, calendar_timezone

## AC-005-06 — Resolve by telephony number
Given tenant beta (whatsapp_followup) with telephony.phone_number "+34910000000"
When the registry resolves by_telephony_number("+34910000000")
Then the beta container is returned

## AC-005-07 — Telephony lookup with no match returns None
Given no tenant has telephony.phone_number "+34919999999"
When the registry resolves by_telephony_number("+34919999999")
Then None is returned
