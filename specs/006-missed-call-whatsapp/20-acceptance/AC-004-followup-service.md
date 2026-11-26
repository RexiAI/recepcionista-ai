# AC-004: Missed-call follow-up service

## AC-004-01 — whatsapp_followup tenant gets template
Given tenant "t1" contact_mode whatsapp_followup, plan.whatsapp_followups_per_month 90, 0 sent this month
When handle(t1, "CA1", "+34600000001", missed_call)
Then send_template is called once to "+34600000001" with template whatsapp.templates.missed_call_followup and a "Ver citas" button
And t1's monthly count becomes 1

## AC-004-02 — ai_voice tenant on plain missed call
Given tenant "t2" contact_mode ai_voice
When handle(t2, "CA2", "+34600000001", missed_call)
Then no message is sent

## AC-004-03 — ai_voice tenant with exhausted minutes
Given tenant "t2" contact_mode ai_voice with follow-up quota available
When handle(t2, "CA3", "+34600000001", voice_minutes_exhausted)
Then send_template is called once
And t2's monthly count increases by 1

## AC-004-04 — same call never followed up twice
Given handle(t1, "CA1", "+34600000001", missed_call) already sent a follow-up
When handle(t1, "CA1", "+34600000001", missed_call) runs again
Then no message is sent and the count is unchanged

## AC-004-05 — anonymous caller
Given caller "anonymous"
When handle(t1, "CA4", "anonymous", missed_call)
Then no message is sent and a log record names call "CA4"

## AC-004-06 — last follow-up within quota
Given plan.whatsapp_followups_per_month 90 and 89 sent this month
When a new missed call is handled
Then the template is sent and the count becomes 90

## AC-004-07 — quota exhausted
Given plan.whatsapp_followups_per_month 90 and 90 sent this month
When a new missed call "CA5" is handled
Then no template is sent
And a log record names tenant and call "CA5"
And the owner is notified once that the follow-up quota is exhausted

## AC-004-08 — owner notified only once per month
Given quota exhausted and the owner already notified this month
When another missed call is handled the same month
Then no template is sent and no owner notification is sent

## AC-004-09 — zero quota
Given plan.whatsapp_followups_per_month 0
When a missed call is handled
Then no template is sent and the owner is notified once

## AC-004-10 — month boundary in tenant timezone
Given tenant timezone "Europe/Madrid", quota 90, 90 sent in October (Madrid time)
When a missed call is handled at 2026-11-01T00:30 Europe/Madrid (2026-10-31T23:30Z)
Then the template is sent (November count starts at 0)

## AC-004-11 — failed send not counted
Given the gateway returns Err for send_template
When handle(t1, "CA6", "+34600000001", missed_call)
Then the monthly count is unchanged
And a repeated handle for "CA6" sends nothing
