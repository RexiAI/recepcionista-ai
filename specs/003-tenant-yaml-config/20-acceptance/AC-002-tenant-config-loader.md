# AC-002: Tenant config loader

## AC-002-01 — Loads all tenant files, skips example.yml
Given a tenants directory with acme.yml, beta.yml and example.yml, all valid
When tenants are loaded
Then the result has exactly keys "acme" and "beta"

## AC-002-02 — Directory taken from RECEPTIONIST_TENANTS_DIR
Given RECEPTIONIST_TENANTS_DIR points to a temp directory containing acme.yml
When tenants are loaded
Then the result has key "acme"

## AC-002-03 — Malformed YAML names the file
Given acme.yml contains "tenant_id: [unclosed"
When tenants are loaded
Then TenantConfigError is raised and its message contains "acme.yml"

## AC-002-04 — Schema error names file and key
Given acme.yml has contact_mode "sms"
When tenants are loaded
Then TenantConfigError is raised and its message contains "acme.yml" and "contact_mode"

## AC-002-05 — File stem must match tenant_id
Given acme.yml contains tenant_id "beta"
When tenants are loaded
Then TenantConfigError is raised naming "acme.yml" and "tenant_id"

## AC-002-06 — Missing referenced env var
Given acme.yml has calendar.api_key_env "CALENDAR_API_KEY_ACME"
And env var CALENDAR_API_KEY_ACME is unset
When tenants are loaded
Then TenantConfigError is raised naming "acme.yml", "calendar.api_key_env" and "CALENDAR_API_KEY_ACME"

## AC-002-07 — Empty referenced env var treated as missing
Given acme.yml references env var X_KEY set to ""
When tenants are loaded
Then TenantConfigError is raised naming "X_KEY"

## AC-002-08 — Duplicate voice number across tenants
Given acme.yml and beta.yml both have voice.phone_number "+13055550120"
When tenants are loaded
Then TenantConfigError is raised naming "acme.yml", "beta.yml" and "voice.phone_number"

## AC-002-09 — Duplicate whatsapp phone_number_id across tenants
Given acme.yml and beta.yml both have whatsapp.phone_number_id "1001"
When tenants are loaded
Then TenantConfigError is raised naming "whatsapp.phone_number_id"

## AC-002-10 — Empty directory refused
Given a tenants directory containing only example.yml
When tenants are loaded
Then TenantConfigError is raised

## AC-002-11 — App refuses to start on invalid config
Given a tenants directory whose acme.yml is invalid
When the app is started
Then startup fails with TenantConfigError and no request is served

## AC-002-12 — Duplicate telephony number across tenants
Given acme.yml and beta.yml both have telephony.phone_number "+34910000000"
When tenants are loaded
Then TenantConfigError is raised naming "acme.yml", "beta.yml" and "telephony.phone_number"

## AC-002-13 — Telephony number colliding with another tenant's voice number
Given acme.yml has voice.phone_number "+13055550120"
And beta.yml has telephony.phone_number "+13055550120"
When tenants are loaded
Then TenantConfigError is raised naming "acme.yml" and "beta.yml"

## AC-002-14 — Same number in voice and telephony of one tenant allowed
Given acme.yml has voice.phone_number and telephony.phone_number both "+13055550120" and no other tenant uses it
When tenants are loaded
Then loading succeeds
