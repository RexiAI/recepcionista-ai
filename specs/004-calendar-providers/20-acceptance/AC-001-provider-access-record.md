# AC-001: Provider access verification record

## AC-001-01 — Record has a verdict per provider
Given the file docs/research/calendar-provider-access.md
When it is read
Then it has a "Cal.com" section and a "Calendly" section
And each section has exactly one line "Verdict: AVAILABLE" or "Verdict: BLOCKED"
And each section has a "Checked:" ISO date and at least one https source URL

## AC-001-02 — Slot-unavailable shape is recorded
Given the file docs/research/calendar-provider-access.md
When each provider section is read
Then it names the HTTP status and error body shape meaning "slot no longer available"

## AC-001-03 — Calendly Free limit documented
Given the Calendly section
When it is read
Then it states the Free plan allows one event type and multi-staff tenants need a paid plan

## AC-001-04 — No secrets committed
Given the research doc and every fixture under the tests directory for this spec
When scanned for "cal_live_", "cal_", "Bearer " followed by a token, and Calendly PAT prefixes
Then no real credential value is found
