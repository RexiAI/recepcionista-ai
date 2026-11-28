# AC-004: Missed call → WhatsApp follow-up (real Meta + Cal.com)

## AC-008-16 — Missed call sends the follow-up template
Given a `whatsapp_followup` tenant with `meta_cloud` messaging and Cal.com calendar built from env
And `RECEPTIONIST_TELEPHONY_AUTH_TOKEN`, `RECEPTIONIST_MESSAGING_ACCESS_TOKEN`, `E2E_RECIPIENT_PHONE` set
When a correctly signed `POST /v1/webhooks/twilio/dial-status` with `DialCallStatus=no-answer` from the recipient arrives
Then the response is 200
And Meta accepted one template message (non-empty message id recorded)

## AC-008-17 — Same missed call replayed sends nothing new
Given the dial-status of AC-008-16 was processed
When the identical signed request is posted again
Then no second template message is sent

## AC-008-18 — Tap, pick, Sí books in Cal.com
Given the follow-up was sent
When signed Meta webhooks for the button tap, the first list row and "Sí" are posted
Then a booking for that slot exists in Cal.com
And a confirmation message was accepted by Meta
And the booking is cancelled in teardown

## AC-008-19 — "No" re-offers slots
Given a slot was picked
When a signed "No" reply is posted
Then a new slot list message is accepted by Meta
And no booking was created

## AC-008-20 — Tampered signatures rejected
Given the real secrets
When a dial-status with a wrong `X-Twilio-Signature` is posted
Then the response is 403
When a Meta webhook with a wrong `X-Hub-Signature-256` is posted
Then the response is 401
And no message is sent in either case

## AC-008-21 — Flow skipped without messaging credentials
Given `RECEPTIONIST_MESSAGING_ACCESS_TOKEN` is unset and `E2E_REQUIRED` is unset
When the missed-call E2E tests run
Then they are skipped with a reason naming `RECEPTIONIST_MESSAGING_ACCESS_TOKEN`
