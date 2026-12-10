# AC-007: Runtime menu from user record

## AC-018-37 — User phone gets user menu
Given tenant "t1" routed by phone_number_id N and user U with phone P and body "Buenas"
When an inbound text from P arrives on N
Then the menu sent to P has body "Buenas" and U's options

## AC-018-38 — Non-user phone keeps catalog menu
Given tenant "t1" with user U phone P
When an inbound text from a different phone Q arrives on N
Then the menu sent to Q equals the existing message_catalog menu

## AC-018-39 — Option menu:cita enters booking with user's event type
Given user U with calendly_event_type_uri E and a stubbed Calendly gateway
When an inbound button reply "menu:cita" from P arrives and the booking path completes
Then the booking request to CalendlyCalendarGateway uses event type E
