# AC-002: Kamal deploy config with TLS

## AC-002-01 — TLS and healthcheck configured
Given config/deploy.yml
When it is parsed
Then proxy.ssl is true, proxy.app_port is 8000 and proxy.healthcheck.path is "/health"

## AC-002-02 — Tenant and DB volumes mounted
Given config/deploy.yml
When volumes are read
Then they include "/srv/recepcionista/tenants:/data/tenants:ro" and "/srv/recepcionista/db:/data/db"

## AC-002-03 — Host and domain from env
Given config/deploy.yml
When it is read as text
Then the host, proxy.host and registry are ENV lookups (DEPLOY_HOST, APP_DOMAIN, REGISTRY_HOST), not literals

## AC-002-04 — No committed secret values
Given config/deploy.yml and every committed file under .kamal/
When scanned by scripts/check-no-hardcoded-secrets.sh and for IPv4 literals
Then no credential value and no IPv4 address is found

## AC-009-04 — Secret list rendered from derivation script
Given config/deploy.yml
When env.secret is rendered with tenants dir containing acme.yml (calendar.api_key_env CALENDAR_API_KEY_ACME)
Then env.secret equals the output of scripts/deploy_secrets.py for that dir, including CALENDAR_API_KEY_ACME

## AC-009-05 — Public URLs derived from APP_DOMAIN
Given APP_DOMAIN=api.example.test
When config/deploy.yml is rendered
Then RECEPTIONIST_PUBLIC_BASE_URL is "https://api.example.test" and RECEPTIONIST_VOICE_MEDIA_STREAM_URL is "wss://api.example.test/v1/voice/media-stream"

## AC-009-06 — Proxy does not cut long calls
Given config/deploy.yml
When proxy settings are read
Then response_timeout is ≥ 3600 and drain_timeout is ≥ 30
