# AC-009: Per-tenant-country phone validation

## AC-009-01 — ES tenant with Spanish owner accepted
Given a valid tenant mapping with country "ES" and owner_phone "+34612345678"
When it is validated
Then validation succeeds

## AC-009-02 — ES tenant with US owner refused
Given a valid tenant mapping with country "ES" and owner_phone "+13055550101"
When it is validated
Then validation fails naming key "owner_phone"

## AC-009-03 — US tenant with +1 305 owner accepted
Given a valid tenant mapping with country "US" and owner_phone "+13055550101"
When it is validated
Then validation succeeds

## AC-009-04 — US tenant with Spanish voice number refused
Given a valid ai_voice tenant mapping with country "US" and voice.phone_number "+34912345678"
When it is validated
Then validation fails naming key "voice.phone_number"

## AC-009-05 — Telephony number checked against tenant country
Given a valid tenant mapping with country "ES" and telephony.phone_number "+13055550102"
When it is validated
Then validation fails naming key "telephony.phone_number"

## AC-009-06 — Well-formed but invalid number refused
Given a valid tenant mapping with country "ES" and owner_phone "+34000000000"
When it is validated
Then validation fails naming key "owner_phone"

## AC-009-07 — SMS to owner in ES tenant delivered
Given the SMS gateway built for an ES tenant
When send("+34612345678", "nueva llamada") is called
Then it returns Ok and the message is recorded

## AC-009-08 — SMS to foreign number from ES tenant refused
Given the SMS gateway built for an ES tenant
When send("+13055550101", "x") is called
Then it returns Err with kind INVALID_RECIPIENT and nothing is recorded

## AC-009-09 — SMS gateway no longer US-only
Given the SMS gateway source module app/adapters/sms/in_memory.py
When it is read
Then it does not reference is_us_e164
