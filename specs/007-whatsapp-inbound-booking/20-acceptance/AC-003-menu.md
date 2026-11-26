# AC-003: Menu Cita / Reserva / Otro

## AC-003-01 — Any text in idle sends the menu (ES)
Given a tenant with locale es and a conversation in state idle
When the customer sends "hola"
Then one interactive message with buttons "Cita", "Reserva", "Otro" is sent
And the state is awaiting_choice

## AC-003-02 — Menu labels in English
Given a tenant with locale en and a conversation in state idle
When the customer sends "hi"
Then the buttons are "Appointment", "Booking", "Other"

## AC-003-03 — Free text while awaiting choice re-sends menu
Given a conversation in state awaiting_choice
When the customer sends free text instead of pressing a button
Then the menu is sent again
And the state is awaiting_choice

## AC-003-04 — Same behaviour for both contact modes
Given one tenant with contact_mode ai_voice and one with whatsapp_followup, both idle
When each receives a customer text
Then each sends the same three-button menu
