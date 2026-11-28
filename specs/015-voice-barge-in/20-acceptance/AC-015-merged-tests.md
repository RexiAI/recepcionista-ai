# AC-015: Merged tests updated from the old behaviour

Task 6. Exactly these three merged tests change; each keeps its original scenario ID and now asserts
the new behaviour.

## AC-015-18 — The spec-008 live test asserts the clear
Given `tests/e2e/test_s008_voice.py::test_s008_ac_008_31_utterance_during_llm_thinking`
When the test source is read
Then its assertions require `wire.count("clear") >= 1` alongside the existing media, ERROR and
transcription assertions
And its docstring no longer describes the behaviour as a known limitation
And the function name and the AC-008-31 ID are unchanged

## AC-015-19 — The spec-008 wiki tests assert the new documentation
Given `tests/unit/test_s008_wiki.py`
When the test source is read
Then AC-008-41's required phrases no longer contain `barge-in mientras piensa el llm`
And AC-008-41 asserts the old claim is absent from the operations page
And AC-008-43 asserts the voice page states barge-in covers generation and that its `## Limitaciones`
section does not mention barge-in
And both keep their AC-008-41 and AC-008-43 IDs
