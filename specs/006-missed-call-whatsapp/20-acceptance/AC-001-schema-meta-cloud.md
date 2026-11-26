# AC-001: Schema — meta_cloud provider and telephony routing

## AC-001-01 — meta_cloud tenant loads
Given a tenant file with whatsapp.provider meta_cloud, access_token_env and app_secret_env naming set env vars, and templates.missed_call_followup "missed_call_v1"
When tenants are loaded
Then the tenant loads and its messaging gateway is a MetaCloudMessagingGateway

## AC-001-02 — meta_cloud without app_secret_env
Given a meta_cloud tenant file without whatsapp.app_secret_env
When tenants are loaded
Then TenantConfigError names the file and key whatsapp.app_secret_env

## AC-001-03 — meta_cloud without follow-up template
Given a meta_cloud tenant file without whatsapp.templates.missed_call_followup
When tenants are loaded
Then TenantConfigError names key whatsapp.templates.missed_call_followup

## AC-001-04 — whatsapp_followup requires telephony number
Given a tenant with contact_mode whatsapp_followup and no telephony section
When tenants are loaded
Then TenantConfigError names key telephony.phone_number

## AC-001-05 — invalid telephony number
Given telephony.phone_number "612345678"
When tenants are loaded
Then TenantConfigError names key telephony.phone_number

## AC-001-06 — example.yml documents new keys
Given config/tenants/example.yml
When read
Then it contains telephony.phone_number, whatsapp.access_token_env, whatsapp.app_secret_env and whatsapp.templates.missed_call_followup

## AC-001-07 — optional price and address load
Given staff "Ana" with price_minor_units 2500, business.currency "EUR", business.address "Calle Mayor 1"
When tenants are loaded
Then the tenant loads with those values

## AC-001-08 — price without currency
Given staff "Ana" with price_minor_units 2500 and no business.currency
When tenants are loaded
Then TenantConfigError names key business.currency

## AC-001-09 — negative price
Given staff "Ana" with price_minor_units -1
When tenants are loaded
Then TenantConfigError names key staff.0.price_minor_units

## AC-001-10 — no price, no business section
Given a tenant without business section and no staff prices
When tenants are loaded
Then the tenant loads
