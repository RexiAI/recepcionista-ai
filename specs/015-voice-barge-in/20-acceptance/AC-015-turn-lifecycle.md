# AC-015: Turn lifecycle in `CallSession`

Task 1. The history records a reply only when the turn completes; an abandoned turn keeps the caller's
message and the tool exchanges that happened, and never records the reply that was not said.

## AC-015-01 — A completed turn appends its reply to the history
Given a call session whose scripted LLM answers "Hola."
When a turn is begun, run with no cancellation, and committed
Then the LLM was shown the system prompt and the caller's message
And the next turn's LLM request contains the caller's message followed by the assistant message "Hola."
And the committed utterance is ("Hola.", the tenant's `es` voice)

## AC-015-02 — An abandoned turn does not record the reply that was never said
Given a call session whose first turn is begun and run
When that turn is abandoned and a second turn is begun and completed
Then the messages shown to the LLM for the second turn are the system prompt, "quiero cita", "el martes"
And no assistant message appears for the first turn
And the second turn's assistant reply is appended after those three messages

## AC-015-03 — An abandoned turn keeps the tool exchanges that happened
Given an LLM whose first round returns a `find_slots` tool call
And whose second round would return "Tengo el martes a las 10."
When the turn is run with a cancellation predicate that returns False for the first round and True
 afterwards, then abandoned
Then exactly one `complete` call was made for that turn
And the history gains the assistant message carrying `tool_calls` and the matching `role: tool` result
And the history gains no final assistant text message
And the next turn's LLM request contains that tool exchange

## AC-015-04 — A cancelled turn issues no further LLM request
Given an LLM scripted for two rounds, a tool call then a final reply
And a cancellation predicate that returns False for the first round and True afterwards
When the turn is run
Then `complete` was called exactly once
And the turn result is cancelled with an empty reply text

## AC-015-05 — An LLM failure still becomes the generic error
Given an LLM that returns `Err(LlmError(UNAVAILABLE, ...))`
When a turn is begun, run with no cancellation, and committed
Then the committed utterance text is the tenant's `generic_error`
And a following turn runs and commits normally, so the session stayed usable
