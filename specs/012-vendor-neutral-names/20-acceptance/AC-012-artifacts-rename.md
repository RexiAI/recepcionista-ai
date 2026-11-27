# AC-012 (Task 2): Env/deploy artifacts and tenant example renamed

## AC-012-08 — .env.example and .kamal/secrets use new names
Given `.env.example` and `.kamal/secrets`
When read
Then each contains `RECEPTIONIST_MESSAGING_VERIFY_TOKEN` and `RECEPTIONIST_MESSAGING_APP_SECRET`
And neither contains `RECEPTIONIST_META_`

## AC-012-09 — Tenant example uses role-based example names
Given `config/tenants/example.yml`
When read
Then it contains `CALENDAR_API_KEY_EXAMPLE`, `MESSAGING_ACCESS_TOKEN_EXAMPLE`, `RECEPTIONIST_MESSAGING_APP_SECRET`, `RECEPTIONIST_MESSAGING_VERIFY_TOKEN`
And contains none of `CALCOM_API_KEY_EXAMPLE`, `CALENDLY_PAT_EXAMPLE`, `WHATSAPP_TOKEN_EXAMPLE`, `RECEPTIONIST_META_`

## AC-012-10 — Provider identifiers kept
Given `config/tenants/example.yml`
When read
Then it still contains `provider: calcom`, `provider: calendly` and `meta_cloud`
And the file loads as a valid `TenantConfig`
