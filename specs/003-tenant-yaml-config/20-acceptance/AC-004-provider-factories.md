# AC-004: Provider factories

## AC-004-01 — Builds in_memory calendar with tenant slot length and timezone
Given a tenant with calendar.provider "in_memory", slots.slot_length_minutes 30, timezone "Europe/Madrid"
When CalendarProviderFactory builds for the tenant
Then the result is an InMemoryCalendarGateway whose free slots are 30 minutes long in Europe/Madrid

## AC-004-02 — Builds in_memory messaging
Given a tenant with whatsapp.provider "in_memory"
When MessagingProviderFactory builds for the tenant
Then the result is an InMemoryMessagingGateway

## AC-004-03 — Builds voice adapter by name
Given a tenant with voice.provider "in_memory"
When VoiceProviderFactory builds for the tenant
Then the result is an InMemoryVoicePlatform

## AC-004-04 — Unregistered provider is a startup error
Given a fresh CalendarProviderFactory with no registrations
And a tenant "acme" with calendar.provider "in_memory"
When the factory builds for the tenant
Then TenantConfigError is raised naming "acme" and "in_memory"

## AC-004-07 — Every schema-accepted provider is registered by default
Given the default Calendar, Messaging and Voice factories
When each provider name in the schema enums is looked up
Then every name has a registration

## AC-004-05 — New provider via one registration
Given a fresh CalendarProviderFactory with register("fake", builder) called
And a tenant with calendar.provider "fake"
When the factory builds for the tenant
Then the builder's returned object is the result

## AC-004-06 — Duplicate registration rejected
Given a CalendarProviderFactory with "in_memory" registered
When register("in_memory", builder) is called again
Then an error is raised
