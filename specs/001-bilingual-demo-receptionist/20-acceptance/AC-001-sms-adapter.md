# AC-001: SMS adapter protocol

## AC-001-14 — Send delivers the message
Given a recipient number and a message body
When send is called
Then it returns success

## AC-001-15 — Delivery failure is a typed error
Given a recipient or provider state that fails delivery
When send is called
Then a typed SmsError is returned
And no exception is raised
