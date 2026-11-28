# AC-015: Test harness holds the LLM in flight

Task 7. The fakes can hold an LLM request open so a test can barge in mid-generation, without changing
any existing caller.

## AC-015-20 — The scripted LLM can be held in flight
Given `ScriptedLlm([reply("x")], gate=event)` with `event` unset
When `complete` is called from a worker thread
Then `started` is set and the call blocks without returning
And it returns the scripted reply only after the gate is set
And `ScriptedLlm([reply("x")])` with no gate returns immediately, as today
