# 013-cleanup-followups — Verification (stage 4)

Attempt: attempt 1, phase 1 (SPEC_LOOP_COUNT=0, SPEC_PHASE1_RETRIES=0, SPEC_PHASE2_RETRIES=0)
Mode: full. Worktree: /tmp/opencode/ra-013, branch spec/013-cleanup-followups, base origin/main 6e743fc.

## Verdict: FAIL

Failing gate IDs: `traceability`

- traceability: AC-013-15 and AC-013-17 have no test referencing them (exit 1). Mandatory check (1) "all 19 AC-013-NN scenarios have a test_s013_ test" fails: no `test_s013_ac_013_15_*` and no `test_s013_ac_013_17_*`. AC-013-17 behavior IS asserted in `test_s005_ac_003_07_logout` (spot-check below), and AC-013-15 holds (ruff check / format --check exit 0), but neither is traced by name. Route: Coder (add tests named for AC-013-15 and AC-013-17; no production change needed).

Warnings (recorded, not stops):
- W1 test-suite: 1 skipped — `tests.unit.test_s008_repo_hygiene::test_s008_ac_008_07_recipient_phone_absent_from_tracked_files` ("missing env var(s): E2E_RECIPIENT_PHONE"). Pre-existing spec 008 env guard (AC-008-08 asserts the skip), test file only touched by an authorized narrowing line; out of scope per Stop-and-Ask "Out-of-scope finding". Re-run with a unique dummy value `E2E_RECIPIENT_PHONE=+34987654321777` → 1 passed. Propose follow-up spec if a skip must never appear.
- W2 safe_log_value: output may be 65 chars (64 + "…"), so not idempotent at default limit. AC-013-09 ("64 `9` followed by `…`") and AC-013-13 ("length ≤ 65") match this; no scenario requires ≤64 total → WARN, not FAIL. Property test `test_s013_property_safe_log_value_is_clean_bounded_and_idempotent` checks idempotence only with `limit=len(result)`; name overstates it.
- W3 merged-test diff: `tests/unit/test_s008_workflow.py:35` adds a `# type: ignore[call-overload]` (Task 1 lists only *removal* of unused ignores). Type-only, no runtime/assert effect; flag for PR body.
- W4 merged-test diff: non-assert UP017 rewrites (`timezone.utc`→`UTC`) in ~30 test/support lines and the I001 import reorder in `tests/acceptance/test_s011_ac_001_dependencies.py` are not individually listed in the authorized table; they are required by Task 4 (`ruff check .` exit 0 covers tests) and are identity-equivalent (`UTC is timezone.utc`). List them in the PR body.
- W5 design-principles: 0 FAIL, 99 WARN (claim said 9 WARN; 9 is the gate count).

## Evidence: scenario traceability

command: .standards/scripts/check-scenario-traceability.sh --spec 013-cleanup-followups --json
exit: 1
at: 2026-11-28T08:42:04Z

{
  "checks": [1, 2],
  "passes": ["AC-013-01 — traced to a test", "AC-013-02 — traced to a test", "AC-013-03 — traced to a test", "AC-013-04 — traced to a test", "AC-013-05 — traced to a test", "AC-013-06 — traced to a test", "AC-013-07 — traced to a test", "AC-013-08 — traced to a test", "AC-013-09 — traced to a test", "AC-013-10 — traced to a test", "AC-013-11 — traced to a test", "AC-013-12 — traced to a test", "AC-013-13 — traced to a test", "AC-013-14 — traced to a test", "AC-013-16 — traced to a test", "AC-013-18 — traced to a test", "AC-013-19 — traced to a test"],
  "fails": ["AC-013-15 — scenario defined in specs/013-cleanup-followups/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-013-17 — scenario defined in specs/013-cleanup-followups/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced."]
}

## Evidence: full test suite

command: uv run pytest -q -rs --junitxml=/tmp/pipeline/013-junit.xml
exit: 0
at: 2026-11-28T08:35:16Z
Test-run hash: d0c43fdfd568c1253fcbe5a9d5a6d299ee5b3de6916367d1854c74078104d9f1
(pre-run hash identical: d0c43fdfd568c1253fcbe5a9d5a6d299ee5b3de6916367d1854c74078104d9f1)

SUMMARY: mode=run exit=0 signal=0 log_lines=17 log=/tmp/pipeline/013-verifier-suite.log
junit: tests=1028 failures=0 errors=0 skipped=1 time=376.631
skipped: tests.unit.test_s008_repo_hygiene test_s008_ac_008_07_recipient_phone_absent_from_tracked_files — missing env var(s): E2E_RECIPIENT_PHONE
targeted: E2E_RECIPIENT_PHONE=+34987654321777 uv run pytest -q tests/unit/test_s008_repo_hygiene.py -k recipient_phone → 1 passed
full log: §Raw log: full test suite

Supporting static gates (same check, real runs, 2026-11-28T08:42:41Z):
- `uv run mypy --strict app tests` → exit 0, "Success: no issues found in 303 source files"
- `uv run ruff check .` → exit 0, "All checks passed!"  (AC-013-15 part 1)
- `uv run ruff format --check .` → exit 0, "349 files already formatted"  (AC-013-15 part 2)
- `uv run bandit -r app/` (CI's exact command, full output read) → exit 0, Total issues Low 0 / Medium 0 / High 0, Files skipped (0)

## Evidence: complexity gate

command: uv run ruff check --select C901 app tests
exit: 0
at: 2026-11-28T08:42:41Z

All checks passed!
(pyproject: [tool.ruff.lint.mccabe] max-complexity = 6; select includes "C90")

## Evidence: design-principles gate

command: .standards/scripts/check-code-principles.sh --json
exit: 0
at: 2026-11-28T08:42:05Z

{
  "tier": "mvp",
  "gates": ["complexity", "dry", "yagni", "solid", "component-per-file", "property-tests", "comments", "naming", "null-discipline"],
  "fails": [],
  "warns": [{ "message": "Cyclomatic complexity >6 (python): ./app/services/whatsapp_booking.py:50:59:_price_line:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/services/whatsapp_booking.py", "line": "50" }, { "message": "Cyclomatic complexity >6 (python): ./app/services/booking_tools.py:107:121:_find_slots:CC=8 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/services/booking_tools.py", "line": "107" }, { "message": "Cyclomatic complexity >6 (python): ./app/core/tenant_config.py:255:263:_routing_problems:CC=8 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/core/tenant_config.py", "line": "255" }, { "message": "Cyclomatic complexity >6 (python): ./app/adapters/voice/selfhosted/llm.py:104:118:build:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/adapters/voice/selfhosted/llm.py", "line": "104" }, { "message": "Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:25:37:_reply:CC=12 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/adapters/messaging/meta_inbound.py", "line": "25" }, { "message": "Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:37:44:_profile_name:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/adapters/messaging/meta_inbound.py", "line": "37" }, { "message": "Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:69:82:inbound_events:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/adapters/messaging/meta_inbound.py", "line": "69" }, { "message": "Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:50): to: str, /template_name: str, /params: Mapping[str, str], /self,", "file": "./app/adapters/messaging/in_memory.py", "line": "50" }, { "message": "Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:51): template_name: str, /params: Mapping[str, str], /buttons: Sequence[Button] = (), /to: str,", "file": "./app/adapters/messaging/in_memory.py", "line": "51" }, { "message": "Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:49): self, /to: str, /template_name: str, /def send_template(", "file": "./app/adapters/messaging/in_memory.py", "line": "49" }, { "message": "Possible duplication (3x identical 4-line block, first at ./app/adapters/calendar/calcom.py:59): if isinstance(sent, Err): /return sent /try: /)", "file": "./app/adapters/calendar/calcom.py", "line": "59" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:12): validate_rows, /) /from app.domain.ports import MessagingResult /validate_buttons,", "file": "./app/adapters/messaging/in_memory.py", "line": "12" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/api/routers/inbox.py:119): tenant = _tenant(container, token) /conv = _handed_off(store, tenant, digits) /form = await _form(request) /) -> Response:", "file": "./app/api/routers/inbox.py", "line": "119" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/api/routers/inbox.py:116): store: ConversationStoreDep, /lang: LangQuery = None, /) -> Response: /container: ContainerDep,", "file": "./app/api/routers/inbox.py", "line": "116" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/api/routers/inbox.py:114): request: Request, /container: ContainerDep, /store: ConversationStoreDep, /digits: str,", "file": "./app/api/routers/inbox.py", "line": "114" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/api/routers/meta_webhooks.py:55): raise ApiError(400, \"INVALID_PAYLOAD\", \"body is not valid JSON\") from None /if not isinstance(payload, dict): /raise ApiError(400, \"INVALID_PAYLOAD\", \"body must be a JSON object\") /except ValueError:", "file": "./app/api/routers/meta_webhooks.py", "line": "55" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/adapters/voice/in_memory.py:48): parsed = parse_payload(_Payload, payload) /if isinstance(parsed, Err): /return parsed /def normalize_end_of_call(self, payload: Mapping[str, Any]) -> EndOfCallResult:", "file": "./app/adapters/voice/in_memory.py", "line": "48" }, { "message": "SRP: possible god file (python) — ./app/services/voice_session.py: 176 lines, 16 methods (split by responsibility)", "file": "./app/services/voice_session.py", "line": "" }, { "message": "SRP: possible god file (python) — ./app/core/tenant_config.py: 304 lines, 18 methods (split by responsibility)", "file": "./app/core/tenant_config.py", "line": "" }, { "message": "SRP: possible god file (python) — ./app/core/tenant_factories.py: 145 lines, 18 methods (split by responsibility)", "file": "./app/core/tenant_factories.py", "line": "" }, { "message": "SRP: possible god file (python) — ./app/domain/ports.py: 102 lines, 16 methods (split by responsibility)", "file": "./app/domain/ports.py", "line": "" }, { "message": "OCP: 4-branch if/elif chain (python) — ./app/adapters/voice/selfhosted/processors.py (consider polymorphism or a dispatch dict)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "90" }, { "message": "LSP: 5 isinstance checks in one file (python) — ./app/services/booking_tools.py (suggests broken substitutability or type dispatch)", "file": "./app/services/booking_tools.py", "line": "" }, { "message": "LSP: 3 isinstance checks in one file (python) — ./app/services/booking_service.py (suggests broken substitutability or type dispatch)", "file": "./app/services/booking_service.py", "line": "" }, { "message": "LSP: 7 isinstance checks in one file (python) — ./app/adapters/voice/selfhosted/processors.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "" }, { "message": "LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/staff_calendar.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "" }, { "message": "LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/http_client.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/calendar/http_client.py", "line": "" }, { "message": "LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/calendly.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/calendar/calendly.py", "line": "" }, { "message": "Comments: comment restates the following line (./session-start-check.sh:25)", "file": "./session-start-check.sh", "line": "25" }, { "message": "Comments: comment restates the following line (./session-start-check.sh:43)", "file": "./session-start-check.sh", "line": "43" }, { "message": "Comments: comment restates the following line (./session-end-check.sh:14)", "file": "./session-end-check.sh", "line": "14" }, { "message": "Comments: comment restates the following line (./session-end-check.sh:38)", "file": "./session-end-check.sh", "line": "38" }, { "message": "Comments: commented-out code (./scripts/backup-sqlite.sh:6)", "file": "./scripts/backup-sqlite.sh", "line": "6" }, { "message": "Naming: more than three parameters (_send) (./app/adapters/calendar/calcom.py:33)", "file": "./app/adapters/calendar/calcom.py", "line": "33" }, { "message": "Naming: more than three parameters (_attempt) (./app/adapters/calendar/http_client.py:83)", "file": "./app/adapters/calendar/http_client.py", "line": "83" }, { "message": "Naming: more than three parameters (__init__) (./app/adapters/calendar/staff_calendar.py:48)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "48" }, { "message": "Naming: more than three parameters (_fetch_slots) (./app/adapters/calendar/staff_calendar.py:66)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "66" }, { "message": "Naming: more than three parameters (request) (./app/adapters/calendar/staff_calendar.py:108)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "108" }, { "message": "Naming: more than three parameters (send_buttons) (./app/adapters/messaging/in_memory.py:41)", "file": "./app/adapters/messaging/in_memory.py", "line": "41" }, { "message": "Naming: more than three parameters (send_list) (./app/adapters/messaging/in_memory.py:46)", "file": "./app/adapters/messaging/in_memory.py", "line": "46" }, { "message": "Naming: more than three parameters (send_buttons) (./app/adapters/messaging/meta_cloud.py:68)", "file": "./app/adapters/messaging/meta_cloud.py", "line": "68" }, { "message": "Naming: more than three parameters (send_list) (./app/adapters/messaging/meta_cloud.py:75)", "file": "./app/adapters/messaging/meta_cloud.py", "line": "75" }, { "message": "Naming: more than three parameters (_post) (./app/adapters/messaging/meta_cloud.py:108)", "file": "./app/adapters/messaging/meta_cloud.py", "line": "108" }, { "message": "Naming: more than three parameters (__init__) (./app/adapters/voice/selfhosted/llm.py:28)", "file": "./app/adapters/voice/selfhosted/llm.py", "line": "28" }, { "message": "Naming: more than three parameters () (./app/adapters/voice/selfhosted/llm.py:68)", "file": "./app/adapters/voice/selfhosted/llm.py", "line": "68" }, { "message": "Naming: more than three parameters (CallSession) (./app/adapters/voice/selfhosted/media_pipeline.py:96)", "file": "./app/adapters/voice/selfhosted/media_pipeline.py", "line": "96" }, { "message": "Naming: more than three parameters (CallFlow) (./app/adapters/voice/selfhosted/media_pipeline.py:97)", "file": "./app/adapters/voice/selfhosted/media_pipeline.py", "line": "97" }, { "message": "Naming: noise word in type name (CallProcessor) (./app/adapters/voice/selfhosted/processors.py:76)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "76" }, { "message": "Naming: more than three parameters (__init__) (./app/adapters/voice/selfhosted/processors.py:79)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "79" }, { "message": "Naming: more than three parameters (_speak) (./app/adapters/voice/selfhosted/processors.py:143)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "143" }, { "message": "Naming: noise word in type name (VadProcessor) (./app/adapters/voice/selfhosted/vad_processor.py:19)", "file": "./app/adapters/voice/selfhosted/vad_processor.py", "line": "19" }, { "message": "Naming: more than three parameters (_ignore) (./app/adapters/voice/selfhosted/vad_processor.py:50)", "file": "./app/adapters/voice/selfhosted/vad_processor.py", "line": "50" }, { "message": "Naming: more than three parameters (__init__) (./app/api/errors.py:12)", "file": "./app/api/errors.py", "line": "12" }, { "message": "Naming: more than three parameters (_forms) (./app/api/inbox_pages.py:72)", "file": "./app/api/inbox_pages.py", "line": "72" }, { "message": "Naming: more than three parameters () (./app/api/routers/admin/preview.py:24)", "file": "./app/api/routers/admin/preview.py", "line": "24" }, { "message": "Naming: more than three parameters (datetime) (./app/api/routers/admin/preview.py:46)", "file": "./app/api/routers/admin/preview.py", "line": "46" }, { "message": "Naming: more than three parameters (render_settings) (./app/api/routers/admin/settings_routes.py:60)", "file": "./app/api/routers/admin/settings_routes.py", "line": "60" }, { "message": "Naming: more than three parameters (_conversation_page) (./app/api/routers/inbox.py:132)", "file": "./app/api/routers/inbox.py", "line": "132" }, { "message": "Naming: more than three parameters (InboundConversationService) (./app/api/routers/meta_webhooks.py:75)", "file": "./app/api/routers/meta_webhooks.py", "line": "75" }, { "message": "Naming: more than three parameters (_check_signature) (./app/api/routers/twilio_webhooks.py:59)", "file": "./app/api/routers/twilio_webhooks.py", "line": "59" }, { "message": "Naming: more than three parameters (_check_signature) (./app/api/routers/twilio_webhooks.py:105)", "file": "./app/api/routers/twilio_webhooks.py", "line": "105" }, { "message": "Naming: more than three parameters (_serve) (./app/api/routers/voice_media.py:124)", "file": "./app/api/routers/voice_media.py", "line": "124" }, { "message": "Naming: more than three parameters (CallEnd) (./app/api/routers/voice_media.py:150)", "file": "./app/api/routers/voice_media.py", "line": "150" }, { "message": "Naming: more than three parameters (run_media_call) (./app/api/routers/voice_media.py:151)", "file": "./app/api/routers/voice_media.py", "line": "151" }, { "message": "Naming: single-character identifier (s) (./app/api/routers/voice_media.py:158)", "file": "./app/api/routers/voice_media.py", "line": "158" }, { "message": "Naming: more than three parameters (Factories) (./app/core/tenant_factories.py:136)", "file": "./app/core/tenant_factories.py", "line": "136" }, { "message": "Naming: more than three parameters () (./app/core/tenant_loader.py:19)", "file": "./app/core/tenant_loader.py", "line": "19" }, { "message": "Naming: more than three parameters (send_buttons) (./app/domain/ports.py:60)", "file": "./app/domain/ports.py", "line": "60" }, { "message": "Naming: more than three parameters (send_list) (./app/domain/ports.py:62)", "file": "./app/domain/ports.py", "line": "62" }, { "message": "Naming: more than three parameters (record_call) (./app/domain/ports.py:100)", "file": "./app/domain/ports.py", "line": "100" }, { "message": "Naming: more than three parameters (record_activity) (./app/repositories/conversation_store.py:63)", "file": "./app/repositories/conversation_store.py", "line": "63" }, { "message": "Naming: more than three parameters (LoggedMessage) (./app/repositories/conversation_store.py:113)", "file": "./app/repositories/conversation_store.py", "line": "113" }, { "message": "Naming: more than three parameters (record_onboarding) (./app/repositories/conversation_store.py:126)", "file": "./app/repositories/conversation_store.py", "line": "126" }, { "message": "Naming: more than three parameters (record_call) (./app/repositories/voice_usage.py:18)", "file": "./app/repositories/voice_usage.py", "line": "18" }, { "message": "Naming: more than three parameters (_add_seconds) (./app/repositories/voice_usage.py:36)", "file": "./app/repositories/voice_usage.py", "line": "36" }, { "message": "Naming: more than three parameters (record_followup) (./app/repositories/whatsapp_store.py:38)", "file": "./app/repositories/whatsapp_store.py", "line": "38" }, { "message": "Naming: more than three parameters (create_token) (./app/repositories/whatsapp_store.py:71)", "file": "./app/repositories/whatsapp_store.py", "line": "71" }, { "message": "Naming: more than three parameters (get_choice) (./app/repositories/whatsapp_store.py:84)", "file": "./app/repositories/whatsapp_store.py", "line": "84" }, { "message": "Naming: more than three parameters (_set_booked) (./app/repositories/whatsapp_store.py:98)", "file": "./app/repositories/whatsapp_store.py", "line": "98" }, { "message": "Naming: more than three parameters () (./app/services/admin_auth.py:68)", "file": "./app/services/admin_auth.py", "line": "68" }, { "message": "Naming: more than three parameters (_book) (./app/services/booking_tools.py:141)", "file": "./app/services/booking_tools.py", "line": "141" }, { "message": "Naming: more than three parameters (__init__) (./app/services/end_of_call.py:29)", "file": "./app/services/end_of_call.py", "line": "29" }, { "message": "Naming: more than three parameters (record_first_response) (./app/services/first_response.py:43)", "file": "./app/services/first_response.py", "line": "43" }, { "message": "Naming: more than three parameters (report_first_response) (./app/services/first_response.py:49)", "file": "./app/services/first_response.py", "line": "49" }, { "message": "Naming: more than three parameters (_quota_exhausted) (./app/services/followup.py:55)", "file": "./app/services/followup.py", "line": "55" }, { "message": "Naming: more than three parameters (notify_owner_text) (./app/services/followup.py:62)", "file": "./app/services/followup.py", "line": "62" }, { "message": "Naming: more than three parameters (record_followup) (./app/services/followup.py:77)", "file": "./app/services/followup.py", "line": "77" }, { "message": "Naming: more than three parameters (reply) (./app/services/inbox.py:62)", "file": "./app/services/inbox.py", "line": "62" }, { "message": "Naming: more than three parameters (_payload) (./app/services/media_call.py:79)", "file": "./app/services/media_call.py", "line": "79" }, { "message": "Naming: more than three parameters (notify_owner_text) (./app/services/outbound.py:23)", "file": "./app/services/outbound.py", "line": "23" }, { "message": "Naming: more than three parameters (should_connect) (./app/services/selfhosted_inbound.py:27)", "file": "./app/services/selfhosted_inbound.py", "line": "27" }, { "message": "Naming: more than three parameters (handle) (./app/services/selfhosted_inbound.py:31)", "file": "./app/services/selfhosted_inbound.py", "line": "31" }, { "message": "Naming: more than three parameters (_row) (./app/services/slot_offer.py:59)", "file": "./app/services/slot_offer.py", "line": "59" }, { "message": "Naming: more than three parameters (create_token) (./app/services/slot_offer.py:61)", "file": "./app/services/slot_offer.py", "line": "61" }, { "message": "Naming: more than three parameters (select) (./app/services/whatsapp_booking.py:79)", "file": "./app/services/whatsapp_booking.py", "line": "79" }, { "message": "Naming: more than three parameters (decline) (./app/services/whatsapp_booking.py:90)", "file": "./app/services/whatsapp_booking.py", "line": "90" }, { "message": "Naming: more than three parameters (notify_owner_text) (./app/services/whatsapp_booking.py:122)", "file": "./app/services/whatsapp_booking.py", "line": "122" }, { "message": "Naming: more than three parameters (_route) (./app/services/whatsapp_conversation.py:101)", "file": "./app/services/whatsapp_conversation.py", "line": "101" }, { "message": "Naming: more than three parameters (notify_owner_text) (./app/services/whatsapp_conversation.py:135)", "file": "./app/services/whatsapp_conversation.py", "line": "135" }]
}

## Evidence: scenario-to-behavior spot check

command: manual read of tests vs 20-acceptance Given/When/Then (AC-013-12, AC-013-17, AC-013-09, AC-013-18)
exit: 0
at: 2026-11-28T08:43:22Z

- AC-013-12 → `test_s013_ac_013_12_unknown_phone_number_id_is_logged_safely`: POSTs signed Meta payload with phone_number_id "999\nINJECTED" via `wa_app`/`post_meta`; asserts status 200, exactly one "unknown whatsapp" record, contains "999?INJECTED" and no "\n". Matches Given/When/Then. OK.
- AC-013-17 → asserted in `tests/acceptance/test_s005_ac_003_auth.py::test_s005_ac_003_07_logout` (existing 303 + location assertions kept; added `cookie.startswith(f"{COOKIE_NAME}=")` and `max-age=0` or `expires=thu, 01 jan 1970`). Behavior matches, but no test name carries AC-013-17 → traceability finding.
- AC-013-09 → `test_s013_ac_013_09_length_capped_at_64`: `safe_log_value("9"*100) == "9"*64 + "…"`. Exact. OK.
- AC-013-18 → `test_s013_ac_013_18_csrf_rejects_non_ascii_without_raising`: `AUTH.valid_csrf(SESSION, "tökén-ñ") is False`, would raise if it raised. OK. Plus `@example(tampered="tökén-ñ")` / `@example(index=0, char="é")` added to the two CSRF property tests.

## Evidence: unaccounted behavior

command: git diff origin/main -- app/ .github/workflows/ci-python.yml pyproject.toml tests/
exit: 0
at: 2026-11-28T08:43:22Z

app/ hunks classified (mandatory check 3):
- staff_calendar.py, container.py, domain/timestamps.py, services/voice_session.py: `timezone.utc`→`UTC` import/use (Task 4 UP017; identity, no behavior change).
- media_pipeline.py, media_session.py: `TWILIO_SAMPLE_RATE`→`TELEPHONY_SAMPLE_RATE` (=8000) rename (Task 2).
- webhook_signatures.py: `META_PREFIX`→`SIGNATURE_PREFIX` (="sha256=") rename (Task 2).
- core/logging.py: new pure `safe_log_value(value, limit=64)` (Task 3).
- api/routers/meta_webhooks.py: import + unknown-id warning logs `safe_log_value(ident)` (Task 3, the only intended behavior change). Known-id routing unchanged.
No other app/ change.

ci-python.yml (mandatory check 4): single hunk `uv run mypy --strict app` → `uv run mypy --strict app tests`; every `uses:` remains pinned to a 40-hex SHA; no `uses:` line changed.
pyproject.toml: target-version py310→py311; `ignore = ["UP042"]` with spec-013 comment (Task 4). No mypy config loosened.

tests/ diff vs origin/main (mandatory check 2), 42 files, 138+/121-. Removed lines containing `assert`: exactly 4, all D2-listed UP017 rewrites (test_s010_ac_007_minute_usage.py:62, test_s010_selfhosted_properties.py:89, test_timestamps.py:14, test_s010_booking_tools_unit.py:85) with identical comparisons using `UTC`. No assert removed or loosened. Other changes: annotations (`Any`, `CallerDetails`, fixture tuple types, `Generator[None, Any, None]`), removed unused `httpx.Response` imports and unused `# type: ignore`s, `list[str]()` for `[]`, `monkeypatch.setattr(subprocess, ...)` (same module object as `harness.subprocess`), `blacklist_categories` tuple→list, 3 `assert skipped.value.msg is not None` narrowing guards added before existing `in` checks, Task 2 identifier renames (values unchanged), two s010 function renames (bodies unchanged), AC-003-07 stricter assertions, CSRF `@example`s, UP017/I001 rewrites. All authorized; see W3/W4.
Untracked new file: tests/unit/test_s013_cleanup.py (spec tests).

## Raw log: full test suite

command: uv run pytest -q -rs --junitxml=/tmp/pipeline/013-junit.xml
exit: 0
at: 2026-11-28T08:35:16Z

........................................................................ [  7%]
........................................................................ [ 14%]
........................................................................ [ 21%]
........................................................................ [ 28%]
........................................................................ [ 35%]
........................................................................ [ 42%]
........................................................................ [ 49%]
........................................................................ [ 56%]
........................................................................ [ 63%]
........................................................................ [ 70%]
........................................................................ [ 77%]
........................................................................ [ 84%]
........................................................................ [ 91%]
.s...................................................................... [ 98%]
....................                                                     [100%]
=========================== short test summary info ============================
SKIPPED [1] tests/unit/test_s008_repo_hygiene.py:27: missing env var(s): E2E_RECIPIENT_PHONE

## Telemetry record

record-gate-run.sh appended: {"specSlug":"013-cleanup-followups","gatesFailed":["traceability"],"warnings":5,"durationSec":497,"outcome":"fail","runId":"b942a7f0-36fb-4863-98fe-bb86521484f0","loopCount":0,"phase1Retries":0,"phase2Retries":0}

---

# Re-verification: attempt 2, phase 1 (scoped)

Env: SPEC_LOOP_COUNT=1 SPEC_PHASE1_RETRIES=1 SPEC_PHASE2_RETRIES=0. Scope: previously failing gate `traceability`, plus full test-suite and merged-test immutability as requested. Other gates' attempt-1 results stand.

## Verdict (attempt 2): PASS

Failing gate IDs: none. Warnings W1–W5 from attempt 1 stand. D3 (resolves W3) and D4 (resolves W4) are now recorded in 45-decisions.md.

## Evidence: scenario traceability (attempt 2)

command: .standards/scripts/check-scenario-traceability.sh --spec 013-cleanup-followups --json
exit: 0
at: 2026-11-28T08:52:03Z

{
  "checks": [1, 2],
  "passes": ["AC-013-01 — traced to a test", "AC-013-02 — traced to a test", "AC-013-03 — traced to a test", "AC-013-04 — traced to a test", "AC-013-05 — traced to a test", "AC-013-06 — traced to a test", "AC-013-07 — traced to a test", "AC-013-08 — traced to a test", "AC-013-09 — traced to a test", "AC-013-10 — traced to a test", "AC-013-11 — traced to a test", "AC-013-12 — traced to a test", "AC-013-13 — traced to a test", "AC-013-14 — traced to a test", "AC-013-15 — traced to a test", "AC-013-16 — traced to a test", "AC-013-17 — traced to a test", "AC-013-18 — traced to a test", "AC-013-19 — traced to a test"],
  "fails": []
}

Delta vs attempt 1: AC-013-15 → test_s013_ac_013_15_ruff_check_and_format_are_clean, AC-013-17 → test_s013_ac_013_17_logout_expires_the_admin_session_cookie. 19/19 scenarios traced; 19 distinct `def test_s013_ac_013_NN` in tests/unit/test_s013_cleanup.py.

## Evidence: full test suite (attempt 2)

command: uv run pytest -q -rs --junitxml=/tmp/pipeline/013-junit-a2.xml
exit: 0
at: 2026-11-28T08:52:04Z
Test-run hash: 3af0a6100955bb96bcdb280a4053ff62cc546d6d01f751c24030b119216c5c37

SUMMARY: mode=run exit=0 signal=0 log_lines=17 log=/tmp/pipeline/013-verifier-suite-a2.log
junit: tests=1030 failures=0 errors=0 skipped=1 time=358.217
skipped: tests.unit.test_s008_repo_hygiene test_s008_ac_008_07_recipient_phone_absent_from_tracked_files — missing env var(s): E2E_RECIPIENT_PHONE (W1, pre-existing, unchanged)
AC-013-15 test ran (not skipped; it only skips when ruff is missing from the venv).
full log: §Raw log: full test suite (attempt 2)

## Evidence: merged-test immutability (attempt 2)

command: git diff origin/main --stat -- tests/ ; git diff origin/main --numstat -- tests/acceptance/test_s005_ac_003_auth.py
exit: 0
at: 2026-11-28T08:52:04Z

 42 files changed, 138 insertions(+), 121 deletions(-)   (identical to attempt 1)
4	0	tests/acceptance/test_s005_ac_003_auth.py            (same 4 added lines as attempt 1; test_s005_ac_003_07 untouched since)
Only new/changed test file since attempt 1: untracked tests/unit/test_s013_cleanup.py.

## Raw log: full test suite (attempt 2)

command: uv run pytest -q -rs --junitxml=/tmp/pipeline/013-junit-a2.xml
exit: 0
at: 2026-11-28T08:52:04Z

........................................................................ [  6%]
........................................................................ [ 13%]
........................................................................ [ 20%]
........................................................................ [ 27%]
........................................................................ [ 34%]
........................................................................ [ 41%]
........................................................................ [ 48%]
........................................................................ [ 55%]
........................................................................ [ 62%]
........................................................................ [ 69%]
........................................................................ [ 76%]
........................................................................ [ 83%]
........................................................................ [ 90%]
.s...................................................................... [ 97%]
......................                                                   [100%]
=========================== short test summary info ============================
SKIPPED [1] tests/unit/test_s008_repo_hygiene.py:27: missing env var(s): E2E_RECIPIENT_PHONE

## Telemetry record (attempt 2)

record-gate-run.sh appended: {"specSlug":"013-cleanup-followups","gatesFailed":[],"warnings":5,"durationSec":377,"outcome":"pass","runId":"74edfa18-1214-4b0f-8917-33b69d3a1b72","loopCount":1,"phase1Retries":1,"phase2Retries":0}
