# AC-008: Registration, example config, docs

## AC-008-01 — calcom registered
Given the default CalendarProviderFactory and a valid calcom tenant with its api_key_env set
When the factory builds for the tenant
Then the result is a CalcomCalendarGateway

## AC-008-02 — calendly registered
Given the default CalendarProviderFactory and a valid calendly tenant with its api_key_env set
When the factory builds for the tenant
Then the result is a CalendlyCalendarGateway

## AC-008-03 — Missing secret stops startup
Given a calcom tenant file whose api_key_env names an unset env var
When tenant config is loaded at startup
Then TenantConfigError is raised naming the file, "calendar.api_key_env" and the env var name, not a value

## AC-008-04 — example.yml documents both providers and still validates
Given config/tenants/example.yml
When it is read and validated
Then it contains commented calcom and calendly calendar blocks with booking_email_domain and per-staff event_type_id
And the active calendar.provider is "in_memory" and validation succeeds

## AC-008-05 — README documents providers
Given README.md
When it is read
Then it lists Cal.com and Calendly as supported, Booksy as unsupported
And it states customer emails are synthetic, the real phone goes in Cal.com booking notes only and is never sent to Calendly, and confirmations go via WhatsApp
And it states Calendly Free allows one event type so multi-staff tenants need a paid plan
