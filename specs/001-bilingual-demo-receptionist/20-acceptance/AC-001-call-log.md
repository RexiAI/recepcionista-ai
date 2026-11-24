# AC-001: Call log model and repository

## AC-001-26 — A call is persisted with its fields
Given a normalized end-of-call event with id, duration, languages, outcome,
  cost, and timestamp
When the repository adds it
Then one CallLog row exists with those values

## AC-001-27 — Logs are listed for the report
Given several persisted calls
When the repository lists all
Then every persisted call is returned
