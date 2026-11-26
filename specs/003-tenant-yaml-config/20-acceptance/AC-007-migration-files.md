# AC-007: Migration and committed tenant files

## AC-007-01 — example.yml validates
Given config/tenants/example.yml
When it is validated as TenantConfig
Then validation succeeds

## AC-007-02 — default.yml carries former .env policy values
Given config/tenants/default.yml
When it is loaded
Then slots.slot_length_minutes is 60, slots.booking_horizon_days is 7 and timezone is "America/New_York"

## AC-007-05 — Committed files use placeholder numbers
Given config/tenants/example.yml and config/tenants/default.yml
When both are loaded
Then every owner_phone, voice.phone_number and telephony.phone_number is between "+13055550100" and "+13055550199"
And example.yml and default.yml share no voice.phone_number or whatsapp.phone_number_id

## AC-007-03 — Real tenant files are gitignored
Given the repo .gitignore
When `git check-ignore config/tenants/acme.yml` is run
Then the path is ignored
And config/tenants/example.yml and config/tenants/default.yml are not ignored

## AC-007-04 — Removed env keys documented
Given the README
When it is read
Then it names RECEPTIONIST_TENANTS_DIR and lists the removed keys RECEPTIONIST_OWNER_PHONE, RECEPTIONIST_SLOT_LENGTH_MINUTES, RECEPTIONIST_BOOKING_HORIZON_DAYS, RECEPTIONIST_CALENDAR_TIMEZONE

## AC-007-06 — Committed files include a valid plan
Given config/tenants/example.yml and config/tenants/default.yml
When both are loaded
Then each has a plan whose id is one of "es_whatsapp_30", "es_whatsapp_voice_60", "us_premium_600"

## AC-007-07 — Placeholder files load and owner SMS succeeds
Given only config/tenants/default.yml in the tenants directory
When the app starts and the default tenant's SMS gateway sends to its owner_phone
Then startup succeeds and send returns Ok
