# AC-014: Missed-call follow-up carries the link

Task 4 of `10-tasks.md`.

## AC-014-16 — whatsapp_followup follow-up sends the link template
Given a tenant with `contact_mode: whatsapp_followup`, `booking_url` set to `https://example.com/book/acme`
And `whatsapp.templates.missed_call_followup` set to `missed_call_v1`
When a missed call from `+13055550100` is handled
Then exactly one template message is sent to `+13055550100`
And its template name is `missed_call_v1`
And its parameters contain the value `https://example.com/book/acme`
And it carries no quick-reply buttons
And the calendar provider receives no call
And the outcome is `SENT`

## AC-014-17 — ai_voice tenant with exhausted minutes also gets the link
Given a tenant with `contact_mode: ai_voice`, `booking_url` set to `https://example.com/book/acme`
And `whatsapp.templates.missed_call_followup` set to `missed_call_v1`
When a follow-up for reason `voice_minutes_exhausted` is handled
Then exactly one template message is sent to the caller
And its parameters contain the value `https://example.com/book/acme`
And it carries no quick-reply buttons
And the calendar provider receives no call
And the outcome is `SENT`

## AC-014-18 — The monthly quota still applies
Given a `whatsapp_followup` tenant with `booking_url` set
And the tenant has already used `plan.whatsapp_followups_per_month` successful follow-ups this month
When a missed call is handled
Then no message is sent to the caller
And the calendar provider receives no call
And the outcome is `QUOTA_EXHAUSTED`
