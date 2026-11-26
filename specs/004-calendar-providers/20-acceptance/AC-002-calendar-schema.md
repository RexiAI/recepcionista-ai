# AC-002: Schema for calcom / calendly

## AC-002-01 — calcom tenant accepted
Given a valid tenant with calendar.provider "calcom", api_key_env "CALCOM_API_KEY_ACME", booking_email_domain "book.example.com"
And staff [{name "Ana", provider_id "ana", event_type_id "12345"}]
When validated
Then validation succeeds

## AC-002-02 — calendly tenant accepted
Given a valid tenant with calendar.provider "calendly", api_key_env "CALENDLY_PAT_ACME", booking_email_domain "book.example.com"
And staff [{name "Ana", provider_id "ana", event_type_id "https://api.calendly.com/event_types/ABC"}]
When validated
Then validation succeeds

## AC-002-03 — booksy still rejected
Given a valid tenant with calendar.provider "booksy"
When validated
Then validation fails naming key "calendar.provider"

## AC-002-04 — Missing api_key_env
Given a calcom tenant without calendar.api_key_env
When validated
Then validation fails naming key "calendar.api_key_env"

## AC-002-05 — Missing booking_email_domain
Given a calendly tenant without calendar.booking_email_domain
When validated
Then validation fails naming key "calendar.booking_email_domain"

## AC-002-06 — Invalid booking_email_domain
Given a calcom tenant with booking_email_domain "localhost"
When validated
Then validation fails naming key "calendar.booking_email_domain"

## AC-002-07 — in_memory needs no provider settings
Given a valid tenant with calendar.provider "in_memory" and no api_key_env, booking_email_domain or event_type_id
When validated
Then validation succeeds

## AC-002-08 — Missing event_type_id on a staff entry
Given a calcom tenant whose second staff entry has no event_type_id
When validated
Then validation fails naming key "staff.1.event_type_id"

## AC-002-09 — calcom event_type_id must be numeric
Given a calcom tenant with staff event_type_id "abc"
When validated
Then validation fails naming key "staff.0.event_type_id"

## AC-002-10 — calendly event_type_id must be an event type URI
Given a calendly tenant with staff event_type_id "12345"
When validated
Then validation fails naming key "staff.0.event_type_id"

## AC-002-11 — Provider tenant needs staff
Given a calendly tenant with staff []
When validated
Then validation fails naming key "staff"
