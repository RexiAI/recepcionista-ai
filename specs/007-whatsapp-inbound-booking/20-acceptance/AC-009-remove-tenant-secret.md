# AC-009: Remove per-tenant whatsapp.app_secret_env

## AC-009-01 — app_secret_env is rejected
Given a meta_cloud tenant YAML containing whatsapp.app_secret_env
When it is loaded
Then a validation error names whatsapp.app_secret_env

## AC-009-02 — meta_cloud loads without app_secret_env
Given a meta_cloud tenant with access_token_env and templates.missed_call_followup and no app_secret_env
When it is loaded
Then it validates

## AC-009-03 — access_token_env still required
Given a meta_cloud tenant without whatsapp.access_token_env
When it is loaded
Then a validation error names whatsapp.access_token_env

## AC-009-04 — example.yml documents the global secret
When config/tenants/example.yml is read
Then it contains "RECEPTIONIST_META_APP_SECRET"
And it does not contain "app_secret_env"
