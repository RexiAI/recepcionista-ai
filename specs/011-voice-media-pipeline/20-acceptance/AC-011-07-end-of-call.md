# Task 7 — End of call

## AC-011-27 — Stop triggers end-of-call path
Given a call "CA1" started at t=0 for tenant "t1"
When Twilio `stop` arrives at t=65.4 s
Then one CallLogEntry with vendor `selfhosted` is stored
And the owner notification is sent via the existing handler
And usage for "t1" increases by 65 seconds
And provider streams are closed

## AC-011-28 — Stop plus disconnect handled once
Given a call "CA1"
When `stop` arrives and then the socket disconnects
Then exactly one CallLogEntry exists for "CA1" and usage counts "CA1" once

## AC-011-29 — Disconnect without stop
Given a call "CA1" in progress
When the socket disconnects without `stop`
Then the end-of-call path runs once for "CA1"

## AC-011-30 — Provider failure mid-call still ends the call cleanly
Given the fake STT stream raises mid-call
When the call ends
Then the end-of-call path runs once for "CA1"

## AC-011-31 — Quota exhaustion mid-call does not hang up
Given usage reaches the plan limit during the call
When further caller turns arrive
Then they are answered and no hang-up is sent
