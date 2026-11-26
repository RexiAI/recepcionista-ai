# AC-006: Resume after quiet period or owner reset

## AC-006-01 — Resume at exactly quiet_hours
Given quiet_hours 24 and a handed_off conversation with last_activity_at 24h ago
When the customer sends a message
Then the state becomes idle and the menu is sent

## AC-006-02 — Still silent just before quiet_hours
Given quiet_hours 24 and last_activity_at 23h59m ago
When the customer sends a message
Then no bot message is sent
And last_activity_at is updated to now

## AC-006-03 — Owner echo extends the silence
Given quiet_hours 24, handed_off_at 30h ago and an owner echo 2h ago
When the customer sends a message
Then no bot message is sent

## AC-006-04 — Owner reset reactivates without sending
Given a handed_off conversation
When the owner triggers reset in the web inbox
Then the state is idle
And no message is sent
And the next customer message receives the menu

## AC-006-05 — Default quiet_hours is 24
Given a tenant config without handoff.quiet_hours
When it is loaded
Then quiet_hours is 24

## AC-006-06 — quiet_hours 0 is rejected
Given a tenant config with handoff.quiet_hours 0
When it is loaded
Then a validation error names handoff.quiet_hours
