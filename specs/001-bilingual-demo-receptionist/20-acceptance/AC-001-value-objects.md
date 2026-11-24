# AC-001: Domain value objects and enums

## AC-001-01 — Construct a valid CallerDetails
Given every required field — name, callback phone, service address, problem
  description, urgency, preferred language — is a non-empty string
When a CallerDetails is constructed
Then it holds each field unchanged
And no validation error is raised

## AC-001-02 — Reject a missing required field
Given a CallerDetails construction where one required field (e.g. callback
  phone) is empty
When the value object is constructed
Then a validation error is raised
And the error names the missing field

## AC-001-03 — Reject an unknown enum value
Given a Language or Urgency value outside the closed set
When the value is parsed
Then a validation error is raised
And no Language or Urgency instance is produced
