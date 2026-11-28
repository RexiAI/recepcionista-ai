# 015 — Voice barge-in while the LLM is thinking

Spec 011 left a known limitation (docs/operations/puesta-en-marcha.md
"Sin barge-in mientras el LLM piensa"; docs/wiki/Flujo-llamada-de-voz-IA.md;
AC-008 voice limitation test): if the caller speaks while the LLM is still
generating the reply, nothing is interrupted — the pending reply is spoken
anyway, and no `clear` is sent to the telephony media stream.

Wanted behavior:

- When the caller starts speaking (VAD / interim transcript) while a reply
  is being generated (LLM in flight) or spoken, the pending reply is
  cancelled: the in-flight LLM request is abandoned/ignored, no stale audio
  is played, and a `clear` is sent to the media stream if any audio was
  already queued.
- The caller's new utterance is then handled as the next turn, with the
  conversation history consistent (the abandoned reply is not recorded as
  said; the caller's interrupted turn and new turn are both kept).
- The opening disclosure stays non-interruptible (legal requirement from
  spec 010/011).
- Per-stage latency metrics keep working; a cancelled turn is logged as
  cancelled, not as a slow turn.
- No extra LLM cost beyond what was already requested; no orphaned tasks.

Update docs (puesta-en-marcha, wiki voice pages, E2E limitations page) to
remove the limitation, and change the spec-008 test that records the old
behavior — that is a merged-test change and is authorized here: it must now
assert the new behavior (stricter), keeping its scenario ID. Republish the
wiki is a manual step (scripts/publish_wiki.sh --push) after merge.

Cannot be verified live yet (no Twilio/Deepgram/Google credentials): test
with the existing fake transport/pipeline harness from specs 010/011.
