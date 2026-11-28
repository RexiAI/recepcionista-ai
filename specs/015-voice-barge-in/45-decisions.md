Condition: Pipeline mode for /tmp/opencode/ra-015/specs/015-voice-barge-in
Options: lite, full
Chosen: full
Why: classifier: 32 named path(s) include '.venv/lib/python3.12/site-packages/pipecat/', outside docs/, specs/, *.md and scripts/
Reversibility: append a new entry with an explicit lite or full token
At: 2026-11-28T11:39:04Z

## Merged-test edits (authorised by 10-tasks.md Task 6)

These three merged tests recorded the old behaviour. Each keeps its AC-008 scenario ID.
No other merged test changed.

### 1. tests/e2e/test_s008_voice.py — AC-008-31

`test_s008_ac_008_31_utterance_during_llm_thinking`

Before: docstring "Known limitation: no ``clear`` is sent while the LLM is thinking."; assertions
`wire.count("media") > 0`, no ERROR record, `_transcribe(pcm, rate)`.

After: docstring "A second caller utterance interrupts the reply being generated; the call ends
cleanly."; assertions `wire.count("media") > 0`, `wire.count("clear") >= 1`, no ERROR record,
`_transcribe(pcm, rate)`.

### 2. tests/unit/test_s008_wiki.py — AC-008-41

`test_s008_ac_008_41_operations_covers_env_vars_and_limitations`

Before: required-phrase tuple was ("barge-in mientras piensa el llm", "la firma de twilio media
streams", "deepgram/google en vivo", "cal.com plan gratuito").

After: the tuple keeps the same three phrases minus "barge-in mientras piensa el llm", and the
test adds `assert "no se envía \`clear\`" not in lowered`.

### 3. tests/unit/test_s008_wiki.py — AC-008-43

Before: `test_s008_ac_008_43_voice_page_states_the_barge_in_limitation` asserted the voice page's
`## Limitaciones` section contained "barge-in" and "llm piensa".

After: renamed to `test_s008_ac_008_43_voice_page_states_barge_in_covers_generation`; asserts the
page contains "barge-in también mientras el llm piensa" and that its `## Limitaciones` section
contains no "barge-in".


