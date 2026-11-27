# Verification — 011-voice-media-pipeline

Verifier attempt 1, phase 1 (SPEC_LOOP_COUNT=0, SPEC_PHASE1_RETRIES=0, SPEC_PHASE2_RETRIES=0). Mode: full. Worktree /tmp/opencode/ra-011, branch spec/011-voice-media-pipeline.

## Verdict: FAIL

Failing gate IDs: `traceability`, `test-suite`, `env-docs` (mandatory check 4).

1. **traceability** — exit 1: AC-011-19 has no test whose name references it. Behavior IS exercised by the parametrized `test_s011_ac_011_18_19_turn_voice_follows_detected_language` (case `fr-FR` → `ES_VOICE`), but the combined name does not satisfy the gate. Script is authority. Fix: split/rename so `ac_011_19` appears in a test id (Coder).
2. **test-suite** — exit 1: `test_s011_ac_011_47_old_names_gone_and_new_name_documented` FAILS. Old literal `TWILIO_NOT_CONFIGURED` now appears in docs added by doc-updater: `docs/adr/0003-role-based-provider-secrets.md:21` and `docs/operations/puesta-en-marcha.md:224` (breaking-change table). The claimed "853 passed" is false on this tree. Fix the docs (reword without the literal) or obtain spec owner authorization to add those files to the test's skip list — do not edit the assertion unilaterally.
3. **env-docs** — "Variables de entorno" table (`docs/operations/puesta-en-marcha.md`) "Si falta" column mismatches code:
   - `RECEPTIONIST_STT_API_KEY`, `RECEPTIONIST_LLM_API_KEY`, `RECEPTIONIST_TTS_CREDENTIALS`, `RECEPTIONIST_TELEPHONY_ACCOUNT_SID`: doc says "Voz IA no operativa". Code: `app/core/tenant_loader.py:19,87-92` (`_ENV_SECTIONS` includes `voice`) raises `TenantConfigError` "env var X is unset or empty" → `app/core/container.py:40` app **refuses to start** for any tenant with `voice.selfhosted` referencing them.
   - `RECEPTIONIST_TELEPHONY_AUTH_TOKEN`: doc says voice webhook 503 `TELEPHONY_NOT_CONFIGURED`. Code: as platform setting (`app/core/config.py:28` `telephony_auth_token`) missing → 503 `TELEPHONY_NOT_CONFIGURED` on `/voice` for non-AI numbers **and** on `/dial-status` (`twilio_webhooks.py:50,59,137`); same 503 also when `RECEPTIONIST_PUBLIC_BASE_URL` missing. When referenced as a tenant's `telephony.auth_token_env`, missing → startup failure (loader), not 503. Row should distinguish both.
   - `RECEPTIONIST_WEBHOOK_SECRET`: doc "Webhooks rechazados (fail closed)" — imprecise; code (`app/api/security.py`, `app/core/security.py:18`) returns **503 `WEBHOOK_SECRET_NOT_CONFIGURED`**. Minor; state code.
   Docs are not code, but findings must be fixed (doc-updater) before PASS.

Non-failing items (recorded, human-visible):
- **Deviation (ADR 0002):** `requires-python` raised `>=3.10` → `>=3.11`; mypy `python_version` 3.10 → 3.11; `uv.lock` re-resolved (+2113/−644, 109 packages; `uv lock --check` exit 0). `.python-version` = 3.12 (unchanged vs origin/main). Ruff `target-version = "py310"` unchanged — now below the floor; ADR 0002 documents follow-up.
- Mandatory check 2 (merged tests): `git diff origin/main -- tests` touches only the 7 files authorized in Task 9 items 1–5 and Task 10 items 1–2; every hunk is an env-var-name / keyword literal swap. PASS.
- Mandatory check 5 (vendor env vars): grep of `app/` and `tests/e2e/` for env reads of `DEEPSEEK_|DEEPGRAM_|GOOGLE_|TWILIO_|GROQ_` names: 0 hits. PASS. (Vendor names remain only as provider values/fixture secret values, e.g. `"deepgram-secret-value"`.)
- bandit: clean. e2e with role vars unset: 5 skipped with reasons. PASS.
- design-principles: 0 FAIL, 98 WARN (spec-011 WARNs listed below, flagged to Architect).

## Evidence: scenario traceability

command: .standards/scripts/check-scenario-traceability.sh --spec 011-voice-media-pipeline --json
exit: 1
at: 2026-11-27T12:12:21Z

{
  "checks": [1, 2],
  "passes": ["AC-011-01 — traced to a test", "AC-011-02 — traced to a test", "AC-011-03 — traced to a test", "AC-011-04 — traced to a test", "AC-011-05 — traced to a test", "AC-011-06 — traced to a test", "AC-011-07 — traced to a test", "AC-011-08 — traced to a test", "AC-011-09 — traced to a test", "AC-011-10 — traced to a test", "AC-011-11 — traced to a test", "AC-011-12 — traced to a test", "AC-011-13 — traced to a test", "AC-011-14 — traced to a test", "AC-011-15 — traced to a test", "AC-011-16 — traced to a test", "AC-011-17 — traced to a test", "AC-011-18 — traced to a test", "AC-011-20 — traced to a test", "AC-011-21 — traced to a test", "AC-011-22 — traced to a test", "AC-011-23 — traced to a test", "AC-011-24 — traced to a test", "AC-011-25 — traced to a test", "AC-011-26 — traced to a test", "AC-011-27 — traced to a test", "AC-011-28 — traced to a test", "AC-011-29 — traced to a test", "AC-011-30 — traced to a test", "AC-011-31 — traced to a test", "AC-011-32 — traced to a test", "AC-011-33 — traced to a test", "AC-011-34 — traced to a test", "AC-011-35 — traced to a test", "AC-011-36 — traced to a test", "AC-011-37 — traced to a test", "AC-011-38 — traced to a test", "AC-011-39 — traced to a test", "AC-011-40 — traced to a test", "AC-011-41 — traced to a test", "AC-011-42 — traced to a test", "AC-011-43 — traced to a test", "AC-011-44 — traced to a test", "AC-011-45 — traced to a test", "AC-011-46 — traced to a test", "AC-011-47 — traced to a test"],
  "fails": ["AC-011-19 — scenario defined in specs/011-voice-media-pipeline/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced."]
}

## Evidence: full test suite

command: uv run pytest
exit: 1
at: 2026-11-27T12:12:39Z
Test-run hash: 8b06b93b6c68e5dd54d1a98ee7e77dcd5a6386cb88cfd6371d467656afad0c64

E       AssertionError: assert ['docs/adr/00...T_CONFIGURED'] == []
tests/acceptance/test_s011_ac_010_telephony_rename.py:68: AssertionError
FAILED tests/acceptance/test_s011_ac_010_telephony_rename.py::test_s011_ac_011_47_old_names_gone_and_new_name_documented
SUMMARY: mode=run exit=1 signal=3 log_lines=33 log=/tmp/opencode/pl/suite.log
full log: §Raw log: full test suite

### Additional gate: bandit

command: uv run bandit -q -r app/
exit: 0
at: 2026-11-27T12:15:18Z

(no issues)

### Additional gate: e2e (role env vars RECEPTIONIST_STT/LLM/TTS/TELEPHONY_* unset — verified via env)

command: uv run pytest tests/e2e -m e2e -rs
exit: 0
at: 2026-11-27T12:16:33Z

sssss                                                                    [100%]
=========================== short test summary info ============================
SKIPPED [2] tests/e2e/support.py:62: missing env var(s): RECEPTIONIST_STT_API_KEY
SKIPPED [2] tests/e2e/support.py:62: missing env var(s): RECEPTIONIST_TTS_CREDENTIALS
SKIPPED [1] tests/e2e/support.py:62: missing env var(s): RECEPTIONIST_STT_API_KEY, RECEPTIONIST_TTS_CREDENTIALS, RECEPTIONIST_LLM_API_KEY
5 skipped in 0.12s

## Evidence: complexity gate

command: uv run ruff check .   (C90 enabled, mccabe max-complexity = 6)
exit: 0
at: 2026-11-27T12:15:18Z

All checks passed!

## Evidence: design-principles gate

command: .standards/scripts/check-code-principles.sh --json
exit: 0
at: 2026-11-27T12:15:18Z

FAIL count: 0; WARN count: 98
WARN lines (verbatim, all):
WARN: Cyclomatic complexity >6 (python): ./app/services/whatsapp_booking.py:50:59:_price_line:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Cyclomatic complexity >6 (python): ./app/services/booking_tools.py:107:121:_find_slots:CC=8 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Cyclomatic complexity >6 (python): ./app/core/tenant_config.py:255:263:_routing_problems:CC=8 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Cyclomatic complexity >6 (python): ./app/adapters/voice/selfhosted/llm.py:104:118:build:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:25:37:_reply:CC=12 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:37:44:_profile_name:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:69:82:inbound_events:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:50): to: str, /template_name: str, /params: Mapping[str, str], /self,
WARN: Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:51): template_name: str, /params: Mapping[str, str], /buttons: Sequence[Button] = (), /to: str,
WARN: Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:49): self, /to: str, /template_name: str, /def send_template(
WARN: Possible duplication (3x identical 4-line block, first at ./app/adapters/calendar/calcom.py:59): if isinstance(sent, Err): /return sent /try: /)
WARN: Possible duplication (2x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:12): validate_rows, /) /from app.domain.ports import MessagingResult /validate_buttons,
WARN: Possible duplication (2x identical 4-line block, first at ./app/api/routers/inbox.py:119): tenant = _tenant(container, token) /conv = _handed_off(store, tenant, digits) /form = await _form(request) /) -> Response:
WARN: Possible duplication (2x identical 4-line block, first at ./app/api/routers/inbox.py:116): store: ConversationStoreDep, /lang: LangQuery = None, /) -> Response: /container: ContainerDep,
WARN: Possible duplication (2x identical 4-line block, first at ./app/api/routers/inbox.py:114): request: Request, /container: ContainerDep, /store: ConversationStoreDep, /digits: str,
WARN: Possible duplication (2x identical 4-line block, first at ./app/api/routers/meta_webhooks.py:54): raise ApiError(400, "INVALID_PAYLOAD", "body is not valid JSON") from None /if not isinstance(payload, dict): /raise ApiError(400, "INVALID_PAYLOAD", "body must be a JSON object") /except ValueError:
WARN: Possible duplication (2x identical 4-line block, first at ./app/adapters/voice/in_memory.py:48): parsed = parse_payload(_Payload, payload) /if isinstance(parsed, Err): /return parsed /def normalize_end_of_call(self, payload: Mapping[str, Any]) -> EndOfCallResult:
WARN: SRP: possible god file (python) — ./app/services/voice_session.py: 176 lines, 16 methods (split by responsibility)
WARN: SRP: possible god file (python) — ./app/core/tenant_config.py: 304 lines, 18 methods (split by responsibility)
WARN: SRP: possible god file (python) — ./app/core/tenant_factories.py: 145 lines, 18 methods (split by responsibility)
WARN: SRP: possible god file (python) — ./app/domain/ports.py: 102 lines, 16 methods (split by responsibility)
WARN: OCP: 4-branch if/elif chain (python) — ./app/adapters/voice/selfhosted/processors.py (consider polymorphism or a dispatch dict)
WARN: LSP: 5 isinstance checks in one file (python) — ./app/services/booking_tools.py (suggests broken substitutability or type dispatch)
WARN: LSP: 3 isinstance checks in one file (python) — ./app/services/booking_service.py (suggests broken substitutability or type dispatch)
WARN: LSP: 7 isinstance checks in one file (python) — ./app/adapters/voice/selfhosted/processors.py (suggests broken substitutability or type dispatch)
WARN: LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/staff_calendar.py (suggests broken substitutability or type dispatch)
WARN: LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/http_client.py (suggests broken substitutability or type dispatch)
WARN: LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/calendly.py (suggests broken substitutability or type dispatch)
WARN: Comments: comment restates the following line (./session-start-check.sh:25)
WARN: Comments: comment restates the following line (./session-start-check.sh:43)
WARN: Comments: comment restates the following line (./session-end-check.sh:14)
WARN: Comments: comment restates the following line (./session-end-check.sh:38)
WARN: Naming: more than three parameters (_send) (./app/adapters/calendar/calcom.py:33)
WARN: Naming: more than three parameters (_attempt) (./app/adapters/calendar/http_client.py:83)
WARN: Naming: more than three parameters (__init__) (./app/adapters/calendar/staff_calendar.py:48)
WARN: Naming: more than three parameters (_fetch_slots) (./app/adapters/calendar/staff_calendar.py:66)
WARN: Naming: more than three parameters (request) (./app/adapters/calendar/staff_calendar.py:108)
WARN: Naming: more than three parameters (send_buttons) (./app/adapters/messaging/in_memory.py:41)
WARN: Naming: more than three parameters (send_list) (./app/adapters/messaging/in_memory.py:46)
WARN: Naming: more than three parameters (send_buttons) (./app/adapters/messaging/meta_cloud.py:68)
WARN: Naming: more than three parameters (send_list) (./app/adapters/messaging/meta_cloud.py:75)
WARN: Naming: more than three parameters (_post) (./app/adapters/messaging/meta_cloud.py:108)
WARN: Naming: more than three parameters (__init__) (./app/adapters/voice/selfhosted/llm.py:28)
WARN: Naming: more than three parameters () (./app/adapters/voice/selfhosted/llm.py:68)
WARN: Naming: more than three parameters (CallSession) (./app/adapters/voice/selfhosted/media_pipeline.py:96)
WARN: Naming: more than three parameters (CallFlow) (./app/adapters/voice/selfhosted/media_pipeline.py:97)
WARN: Naming: noise word in type name (CallProcessor) (./app/adapters/voice/selfhosted/processors.py:76)
WARN: Naming: more than three parameters (__init__) (./app/adapters/voice/selfhosted/processors.py:79)
WARN: Naming: more than three parameters (_speak) (./app/adapters/voice/selfhosted/processors.py:143)
WARN: Naming: noise word in type name (VadProcessor) (./app/adapters/voice/selfhosted/vad_processor.py:19)
WARN: Naming: more than three parameters (_ignore) (./app/adapters/voice/selfhosted/vad_processor.py:50)
WARN: Naming: more than three parameters (__init__) (./app/api/errors.py:12)
WARN: Naming: more than three parameters (_forms) (./app/api/inbox_pages.py:72)
WARN: Naming: more than three parameters () (./app/api/routers/admin/preview.py:24)
WARN: Naming: more than three parameters (datetime) (./app/api/routers/admin/preview.py:46)
WARN: Naming: more than three parameters (render_settings) (./app/api/routers/admin/settings_routes.py:60)
WARN: Naming: more than three parameters (_conversation_page) (./app/api/routers/inbox.py:132)
WARN: Naming: more than three parameters (InboundConversationService) (./app/api/routers/meta_webhooks.py:74)
WARN: Naming: more than three parameters (_check_signature) (./app/api/routers/twilio_webhooks.py:59)
WARN: Naming: more than three parameters (_check_signature) (./app/api/routers/twilio_webhooks.py:105)
WARN: Naming: more than three parameters (_serve) (./app/api/routers/voice_media.py:124)
WARN: Naming: more than three parameters (CallEnd) (./app/api/routers/voice_media.py:150)
WARN: Naming: more than three parameters (run_media_call) (./app/api/routers/voice_media.py:151)
WARN: Naming: single-character identifier (s) (./app/api/routers/voice_media.py:158)
WARN: Naming: more than three parameters (Factories) (./app/core/tenant_factories.py:136)
WARN: Naming: more than three parameters () (./app/core/tenant_loader.py:19)
WARN: Naming: more than three parameters (send_buttons) (./app/domain/ports.py:60)
WARN: Naming: more than three parameters (send_list) (./app/domain/ports.py:62)
WARN: Naming: more than three parameters (record_call) (./app/domain/ports.py:100)
WARN: Naming: more than three parameters (record_activity) (./app/repositories/conversation_store.py:63)
WARN: Naming: more than three parameters (LoggedMessage) (./app/repositories/conversation_store.py:113)
WARN: Naming: more than three parameters (record_onboarding) (./app/repositories/conversation_store.py:126)
WARN: Naming: more than three parameters (record_call) (./app/repositories/voice_usage.py:18)
WARN: Naming: more than three parameters (_add_seconds) (./app/repositories/voice_usage.py:36)
WARN: Naming: more than three parameters (record_followup) (./app/repositories/whatsapp_store.py:38)
WARN: Naming: more than three parameters (create_token) (./app/repositories/whatsapp_store.py:71)
WARN: Naming: more than three parameters (get_choice) (./app/repositories/whatsapp_store.py:84)
WARN: Naming: more than three parameters (_set_booked) (./app/repositories/whatsapp_store.py:98)
WARN: Naming: more than three parameters () (./app/services/admin_auth.py:68)
WARN: Naming: more than three parameters (_book) (./app/services/booking_tools.py:141)
WARN: Naming: more than three parameters (__init__) (./app/services/end_of_call.py:29)
WARN: Naming: more than three parameters (record_first_response) (./app/services/first_response.py:43)
WARN: Naming: more than three parameters (report_first_response) (./app/services/first_response.py:49)
WARN: Naming: more than three parameters (_quota_exhausted) (./app/services/followup.py:55)
WARN: Naming: more than three parameters (notify_owner_text) (./app/services/followup.py:62)
WARN: Naming: more than three parameters (record_followup) (./app/services/followup.py:77)
WARN: Naming: more than three parameters (reply) (./app/services/inbox.py:62)
WARN: Naming: more than three parameters (_payload) (./app/services/media_call.py:79)
WARN: Naming: more than three parameters (notify_owner_text) (./app/services/outbound.py:23)
WARN: Naming: more than three parameters (should_connect) (./app/services/selfhosted_inbound.py:27)
WARN: Naming: more than three parameters (handle) (./app/services/selfhosted_inbound.py:31)
WARN: Naming: more than three parameters (_row) (./app/services/slot_offer.py:59)
WARN: Naming: more than three parameters (create_token) (./app/services/slot_offer.py:61)
WARN: Naming: more than three parameters (select) (./app/services/whatsapp_booking.py:79)
WARN: Naming: more than three parameters (decline) (./app/services/whatsapp_booking.py:90)
WARN: Naming: more than three parameters (notify_owner_text) (./app/services/whatsapp_booking.py:122)
WARN: Naming: more than three parameters (_route) (./app/services/whatsapp_conversation.py:101)
WARN: Naming: more than three parameters (notify_owner_text) (./app/services/whatsapp_conversation.py:135)

## Evidence: scenario-to-behavior spot check

command: manual read of tests/acceptance/test_s011_ac_005_turns_bargein.py::test_s011_ac_011_21_barge_in_stops_bot_audio_and_clears and tests/acceptance/test_s011_ac_010_telephony_rename.py::test_s011_ac_011_46_signature_verified_with_renamed_setting against 20-acceptance/
exit: 0
at: 2026-11-27T12:16:33Z

AC-011-21 (barge-in): test sends reply, starts VAD mid-reply, asserts clear sent, zero media after clear, clear == {"event":"clear","streamSid":"MZ1"}, next transcript yields new TTS call "Perfecto.". Matches Given/When/Then.
AC-011-46 (renamed setting): telephony_auth_token="tok" → valid signature 200 with owner dial; token "other" → 403. Matches.
AC-011-18/19: parametrized en-US→EN_VOICE, fr-FR→ES_VOICE; asserts tts.calls[1][1]. Behavior matches; naming is the traceability finding above.

## Finding: no unaccounted behavior

Skim: no logic found outside tasks/scenarios. New docs (docs/adr/0001-0003, docs/operations/*) are doc-updater output, not code; their defects are recorded under env-docs and test-suite above.

## Raw log: full test suite

command: uv run pytest
exit: 1
at: 2026-11-27T12:12:39Z

........................................................................ [  8%]
........................................................................ [ 16%]
........................................................................ [ 25%]
........................................................................ [ 33%]
........................................................................ [ 42%]
........................................................................ [ 50%]
........................................................................ [ 59%]
..........................................................F............. [ 67%]
........................................................................ [ 75%]
........................................................................ [ 84%]
........................................................................ [ 92%]
.............................................................            [100%]
=================================== FAILURES ===================================
__________ test_s011_ac_011_47_old_names_gone_and_new_name_documented __________

    def test_s011_ac_011_47_old_names_gone_and_new_name_documented() -> None:
        old = (OLD_ENV, OLD_CODE, OLD_FIELD)
        hits = [
            f"{p.relative_to(ROOT)}: {name}"
            for p in _scanned_files()
            for name in old
            if name in p.read_text(encoding="utf-8", errors="ignore")
        ]
>       assert hits == []
E       AssertionError: assert ['docs/adr/00...T_CONFIGURED'] == []
E         
E         Left contains 4 more items, first extra item: 'docs/adr/0003-role-based-provider-secrets.md: RECEPTIONIST_TWILIO_AUTH_TOKEN'
E         Use -v to get more diff

tests/acceptance/test_s011_ac_010_telephony_rename.py:68: AssertionError
=========================== short test summary info ============================
FAILED tests/acceptance/test_s011_ac_010_telephony_rename.py::test_s011_ac_011_47_old_names_gone_and_new_name_documented
1 failed, 852 passed, 5 deselected in 149.71s (0:02:29)

---

# Re-verification — attempt 2, phase 1 (scoped)

Env: SPEC_LOOP_COUNT=1 SPEC_PHASE1_RETRIES=1 SPEC_PHASE2_RETRIES=0. Re-ran only previously failing gates: `traceability`, `test-suite`, `env-docs`. Unchanged gates (complexity, design-principles, bandit, e2e-skip, spot check) stand from attempt 1.

## Verdict (attempt 2): PASS

Failing gate IDs: none. Prior failures resolved at attempt 2, phase 1.

## Evidence: scenario traceability (attempt 2)

command: .standards/scripts/check-scenario-traceability.sh --spec 011-voice-media-pipeline --json
exit: 0
at: 2026-11-27T12:21:38Z

{"passes":47,"fails":[]}
(AC-011-18 → test_s011_ac_011_18_english_turn_uses_english_voice; AC-011-19 → test_s011_ac_011_19_unsupported_language_falls_back_to_tenant_locale)

## Evidence: full test suite (attempt 2)

command: uv run pytest
exit: 0
at: 2026-11-27T12:21:39Z
Test-run hash: 7bf98f277977d2c853ad9fbfb15f9aa3aabf0c2b4046eb6299f3e126468e9e17

SUMMARY: mode=run exit=0 signal=0 log_lines=13 log=/tmp/opencode/pl/s2.log
853 passed, 5 deselected in 150.61s (0:02:30)
full log: §Raw log: full test suite (attempt 2)

Count reconciliation: attempt 1 collected 853 (852 passed + 1 failed). The old AC-011-18/19 test was parametrized with 2 ids; splitting into 2 plain tests keeps 853. 853 includes the 4 property tests. Consistent with Refactorer and Coder claims.

Flakiness check (test_s011_ac_011_47 ×3):
command: uv run pytest -q tests/acceptance/test_s011_ac_010_telephony_rename.py -k ac_011_47  (×3)
exit: 0, 0, 0
at: 2026-11-27T12:24:49Z
Result: 1 passed each run. Attempt-1 failure was deterministic (doc literals), now fixed; `grep TWILIO_NOT_CONFIGURED docs` outside docs/changes, docs/research: 0 hits.

## Evidence: env-docs (attempt 2)

command: manual row-by-row check of docs/operations/puesta-en-marcha.md §Variables de entorno against app/core/config.py, app/core/tenant_loader.py, app/api/routers/twilio_webhooks.py, app/api/security.py, app/api/routers/meta_webhooks.py, app/api/routers/voice_media.py, app/main.py
exit: 0
at: 2026-11-27T12:24:49Z

- WEBHOOK_SECRET → 503 WEBHOOK_SECRET_NOT_CONFIGURED (security.py:23, core/security.py:18). Match.
- TELEPHONY_AUTH_TOKEN → 503 TELEPHONY_NOT_CONFIGURED (twilio_webhooks.py:50, used at :59 dial-status and :104 voice); tenant auth_token_env → startup TenantConfigError (tenant_loader.py:19,87-92); media handshake uses tenant token (voice_media.py:90-94, close 1008). Match.
- TELEPHONY_ACCOUNT_SID, STT_API_KEY, LLM_API_KEY, TTS_CREDENTIALS → startup TenantConfigError (_ENV_SECTIONS includes voice). Match.
- PUBLIC_BASE_URL → 503 TELEPHONY_NOT_CONFIGURED via _check_signature. Match.
- META_VERIFY_TOKEN / META_APP_SECRET → 503 META_NOT_CONFIGURED (meta_webhooks.py:36,46). Match.
- VOICE_MEDIA_STREAM_URL → 503 MEDIA_STREAM_NOT_CONFIGURED (twilio_webhooks.py:128); handshake rejected (voice_media.py:91). Match.
- DATABASE_URL default sqlite:///./receptionist.db; TENANTS_DIR default config/tenants (config.py:41, tenant_loader.py:17); MESSAGE_LOG_RETENTION_DAYS default 90, max 365 (config.py:8,10). Match.
- ADMIN_SESSION_SECRET → TenantConfigError if any tenant has admin (main.py:73-78). Match.
- Note on tenant *_env → _check_env_refs startup failure. Match.
Mismatches: 0.

## Raw log: full test suite (attempt 2)

command: uv run pytest
exit: 0
at: 2026-11-27T12:21:39Z

........................................................................ [  8%]
........................................................................ [ 16%]
........................................................................ [ 25%]
........................................................................ [ 33%]
........................................................................ [ 42%]
........................................................................ [ 50%]
........................................................................ [ 59%]
........................................................................ [ 67%]
........................................................................ [ 75%]
........................................................................ [ 84%]
........................................................................ [ 92%]
.............................................................            [100%]
853 passed, 5 deselected in 150.61s (0:02:30)
