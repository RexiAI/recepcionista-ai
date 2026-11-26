# AC-005: Otro handoff and silence

## AC-005-01 — Otro sends handoff message and notifies owner
Given a tenant with locale es and a conversation in awaiting_choice
When the customer presses "Otro"
Then the message "El responsable te responderá en breve." is sent
And the owner-notification port is called once with the customer number and effective transport
And the state is handed_off with handed_off_at set

## AC-005-02 — English handoff message
Given a tenant with locale en and a conversation in awaiting_choice
When the customer presses "Other"
Then the message "The owner will reply to you shortly." is sent

## AC-005-03 — Silent while handed off
Given a conversation in handed_off with last activity 1 hour ago and quiet_hours 24
When the customer sends a message
Then no bot message is sent
And the owner-notification port is not called again
