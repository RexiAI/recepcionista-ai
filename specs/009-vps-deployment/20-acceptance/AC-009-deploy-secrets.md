# AC-009: Deploy secret list derived from settings and tenant *_env refs

## AC-009-17 — Platform secrets from Settings
Given an empty tenants dir
When scripts/deploy_secrets.py runs
Then it prints exactly RECEPTIONIST_ADMIN_SESSION_SECRET, RECEPTIONIST_META_APP_SECRET, RECEPTIONIST_META_VERIFY_TOKEN, RECEPTIONIST_TELEPHONY_AUTH_TOKEN, RECEPTIONIST_WEBHOOK_SECRET, sorted

## AC-009-18 — Tenant *_env refs included, de-duplicated
Given acme.yml with voice.selfhosted stt.api_key_env RECEPTIONIST_STT_API_KEY and telephony.auth_token_env RECEPTIONIST_TELEPHONY_AUTH_TOKEN, and beta.yml with calendar.api_key_env CALENDAR_API_KEY_BETA
When the script runs
Then output contains RECEPTIONIST_STT_API_KEY and CALENDAR_API_KEY_BETA, and RECEPTIONIST_TELEPHONY_AUTH_TOKEN exactly once

## AC-009-19 — example.yml ignored
Given a tenants dir containing only example.yml
When the script runs
Then output equals the AC-009-17 list

## AC-009-20 — Non-secret settings excluded
Given any tenants dir
When the script runs
Then output contains none of RECEPTIONIST_PUBLIC_BASE_URL, RECEPTIONIST_VOICE_MEDIA_STREAM_URL, RECEPTIONIST_DATABASE_URL, RECEPTIONIST_TENANTS_DIR, RECEPTIONIST_MESSAGE_LOG_RETENTION_DAYS

## AC-009-21 — Unclassified Settings field fails
Given Settings gains a field "new_thing" in neither the secret nor non-secret set
When the script runs
Then it exits non-zero naming "new_thing"

## AC-009-22 — Invalid *_env value fails
Given acme.yml has calendar.api_key_env "bad-name"
When the script runs
Then it exits non-zero naming "acme.yml" and "calendar.api_key_env"

## AC-009-23 — Malformed tenant YAML fails
Given acme.yml contains "tenant_id: [unclosed"
When the script runs
Then it exits non-zero naming "acme.yml"

## AC-009-24 — .env.example covers platform secrets
Given .env.example
When its variable names are read
Then it contains every name from AC-009-17 with an empty value

## AC-009-25 — No vendor-named variables in deployment artifacts
Given the Dockerfile, config/deploy.yml, .kamal/secrets, the deploy workflow, scripts added by this spec, .env.example and docs/runbooks/deploy.md
When env-var-shaped identifiers are extracted
Then none contains a vendor token (twilio, meta, whatsapp, deepgram, deepseek, groq, google, calcom, calendly, booksy, hetzner, backblaze, B2, ghcr), except names that are RECEPTIONIST_ + a Settings field and GITHUB_/RUNNER_ runner built-ins

## AC-009-26 — Vendor scan detects a violation
Given a deployment artifact containing TWILIO_AUTH_TOKEN
When the vendor scan runs
Then it fails naming TWILIO_AUTH_TOKEN and the file

## AC-009-27 — Canonical Settings names are allowed
Given .env.example containing RECEPTIONIST_META_APP_SECRET and the workflow using GITHUB_SHA
When the vendor scan runs
Then it passes
