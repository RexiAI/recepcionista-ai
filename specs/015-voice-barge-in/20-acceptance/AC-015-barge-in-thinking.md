# AC-015: Barge-in while the reply is being generated

Task 2. Caller speech during generation interrupts: a `clear` goes out, the pending reply is never
spoken, and the new utterance becomes the next turn. The disclosure stays non-interruptible.

## AC-015-06 — Caller speech while the reply is being generated cancels it
Given a finished disclosure and a caller turn whose LLM request is held open
When a VAD start frame arrives before the reply is generated
Then a `clear` with the call's `streamSid` is sent while the LLM request is still held open
And, after the held request is released, no `TTSSpeakFrame` is pushed for it
And the only TTS call of the call is the disclosure, so no `media` audio was sent for the reply

## AC-015-07 — The new utterance becomes the next turn after a cancel
Given a turn cancelled by caller speech while its LLM request was held open
When the caller's next final transcript "el martes" arrives
Then the LLM is asked for the new utterance and sees the interrupted caller message before it
And the reply to the new utterance is spoken

## AC-015-08 — An interim transcript cancels a reply being generated
Given a finished disclosure and a held-open LLM request for a turn
When a non-final transcript arrives
Then a `clear` is sent and the held reply is never spoken
And the interim transcript starts no turn: no second LLM request is made

## AC-015-09 — A final transcript cancels the reply being generated and starts the new turn
Given a finished disclosure and a held-open LLM request for a turn
When a final transcript arrives
Then a `clear` is sent and the held reply is never spoken
And the final transcript starts the next turn, whose reply is the only reply spoken after the disclosure

## AC-015-10 — The disclosure stays non-interruptible
Given a call whose disclosure is still playing
When a VAD start, an interim transcript and a final transcript arrive
Then no `clear` is sent
And the LLM is never called
And the only TTS call is the disclosure, pushed with `interruptible` False

## AC-015-11 — Caller speech with nothing in flight does nothing
Given a finished disclosure, no live turn and the bot not speaking
When a VAD start, a second VAD start and an interim transcript arrive
Then no `clear` is sent
And no `TTSSpeakFrame` is pushed and no LLM call is made
