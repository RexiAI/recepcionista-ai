# AC-015: Turn task lifetime

Task 4. No task outlives the call, and a broken model still cannot crash the call.

## AC-015-14 — A call that ends while a reply is generating ends cleanly
Given a held-open LLM request for a turn
When Twilio sends `stop`
Then the end-of-call path runs exactly once
And no `Task was destroyed but it is pending` and no `exception was never retrieved` is logged
And releasing the held request once the socket has closed pushes no audio and logs no error
And no `TTSSpeakFrame` is pushed for the released reply

## AC-015-15 — A turn that raises does not escape its task
Given an injected LLM client that raises `RuntimeError` on `complete`
When the caller speaks and the turn runs
Then a `turn failed` record is logged
And the tenant's `generic_error` message is spoken
And a later caller turn is answered, so the call continued
And no unhandled-exception traceback is logged
