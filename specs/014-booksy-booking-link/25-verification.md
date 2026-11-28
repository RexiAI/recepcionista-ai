# 014-booksy-booking-link — Verification (stage 4)

Attempt: attempt 1, phase 1 (SPEC_LOOP_COUNT=0, SPEC_PHASE1_RETRIES=0, SPEC_PHASE2_RETRIES=0)
Mode: full (`45-decisions.md`, classifier). Worktree: `/home/dbueno/projects/recepcionista-ai-014`,
branch `spec/014-booksy-booking-link`, base HEAD `47f0487` (spec 013 merge).

## Verdict: PASS

Every gate ran, none reported a finding. Warnings recorded and flagged, not stops:

- W1 test-suite: 1 skipped — `tests.unit.test_s008_repo_hygiene::test_s008_ac_008_07_recipient_phone_absent_from_tracked_files`
  ("missing env var(s): E2E_RECIPIENT_PHONE"). Pre-existing spec 008 env guard (AC-008-08 asserts the
  skip); the file is unmodified by spec 014. Targeted re-run with a fresh unique dummy value
  `E2E_RECIPIENT_PHONE=+34900000000123` → 1 passed. Note: the dummy value used by the spec 013
  verification (`+34987654321777`) now lives in the archive `docs/changes/013-cleanup-followups.md`,
  so re-using it fails that guard — the test is doing its job, not a spec 014 defect.
- W2 design-principles: 0 FAIL, 99 WARN (exit 0). Python/Rust findings are WARN-only per ADR 0006 D6
  (mvp tier). All 99 are pre-existing tree-wide signals; none is a FAIL. One WARN grew because of this
  spec: `app/core/tenant_config.py` god-file heuristic now reports 322 lines / 20 methods (HEAD: 304 /
  18), from the Task 1 field + validator and the Refactorer's `_routing_problems`/`_price_problems`
  split. The file was already over the >15-method hint before this spec; flag it to the Architect as a
  follow-up candidate (extracting the URL rule into its own module would not remove the field).
- W3 complexity: `ruff` C901 on `app tests` and on every changed file is clean; `mypy --strict app tests`
  clean. No new complexity finding.

Observation (out of scope, recorded not fixed): a slot token minted *before* `booking_url` was added to
a tenant's config can still reach `BookingConfirmationService.select`/`confirm` and then
`calendar.book`. The spec's stated rule covers every caller of `SlotOfferService.offer` (the gate is
there); this is pre-existing spec 007 behaviour with a config-change race, not a Task 3 violation.
Propose a follow-up spec if stale tokens must be invalidated on config change.

## Evidence: scenario traceability

command: .standards/scripts/check-scenario-traceability.sh --spec 014-booksy-booking-link --json
exit: 0
at: 2026-11-28T14:32:32Z

{
  "checks": [1, 2],
  "passes": ["AC-014-01 — traced to a test", "AC-014-02 — traced to a test", "AC-014-03 — traced to a test", "AC-014-04 — traced to a test", "AC-014-05 — traced to a test", "AC-014-06 — traced to a test", "AC-014-07 — traced to a test", "AC-014-08 — traced to a test", "AC-014-09 — traced to a test", "AC-014-10 — traced to a test", "AC-014-11 — traced to a test", "AC-014-12 — traced to a test", "AC-014-13 — traced to a test", "AC-014-14 — traced to a test", "AC-014-15 — traced to a test", "AC-014-16 — traced to a test", "AC-014-17 — traced to a test", "AC-014-18 — traced to a test"],
  "fails": []
}

## Evidence: full test suite

command: .standards/scripts/agent-test-summary.sh --run /tmp/pipeline/014-booksy-booking-link-verifier-test-suite.log -- uv run pytest
exit: 0
at: 2026-11-28T14:31:53Z
Test-run hash: a9739974f61e823a6a1f6edbafbf3663282bfc6ea65eb7b2f632bd0dd960e4eb
(pre-run hash captured before the suite finished, 2026-11-28T14:32:36Z: a9739974f61e823a6a1f6edbafbf3663282bfc6ea65eb7b2f632bd0dd960e4eb — identical; no worktree change during the run)

SUMMARY: mode=run exit=0 signal=0 log_lines=16 log=/tmp/pipeline/014-booksy-booking-link-verifier-test-suite.log
1076 passed, 1 skipped, 28 deselected in 401.99s (0:06:41)
SKIPPED [1] tests/unit/test_s008_repo_hygiene.py:27: missing env var(s): E2E_RECIPIENT_PHONE
targeted: E2E_RECIPIENT_PHONE=+34900000000123 uv run pytest -q tests/unit/test_s008_repo_hygiene.py -k recipient_phone → 1 passed (2026-11-28T14:39:07Z)
28 deselected = the pyproject `-m 'not e2e'` exclusion; `--strict-markers` active, so no typo'd marker hid a test.
full log: §Raw log: full test suite

Supporting static gates (same check, real runs):
- `uv run ruff check .` → exit 0, "All checks passed!" (2026-11-28T14:39:33Z)
- `uv run mypy --strict app tests` → exit 0, "Success: no issues found in 310 source files" (2026-11-28T14:33:48Z)

## Evidence: complexity gate

command: uv run ruff check --select C901 app tests
exit: 0
at: 2026-11-28T14:33:48Z

All checks passed!
(pyproject: `[tool.ruff.lint] select` includes "C90"; `[tool.ruff.lint.mccabe] max-complexity = 6`.)

Delta — the changed files themselves, same gate, run directly on the diff:
command: uv run ruff check app/core/tenant_config.py app/domain/message_catalog.py app/services/followup.py app/services/slot_offer.py tests/support/whatsapp.py tests/acceptance/test_s014_booking_flow_link.py tests/acceptance/test_s014_booking_link_message.py tests/acceptance/test_s014_booking_url_config.py tests/acceptance/test_s014_missed_call_followup_link.py tests/property/test_s014_booking_link_properties.py tests/unit/tenants/test_s014_booking_url_unit.py tests/unit/whatsapp/test_s014_booking_link_unit.py
exit: 0
at: 2026-11-28T14:32:32Z

All checks passed!

## Evidence: design-principles gate

command: .standards/scripts/check-code-principles.sh --json
exit: 0
at: 2026-11-28T14:32:36Z

{
  "tier": "mvp",
  "gates": ["complexity", "dry", "yagni", "solid", "component-per-file", "property-tests", "comments", "naming", "null-discipline"],
  "fails": [],
  "warns": [{ "message": "Cyclomatic complexity >6 (python): ./app/services/whatsapp_booking.py:50:59:_price_line:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/services/whatsapp_booking.py", "line": "50" }, { "message": "Cyclomatic complexity >6 (python): ./app/services/booking_tools.py:107:121:_find_slots:CC=8 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/services/booking_tools.py", "line": "107" }, { "message": "Cyclomatic complexity >6 (python): ./app/adapters/voice/selfhosted/llm.py:104:118:build:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/adapters/voice/selfhosted/llm.py", "line": "104" }, { "message": "Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:25:37:_reply:CC=12 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/adapters/messaging/meta_inbound.py", "line": "25" }, { "message": "Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:37:44:_profile_name:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/adapters/messaging/meta_inbound.py", "line": "37" }, { "message": "Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:69:82:inbound_events:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/adapters/messaging/meta_inbound.py", "line": "69" }, { "message": "Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:50): to: str, /template_name: str, /params: Mapping[str, str], /self,", "file": "./app/adapters/messaging/in_memory.py", "line": "50" }, { "message": "Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:51): template_name: str, /params: Mapping[str, str], /buttons: Sequence[Button] = (), /to: str,", "file": "./app/adapters/messaging/in_memory.py", "line": "51" }, { "message": "Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:49): self, /to: str, /template_name: str, /def send_template(", "file": "./app/adapters/messaging/in_memory.py", "line": "49" }, { "message": "Possible duplication (3x identical 4-line block, first at ./app/adapters/calendar/calcom.py:59): if isinstance(sent, Err): /return sent /try: /)", "file": "./app/adapters/calendar/calcom.py", "line": "59" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:12): validate_rows, /) /from app.domain.ports import MessagingResult /validate_buttons,", "file": "./app/adapters/messaging/in_memory.py", "line": "12" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/api/routers/inbox.py:119): tenant = _tenant(container, token) /conv = _handed_off(store, tenant, digits) /form = await _form(request) /) -> Response:", "file": "./app/api/routers/inbox.py", "line": "119" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/api/routers/inbox.py:116): store: ConversationStoreDep, /lang: LangQuery = None, /) -> Response: /container: ContainerDep,", "file": "./app/api/routers/inbox.py", "line": "116" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/api/routers/inbox.py:114): request: Request, /container: ContainerDep, /store: ConversationStoreDep, /digits: str,", "file": "./app/api/routers/inbox.py", "line": "114" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/api/routers/meta_webhooks.py:55): raise ApiError(400, \"INVALID_PAYLOAD\", \"body is not valid JSON\") from None /if not isinstance(payload, dict): /raise ApiError(400, \"INVALID_PAYLOAD\", \"body must be a JSON object\") /except ValueError:", "file": "./app/api/routers/meta_webhooks.py", "line": "55" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/adapters/voice/in_memory.py:48): parsed = parse_payload(_Payload, payload) /if isinstance(parsed, Err): /return parsed /def normalize_end_of_call(self, payload: Mapping[str, Any]) -> EndOfCallResult:", "file": "./app/adapters/voice/in_memory.py", "line": "48" }, { "message": "SRP: possible god file (python) — ./app/services/voice_session.py: 176 lines, 16 methods (split by responsibility)", "file": "./app/services/voice_session.py", "line": "" }, { "message": "SRP: possible god file (python) — ./app/core/tenant_config.py: 322 lines, 20 methods (split by responsibility)", "file": "./app/core/tenant_config.py", "line": "" }, { "message": "SRP: possible god file (python) — ./app/core/tenant_factories.py: 145 lines, 18 methods (split by responsibility)", "file": "./app/core/tenant_factories.py", "line": "" }, { "message": "SRP: possible god file (python) — ./app/domain/ports.py: 102 lines, 16 methods (split by responsibility)", "file": "./app/domain/ports.py", "line": "" }, { "message": "OCP: 4-branch if/elif chain (python) — ./app/adapters/voice/selfhosted/processors.py (consider polymorphism or a dispatch dict)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "90" }, { "message": "LSP: 5 isinstance checks in one file (python) — ./app/services/booking_tools.py (suggests broken substitutability or type dispatch)", "file": "./app/services/booking_tools.py", "line": "" }, { "message": "LSP: 3 isinstance checks in one file (python) — ./app/services/booking_service.py (suggests broken substitutability or type dispatch)", "file": "./app/services/booking_service.py", "line": "" }, { "message": "LSP: 7 isinstance checks in one file (python) — ./app/adapters/voice/selfhosted/processors.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "" }, { "message": "LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/staff_calendar.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "" }, { "message": "LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/http_client.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/calendar/http_client.py", "line": "" }, { "message": "LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/calendly.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/calendar/calendly.py", "line": "" }, { "message": "Comments: comment restates the following line (./session-start-check.sh:25)", "file": "./session-start-check.sh", "line": "25" }, { "message": "Comments: comment restates the following line (./session-start-check.sh:43)", "file": "./session-start-check.sh", "line": "43" }, { "message": "Comments: comment restates the following line (./session-end-check.sh:14)", "file": "./session-end-check.sh", "line": "14" }, { "message": "Comments: comment restates the following line (./session-end-check.sh:38)", "file": "./session-end-check.sh", "line": "38" }, { "message": "Comments: commented-out code (./scripts/backup-sqlite.sh:6)", "file": "./scripts/backup-sqlite.sh", "line": "6" }, { "message": "Naming: more than three parameters (_send) (./app/adapters/calendar/calcom.py:33)", "file": "./app/adapters/calendar/calcom.py", "line": "33" }, { "message": "Naming: more than three parameters (_attempt) (./app/adapters/calendar/http_client.py:83)", "file": "./app/adapters/calendar/http_client.py", "line": "83" }, { "message": "Naming: more than three parameters (__init__) (./app/adapters/calendar/staff_calendar.py:48)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "48" }, { "message": "Naming: more than three parameters (_fetch_slots) (./app/adapters/calendar/staff_calendar.py:66)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "66" }, { "message": "Naming: more than three parameters (request) (./app/adapters/calendar/staff_calendar.py:108)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "108" }, { "message": "Naming: more than three parameters (send_buttons) (./app/adapters/messaging/in_memory.py:41)", "file": "./app/adapters/messaging/in_memory.py", "line": "41" }, { "message": "Naming: more than three parameters (send_list) (./app/adapters/messaging/in_memory.py:46)", "file": "./app/adapters/messaging/in_memory.py", "line": "46" }, { "message": "Naming: more than three parameters (send_buttons) (./app/adapters/messaging/meta_cloud.py:68)", "file": "./app/adapters/messaging/meta_cloud.py", "line": "68" }, { "message": "Naming: more than three parameters (send_list) (./app/adapters/messaging/meta_cloud.py:75)", "file": "./app/adapters/messaging/meta_cloud.py", "line": "75" }, { "message": "Naming: more than three parameters (_post) (./app/adapters/messaging/meta_cloud.py:108)", "file": "./app/adapters/messaging/meta_cloud.py", "line": "108" }, { "message": "Naming: more than three parameters (__init__) (./app/adapters/voice/selfhosted/llm.py:28)", "file": "./app/adapters/voice/selfhosted/llm.py", "line": "28" }, { "message": "Naming: more than three parameters () (./app/adapters/voice/selfhosted/llm.py:68)", "file": "./app/adapters/voice/selfhosted/llm.py", "line": "68" }, { "message": "Naming: more than three parameters (CallSession) (./app/adapters/voice/selfhosted/media_pipeline.py:96)", "file": "./app/adapters/voice/selfhosted/media_pipeline.py", "line": "96" }, { "message": "Naming: more than three parameters (CallFlow) (./app/adapters/voice/selfhosted/media_pipeline.py:97)", "file": "./app/adapters/voice/selfhosted/media_pipeline.py", "line": "97" }, { "message": "Naming: noise word in type name (CallProcessor) (./app/adapters/voice/selfhosted/processors.py:76)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "76" }, { "message": "Naming: more than three parameters (__init__) (./app/adapters/voice/selfhosted/processors.py:79)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "79" }, { "message": "Naming: more than three parameters (_speak) (./app/adapters/voice/selfhosted/processors.py:143)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "143" }, { "message": "Naming: noise word in type name (VadProcessor) (./app/adapters/voice/selfhosted/vad_processor.py:19)", "file": "./app/adapters/voice/selfhosted/vad_processor.py", "line": "19" }, { "message": "Naming: more than three parameters (_ignore) (./app/adapters/voice/selfhosted/vad_processor.py:50)", "file": "./app/adapters/voice/selfhosted/vad_processor.py", "line": "50" }, { "message": "Naming: more than three parameters (__init__) (./app/api/errors.py:12)", "file": "./app/api/errors.py", "line": "12" }, { "message": "Naming: more than three parameters (_forms) (./app/api/inbox_pages.py:72)", "file": "./app/api/inbox_pages.py", "line": "72" }, { "message": "Naming: more than three parameters () (./app/api/routers/admin/preview.py:24)", "file": "./app/api/routers/admin/preview.py", "line": "24" }, { "message": "Naming: more than three parameters (datetime) (./app/api/routers/admin/preview.py:46)", "file": "./app/api/routers/admin/preview.py", "line": "46" }, { "message": "Naming: more than three parameters (render_settings) (./app/api/routers/admin/settings_routes.py:60)", "file": "./app/api/routers/admin/settings_routes.py", "line": "60" }, { "message": "Naming: more than three parameters (_conversation_page) (./app/api/routers/inbox.py:132)", "file": "./app/api/routers/inbox.py", "line": "132" }, { "message": "Naming: more than three parameters (InboundConversationService) (./app/api/routers/meta_webhooks.py:75)", "file": "./app/api/routers/meta_webhooks.py", "line": "75" }, { "message": "Naming: more than three parameters (_check_signature) (./app/api/routers/twilio_webhooks.py:59)", "file": "./app/api/routers/twilio_webhooks.py", "line": "59" }, { "message": "Naming: more than three parameters (_check_signature) (./app/api/routers/twilio_webhooks.py:105)", "file": "./app/api/routers/twilio_webhooks.py", "line": "105" }, { "message": "Naming: more than three parameters (_serve) (./app/api/routers/voice_media.py:124)", "file": "./app/api/routers/voice_media.py", "line": "124" }, { "message": "Naming: more than three parameters (CallEnd) (./app/api/routers/voice_media.py:150)", "file": "./app/api/routers/voice_media.py", "line": "150" }, { "message": "Naming: more than three parameters (run_media_call) (./app/api/routers/voice_media.py:151)", "file": "./app/api/routers/voice_media.py", "line": "151" }, { "message": "Naming: single-character identifier (s) (./app/api/routers/voice_media.py:158)", "file": "./app/api/routers/voice_media.py", "line": "158" }, { "message": "Naming: more than three parameters (Factories) (./app/core/tenant_factories.py:136)", "file": "./app/core/tenant_factories.py", "line": "136" }, { "message": "Naming: more than three parameters () (./app/core/tenant_loader.py:19)", "file": "./app/core/tenant_loader.py", "line": "19" }, { "message": "Naming: more than three parameters (send_buttons) (./app/domain/ports.py:60)", "file": "./app/domain/ports.py", "line": "60" }, { "message": "Naming: more than three parameters (send_list) (./app/domain/ports.py:62)", "file": "./app/domain/ports.py", "line": "62" }, { "message": "Naming: more than three parameters (record_call) (./app/domain/ports.py:100)", "file": "./app/domain/ports.py", "line": "100" }, { "message": "Naming: more than three parameters (record_activity) (./app/repositories/conversation_store.py:63)", "file": "./app/repositories/conversation_store.py", "line": "63" }, { "message": "Naming: more than three parameters (LoggedMessage) (./app/repositories/conversation_store.py:113)", "file": "./app/repositories/conversation_store.py", "line": "113" }, { "message": "Naming: more than three parameters (record_onboarding) (./app/repositories/conversation_store.py:126)", "file": "./app/repositories/conversation_store.py", "line": "126" }, { "message": "Naming: more than three parameters (record_call) (./app/repositories/voice_usage.py:18)", "file": "./app/repositories/voice_usage.py", "line": "18" }, { "message": "Naming: more than three parameters (_add_seconds) (./app/repositories/voice_usage.py:36)", "file": "./app/repositories/voice_usage.py", "line": "36" }, { "message": "Naming: more than three parameters (record_followup) (./app/repositories/whatsapp_store.py:38)", "file": "./app/repositories/whatsapp_store.py", "line": "38" }, { "message": "Naming: more than three parameters (create_token) (./app/repositories/whatsapp_store.py:71)", "file": "./app/repositories/whatsapp_store.py", "line": "71" }, { "message": "Naming: more than three parameters (get_choice) (./app/repositories/whatsapp_store.py:84)", "file": "./app/repositories/whatsapp_store.py", "line": "84" }, { "message": "Naming: more than three parameters (_set_booked) (./app/repositories/whatsapp_store.py:98)", "file": "./app/repositories/whatsapp_store.py", "line": "98" }, { "message": "Naming: more than three parameters () (./app/services/admin_auth.py:68)", "file": "./app/services/admin_auth.py", "line": "68" }, { "message": "Naming: more than three parameters (_book) (./app/services/booking_tools.py:141)", "file": "./app/services/booking_tools.py", "line": "141" }, { "message": "Naming: more than three parameters (__init__) (./app/services/end_of_call.py:29)", "file": "./app/services/end_of_call.py", "line": "29" }, { "message": "Naming: more than three parameters (record_first_response) (./app/services/first_response.py:43)", "file": "./app/services/first_response.py", "line": "43" }, { "message": "Naming: more than three parameters (report_first_response) (./app/services/first_response.py:49)", "file": "./app/services/first_response.py", "line": "49" }, { "message": "Naming: more than three parameters (_quota_exhausted) (./app/services/followup.py:63)", "file": "./app/services/followup.py", "line": "63" }, { "message": "Naming: more than three parameters (notify_owner_text) (./app/services/followup.py:70)", "file": "./app/services/followup.py", "line": "70" }, { "message": "Naming: more than three parameters (send_template) (./app/services/followup.py:81)", "file": "./app/services/followup.py", "line": "81" }, { "message": "Naming: more than three parameters (record_followup) (./app/services/followup.py:83)", "file": "./app/services/followup.py", "line": "83" }, { "message": "Naming: more than three parameters (reply) (./app/services/inbox.py:62)", "file": "./app/services/inbox.py", "line": "62" }, { "message": "Naming: more than three parameters (_payload) (./app/services/media_call.py:79)", "file": "./app/services/media_call.py", "line": "79" }, { "message": "Naming: more than three parameters (notify_owner_text) (./app/services/outbound.py:23)", "file": "./app/services/outbound.py", "line": "23" }, { "message": "Naming: more than three parameters (should_connect) (./app/services/selfhosted_inbound.py:27)", "file": "./app/services/selfhosted_inbound.py", "line": "27" }, { "message": "Naming: more than three parameters (handle) (./app/services/selfhosted_inbound.py:31)", "file": "./app/services/selfhosted_inbound.py", "line": "31" }, { "message": "Naming: more than three parameters (_row) (./app/services/slot_offer.py:65)", "file": "./app/services/slot_offer.py", "line": "65" }, { "message": "Naming: more than three parameters (create_token) (./app/services/slot_offer.py:67)", "file": "./app/services/slot_offer.py", "line": "67" }, { "message": "Naming: more than three parameters (select) (./app/services/whatsapp_booking.py:79)", "file": "./app/services/whatsapp_booking.py", "line": "79" }, { "message": "Naming: more than three parameters (decline) (./app/services/whatsapp_booking.py:90)", "file": "./app/services/whatsapp_booking.py", "line": "90" }, { "message": "Naming: more than three parameters (notify_owner_text) (./app/services/whatsapp_booking.py:122)", "file": "./app/services/whatsapp_booking.py", "line": "122" }, { "message": "Naming: more than three parameters (_route) (./app/services/whatsapp_conversation.py:101)", "file": "./app/services/whatsapp_conversation.py", "line": "101" }, { "message": "Naming: more than three parameters (notify_owner_text) (./app/services/whatsapp_conversation.py:135)", "file": "./app/services/whatsapp_conversation.py", "line": "135" }]
}


## Evidence: scenario-to-behavior spot check

command: manual read of the randomly picked scenarios AC-014-01, AC-014-18 against their tests (2 of 18; AC-014-13/14/15/16/17 and AC-014-01..10 also read in full)
exit: 0
at: 2026-11-28T14:39:59Z

Random pick: `grep -h '^## AC-' specs/014-booksy-booking-link/20-acceptance/*.md | sed 's/^## //' | shuf -n 2` → AC-014-01, AC-014-18.
- AC-014-01 (Given a valid tenant mapping with booking_url=https://example.com/book/acme, When TenantConfig validates, Then success and config.booking_url is that value) → `tests/acceptance/test_s014_booking_url_config.py::test_ac_014_01_a_valid_https_booking_url_loads` calls `TenantConfig.model_validate(valid(booking_url=BOOKING_URL))` (an exception would fail the test) and asserts `config.booking_url == BOOKING_URL`. Exact match: it asserts the resolved value, not merely "no raise". OK.
- AC-014-18 (Given a whatsapp_followup tenant with booking_url set and plan.whatsapp_followups_per_month already used this month, When a missed call is handled, Then no message is sent, the calendar provider receives no call, and the outcome is QUOTA_EXHAUSTED) → `tests/acceptance/test_s014_missed_call_followup_link.py::test_ac_014_18_the_monthly_quota_still_applies` seeds 30 sent follow-ups against plan `es_whatsapp_30` (30/month), then asserts `wa.messaging.messages == []`, `wa.calendar.listed == []`, `wa.calendar.booked == []`, and `outcome is FollowUpOutcome.QUOTA_EXHAUSTED`. Every Then clause is asserted literally; the quota is exercised, not bypassed by the link. OK.
- Additional read (acceptance and unit/property): AC-014-14 asserts exactly one text containing the URL, `listed == []`, `booked == []`, zero `SlotTokenRow`, state IDLE; AC-014-15 asserts no slot list, no token, no owner SMS; AC-014-16/17 assert one template, URL among its parameter values, `buttons == ()`, no calendar call, SENT; unit tests cover the failed-send, decline, unknown-token, no-template and idempotency paths; property tests assert the link-only offer and the single template parameter across generated https URLs. No false-green assertion found.

## Evidence: unaccounted behavior

command: git diff HEAD --stat; git status --porcelain
exit: 0
at: 2026-11-28T14:39:33Z

 6 files changed, 66 insertions(+), 12 deletions(-)  + 7 untracked spec-014 test files + specs/014-booksy-booking-link/
Every hunk classifies to a task (or to the Refactorer's behaviour-preserving split):
- app/core/tenant_config.py — `booking_url: str | None = None` + `_booking_url_is_absolute_https` field validator (Task 1). Refactorer: `_routing_problems` narrowed and `_price_problems` extracted, `_whatsapp_problems` yields from both — same conditions, same messages, same order; verified against the HEAD body line by line.
- app/domain/message_catalog.py — `Messages.booking_link` + SPANISH/ENGLISH values (Task 2); no other catalogue value changed.
- app/services/followup.py — `_template_args(config)` returns `({"booking_url": url}, [])` when set, else the business/see_slots button pair (Task 4); `handle` eligibility/E.164/idempotency/quota path untouched.
- app/services/slot_offer.py — link gate at the top of `offer`: format catalog message, `send_text`, return `NO_SLOTS` before `_free_slots`/token/list (Task 3). All four `offer` call sites in `whatsapp_booking.py`/`whatsapp_inbound.py` inherit it; `_after` maps any non-IN_PROGRESS outcome to IDLE.
- config/tenants/example.yml — documented optional key + no-credentials note (Task 1) and the re-approved link-template note (Task 4).
- tests/support/whatsapp.py — additive test fixture: `FakeCalendar.listed`, `WaRig.session`, keyword construction in `build_rig` (spec 014 assertions; no production code).
No production hunk traces to no task. No existing acceptance/unit/property test file was modified
(`git diff HEAD --stat -- tests/acceptance tests/unit tests/property` is empty).

## Raw log: full test suite

command: uv run pytest
exit: 0
at: 2026-11-28T14:31:53Z

........................................................................ [  6%]
........................................................................ [ 13%]
........................................................................ [ 20%]
........................................................................ [ 26%]
........................................................................ [ 33%]
........................................................................ [ 40%]
........................................................................ [ 46%]
........................................................................ [ 53%]
........................................................................ [ 60%]
........................................................................ [ 66%]
........................................................................ [ 73%]
........................................................................ [ 80%]
........................................................................ [ 86%]
.......................................s................................ [ 93%]
.....................................................................    [100%]
1076 passed, 1 skipped, 28 deselected in 401.99s (0:06:41)

## Telemetry record

record-gate-run.sh appended on 2026-11-28T14:40:12Z:
{"specSlug":"014-booksy-booking-link","gatesFailed":[],"warnings":3,"durationSec":495,"outcome":"pass","loopCount":0,"phase1Retries":0,"phase2Retries":0,"runId":"0f8c9f6b-ab5e-4552-b99e-ebc17f1ac3bc"}

## Post-PR CI check — round 1 (phase 2)

Round: 1, phase 2 (`SPEC_LOOP_COUNT=0`, `SPEC_PHASE1_RETRIES=0`, `SPEC_PHASE2_RETRIES=0`).
PR: https://github.com/RexiAI/recepcionista-ai/pull/27 (draft), branch `spec/014-booksy-booking-link`,
head `77457bc61d64285a7c5e0146ed863ee225b8bc53`. Checks polled to terminal
(`gh pr checks --watch --interval 30`, exit 0) before this query.

command: gh pr checks 27 --repo RexiAI/recepcionista-ai --json name,state,bucket,workflow,link
exit: 0
at: 2026-11-28T14:52:25Z

```json
[{"bucket":"skipping","link":"https://github.com/RexiAI/recepcionista-ai/actions/runs/46156154300/job/141015118799","name":"Build & Release","state":"SKIPPED","workflow":"CI"},{"bucket":"skipping","link":"https://github.com/RexiAI/recepcionista-ai/actions/runs/46156154300/job/141015118262","name":"Docker Build & Push","state":"SKIPPED","workflow":"CI"},{"bucket":"pass","link":"https://github.com/RexiAI/recepcionista-ai/actions/runs/46156154300/job/141014983764","name":"Integration Tests","state":"SUCCESS","workflow":"CI"},{"bucket":"pass","link":"https://github.com/RexiAI/recepcionista-ai/actions/runs/46156154300/job/141014881796","name":"Contract Tests","state":"SUCCESS","workflow":"CI"},{"bucket":"skipping","link":"https://github.com/RexiAI/recepcionista-ai/actions/runs/46156154298/job/141013549549","name":"Deploy with Kamal","state":"SKIPPED","workflow":"Deploy"},{"bucket":"pass","link":"https://github.com/RexiAI/recepcionista-ai/actions/runs/46156154298/job/141013307943","name":"Build image","state":"SUCCESS","workflow":"Deploy"},{"bucket":"pass","link":"https://github.com/RexiAI/recepcionista-ai/actions/runs/46156154300/job/141013214803","name":"Unit Tests","state":"SUCCESS","workflow":"CI"},{"bucket":"pass","link":"https://github.com/RexiAI/recepcionista-ai/actions/runs/46156154300/job/141013214537","name":"Lint & Format","state":"SUCCESS","workflow":"CI"},{"bucket":"pass","link":"https://github.com/RexiAI/recepcionista-ai/actions/runs/46156154300/job/141013214795","name":"Typecheck","state":"SUCCESS","workflow":"CI"},{"bucket":"pass","link":"https://github.com/RexiAI/recepcionista-ai/actions/runs/46156154300/job/141013214703","name":"Security Scan","state":"SUCCESS","workflow":"CI"},{"bucket":"pass","link":"https://github.com/RexiAI/recepcionista-ai/actions/runs/46156154578/job/141013149092","name":"security / CodeQL SAST","state":"SUCCESS","workflow":"Security scans"},{"bucket":"pass","link":"https://github.com/RexiAI/recepcionista-ai/actions/runs/46156154578/job/141013148219","name":"security / Trivy Filesystem Scan","state":"SUCCESS","workflow":"Security scans"}]
```

### Per-check result

| Check | Workflow | State | Bucket | Result |
|---|---|---|---|---|
| Unit Tests | CI | SUCCESS | pass | PASS (6m21s) |
| Integration Tests | CI | SUCCESS | pass | PASS (28s) |
| Contract Tests | CI | SUCCESS | pass | PASS (20s) |
| Lint & Format | CI | SUCCESS | pass | PASS (11s) |
| Typecheck | CI | SUCCESS | pass | PASS (30s) |
| Security Scan | CI | SUCCESS | pass | PASS (13s) |
| security / CodeQL SAST | Security scans | SUCCESS | pass | PASS (52s) |
| security / Trivy Filesystem Scan | Security scans | SUCCESS | pass | PASS (13s) |
| Build image | Deploy | SUCCESS | pass | PASS (53s) |
| Build & Release | CI | SKIPPED | skipping | skipped (main-only lane) |
| Docker Build & Push | CI | SKIPPED | skipping | skipped (main-only lane) |
| Deploy with Kamal | Deploy | SKIPPED | skipping | skipped (deploy guard, no secrets) |

8 pass, 0 fail, 4 skipping, 0 pending — every check terminal on head `77457bc`.

### Failing checks

None. `gh api repos/RexiAI/recepcionista-ai/commits/77457bc61d64285a7c5e0146ed863ee225b8bc53/check-runs`
(2026-11-28T14:52:04Z) returns 12 check runs, all `status: "completed"`, with
`conclusion` ∈ {`success` × 9, `skipped` × 3} and zero `conclusion == "failure"`.
Workflow-level (`gh run list --branch spec/014-booksy-booking-link`, 2026-11-28T14:52:04Z):
CI `success` (46156154300), Deploy `success` (46156154298), Security scans `success`
(46156154578), all on `77457bc`. Earlier runs on `d6359bc` are `cancelled` — superseded by
the `77457bc` push, not failures that gate this head.

### Pre-merge blocker — not a CI gate failure (recorded, not fixed)

`gh pr view 27 --json mergeable,mergeStateStatus`: `mergeable: CONFLICTING`,
`mergeStateStatus: DIRTY` (2026-11-28T14:52:04Z).

Trial merge (`git merge-tree --write-tree --name-only origin/main HEAD`, merge base
`47f0487`) reports exactly one conflicting path: **`runs.jsonl`** — the append-only gate
ledger, which both branches appended to. No production or test file conflicts.
`origin/main` is `8a284a7` ("feat(voice): barge-in while the LLM is generating (spec 015) (#26)"),
2 commits ahead of the merge base; this branch is 5 commits ahead.

The conflict is ledger-only and resolvable by appending both sides, but resolution requires a
commit and push — the PR Opener's carve-out (stage 5b), never this stage's. Phase-1 evidence in
this file predates main's advance; none of it is invalidated by a `runs.jsonl`-only conflict.

Verdict for this round: **CI PASS** (all checks terminal green on `77457bc`), with the PR
**not mergeable until the `runs.jsonl` conflict is resolved** — flag to the orchestrator so the
rebase is routed to the PR Opener.

## Telemetry record — phase 2 round 1

record-gate-run.sh appended on 2026-11-28T14:52:39Z (exit 0):
{"specSlug":"014-booksy-booking-link","gatesFailed":[],"warnings":0,"durationSec":555,"outcome":"pass","loopCount":0,"phase1Retries":0,"phase2Retries":0,"runId":"fc66e48b-fef9-425c-a9c8-d65fe9cd5b4e"}

---

# Re-verification — attempt 2, phase 1 (scoped: human-approved e2e addition)

Attempt: attempt 2, phase 1 (`SPEC_LOOP_COUNT=0`, `SPEC_PHASE1_RETRIES=0`, `SPEC_PHASE2_RETRIES=0`).
Scope: the two uncommitted paths only — `tests/e2e/test_s014_booking_link.py` (new, untracked)
and `tests/e2e/flow.py` (keyword-only `wrap_calendar` hook, default `None`). Re-run: default
suite + deselection, e2e skip-with-reason, spec 008 e2e callers, `mypy --strict`/`ruff`,
traceability, design-principles, vendor-host literal, spot check, unaccounted diff.
Untouched attempt-1 gates stand: attempt-1 evidence above is unchanged.

## Verdict (attempt 2): PASS

Failing gate IDs: none. Every re-run gate exited 0, no FAIL line, no tooling failure.
Warnings recorded, not stops:

- W1 (test-suite): 1 skipped — `tests/unit/test_s008_repo_hygiene.py:27`, reason
  `missing env var(s): E2E_RECIPIENT_PHONE`. Pre-existing spec 008 env guard (AC-008-08 asserts
  the skip); the file is unmodified by this addition. Identical to attempt-1 W1; the suite exits 0.
- W2 (design-principles): 0 FAIL, 95 WARN (exit 0, `mvp` tier — Python findings are WARN-only per
  ADR 0006 D6). All 95 are pre-existing tree-wide signals; zero mention the two changed files
  (`grep -c "test_s014_booking_link\|tests/e2e/flow.py"` over the JSON → 0). WARN count fell from
  attempt 1's 99 because `origin/main` (spec 015) was merged into the branch at `fa1696c`.

Observation (not a finding): the new e2e test is named for AC-014-14 but asserts that scenario's
real-provider Then clauses (exact one text carrying the configured URL verbatim, no list, no
calendar call); the token/state Then clauses remain asserted by the acceptance test
`tests/acceptance/test_s014_booking_flow_link.py`, not this lane. Stated in the test docstring as
the deliberate real-provider split. No vendor host appears in either changed file: the URL comes
only from `E2E_BOOKING_URL`.

## Evidence: e2e skip without env (attempt 2)

command: uv run pytest -m e2e tests/e2e/test_s014_booking_link.py -rs
exit: 0
at: 2026-11-28T15:41:56Z

s                                                                        [100%]
=========================== short test summary info ============================
SKIPPED [1] tests/e2e/test_s014_booking_link.py:100: missing env var(s): E2E_BOOKING_URL, E2E_MESSAGING_FOLLOWUP_TEMPLATE, E2E_MESSAGING_PHONE_NUMBER_ID, E2E_RECIPIENT_PHONE, RECEPTIONIST_MESSAGING_ACCESS_TOKEN, RECEPTIONIST_MESSAGING_APP_SECRET, RECEPTIONIST_TELEPHONY_AUTH_TOKEN
1 skipped in 0.22s

## Evidence: spec 008 e2e callers unaffected (attempt 2)

command: uv run pytest -m e2e tests/e2e/test_s008_flows.py -rs; uv run pytest -m e2e tests/e2e/ --collect-only -q
exit: 0
at: 2026-11-28T15:42:01Z

ssssssssss                                                               [100%]
=========================== short test summary info ============================
SKIPPED [1] tests/e2e/test_s008_flows.py:69: missing env var(s): E2E_MESSAGING_FOLLOWUP_TEMPLATE, E2E_MESSAGING_PHONE_NUMBER_ID, E2E_RECIPIENT_PHONE, RECEPTIONIST_MESSAGING_ACCESS_TOKEN, RECEPTIONIST_MESSAGING_APP_SECRET, RECEPTIONIST_TELEPHONY_AUTH_TOKEN
SKIPPED [1] tests/e2e/test_s008_flows.py:74: missing env var(s): E2E_MESSAGING_FOLLOWUP_TEMPLATE, E2E_MESSAGING_PHONE_NUMBER_ID, E2E_RECIPIENT_PHONE, RECEPTIONIST_MESSAGING_ACCESS_TOKEN, RECEPTIONIST_MESSAGING_APP_SECRET, RECEPTIONIST_TELEPHONY_AUTH_TOKEN
SKIPPED [1] tests/e2e/test_s008_flows.py:80: missing env var(s): E2E_MESSAGING_FOLLOWUP_TEMPLATE, E2E_MESSAGING_PHONE_NUMBER_ID, E2E_RECIPIENT_PHONE, RECEPTIONIST_MESSAGING_ACCESS_TOKEN, RECEPTIONIST_MESSAGING_APP_SECRET, RECEPTIONIST_TELEPHONY_AUTH_TOKEN
SKIPPED [1] tests/e2e/test_s008_flows.py:89: missing env var(s): E2E_MESSAGING_FOLLOWUP_TEMPLATE, E2E_MESSAGING_PHONE_NUMBER_ID, E2E_RECIPIENT_PHONE, RECEPTIONIST_MESSAGING_ACCESS_TOKEN, RECEPTIONIST_MESSAGING_APP_SECRET, RECEPTIONIST_TELEPHONY_AUTH_TOKEN
SKIPPED [1] tests/e2e/test_s008_flows.py:100: missing env var(s): E2E_MESSAGING_FOLLOWUP_TEMPLATE, E2E_MESSAGING_PHONE_NUMBER_ID, E2E_RECIPIENT_PHONE, RECEPTIONIST_MESSAGING_ACCESS_TOKEN, RECEPTIONIST_MESSAGING_APP_SECRET, RECEPTIONIST_TELEPHONY_AUTH_TOKEN
SKIPPED [1] tests/e2e/support.py:73: missing env var(s): E2E_MESSAGING_FOLLOWUP_TEMPLATE, E2E_MESSAGING_PHONE_NUMBER_ID, E2E_RECIPIENT_PHONE, RECEPTIONIST_MESSAGING_ACCESS_TOKEN, RECEPTIONIST_MESSAGING_APP_SECRET, RECEPTIONIST_TELEPHONY_AUTH_TOKEN
SKIPPED [1] tests/e2e/test_s008_flows.py:114: missing env var(s): E2E_MESSAGING_FOLLOWUP_TEMPLATE, E2E_MESSAGING_PHONE_NUMBER_ID, E2E_RECIPIENT_PHONE, RECEPTIONIST_MESSAGING_ACCESS_TOKEN, RECEPTIONIST_MESSAGING_APP_SECRET, RECEPTIONIST_TELEPHONY_AUTH_TOKEN
SKIPPED [1] tests/e2e/test_s008_flows.py:119: missing env var(s): E2E_MESSAGING_FOLLOWUP_TEMPLATE, E2E_MESSAGING_PHONE_NUMBER_ID, E2E_RECIPIENT_PHONE, RECEPTIONIST_MESSAGING_ACCESS_TOKEN, RECEPTIONIST_MESSAGING_APP_SECRET, RECEPTIONIST_TELEPHONY_AUTH_TOKEN
SKIPPED [1] tests/e2e/test_s008_flows.py:127: missing env var(s): E2E_MESSAGING_FOLLOWUP_TEMPLATE, E2E_MESSAGING_PHONE_NUMBER_ID, E2E_RECIPIENT_PHONE, RECEPTIONIST_MESSAGING_ACCESS_TOKEN, RECEPTIONIST_MESSAGING_APP_SECRET, RECEPTIONIST_TELEPHONY_AUTH_TOKEN
SKIPPED [1] tests/e2e/test_s008_flows.py:133: missing env var(s): E2E_MESSAGING_FOLLOWUP_TEMPLATE, E2E_MESSAGING_PHONE_NUMBER_ID, E2E_RECIPIENT_PHONE, RECEPTIONIST_MESSAGING_ACCESS_TOKEN, RECEPTIONIST_MESSAGING_APP_SECRET, RECEPTIONIST_TELEPHONY_AUTH_TOKEN
10 skipped in 0.15s
tests/e2e/test_s008_admin.py: 3
tests/e2e/test_s008_calendar.py: 5
tests/e2e/test_s008_flows.py: 10
tests/e2e/test_s008_harness.py: 2
tests/e2e/test_s008_voice.py: 3
tests/e2e/test_s011_real_providers.py: 5
tests/e2e/test_s014_booking_link.py: 1

All e2e modules import and collect (29 tests). `flow_app` gained only a keyword-only parameter
with default `None`, so the two `test_s008_flows.py` callers (`flow_app(tmp_path, data, run_id)`)
are source-compatible; they skip on credentials, not on a signature error. Registry construction
is unchanged when `wrap_calendar is None` (`replace(tenant, messaging=gateway)`).

## Evidence: full test suite (attempt 2)

command: .standards/scripts/agent-test-summary.sh --run /tmp/pipeline/014-booksy-booking-link-verifier-test-suite-r2.log -- uv run pytest
exit: 0
at: 2026-11-28T15:42:56Z
Test-run hash: b5e2c55af0323c0c6815d84a7aa2d13dba8e5a28c6ac34fa1224ebe8e977f00f
(pre-run hash captured 2026-11-28T15:42:53Z: b5e2c55af0323c0c6815d84a7aa2d13dba8e5a28c6ac34fa1224ebe8e977f00f — identical; no worktree change during the run)

SUMMARY: mode=run exit=0 signal=0 log_lines=17 log=/tmp/pipeline/014-booksy-booking-link-verifier-test-suite-r2.log
1102 passed, 1 skipped, 29 deselected in 575.70s (0:09:35)
Deselected 29 = the pyproject `-m 'not e2e'` exclusion (28 before this addition, 29 now); the new
test is deselected by default, never collected. `--strict-markers` is active, so no typo'd marker
could hide it.
The single skip was identified with `uv run pytest -q -rs tests/unit/test_s008_repo_hygiene.py`
(2026-11-28T15:52:45Z, exit 0): `SKIPPED [1] tests/unit/test_s008_repo_hygiene.py:27: missing env
var(s): E2E_RECIPIENT_PHONE` — the pre-existing spec 008 guard (W1).
full log: §Raw log: full test suite (attempt 2)

Supporting static gates (same check, real runs, 2026-11-28T15:42:09Z):
- `uv run mypy --strict app tests` → exit 0, "Success: no issues found in 322 source files"
- `uv run ruff check .` → exit 0, "All checks passed!"
- `uv run ruff check tests/e2e/flow.py tests/e2e/test_s014_booking_link.py` → exit 0, "All checks passed!"

## Evidence: complexity gate (attempt 2)

command: uv run ruff check --select C901 app tests; uv run ruff check tests/e2e/flow.py tests/e2e/test_s014_booking_link.py
exit: 0
at: 2026-11-28T15:42:09Z

All checks passed!
All checks passed!
(pyproject: `[tool.ruff.lint] select` includes "C90"; `[tool.ruff.lint.mccabe] max-complexity = 6`.)

## Evidence: scenario traceability (attempt 2)

command: .standards/scripts/check-scenario-traceability.sh --spec 014-booksy-booking-link --json
exit: 0
at: 2026-11-28T15:42:12Z

{
  "checks": [1, 2],
  "passes": ["AC-014-01 — traced to a test", "AC-014-02 — traced to a test", "AC-014-03 — traced to a test", "AC-014-04 — traced to a test", "AC-014-05 — traced to a test", "AC-014-06 — traced to a test", "AC-014-07 — traced to a test", "AC-014-08 — traced to a test", "AC-014-09 — traced to a test", "AC-014-10 — traced to a test", "AC-014-11 — traced to a test", "AC-014-12 — traced to a test", "AC-014-13 — traced to a test", "AC-014-14 — traced to a test", "AC-014-15 — traced to a test", "AC-014-16 — traced to a test", "AC-014-17 — traced to a test", "AC-014-18 — traced to a test"],
  "fails": []
}

Delta: none — all 18 scenarios still traced, including AC-014-14, which the new e2e test also
names (`test_s014_ac_014_14_sandbox_cita_replies_with_the_link_and_skips_the_calendar`).

## Evidence: design-principles gate (attempt 2)

command: .standards/scripts/check-code-principles.sh --json
exit: 0
at: 2026-11-28T15:42:15Z

{
  "tier": "mvp",
  "gates": ["complexity", "dry", "yagni", "solid", "component-per-file", "property-tests", "comments", "naming", "null-discipline"],
  "fails": [],
  "warns": [{ "message": "Cyclomatic complexity >6 (python): ./app/services/whatsapp_booking.py:50:59:_price_line:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/services/whatsapp_booking.py", "line": "50" }, { "message": "Cyclomatic complexity >6 (python): ./app/services/booking_tools.py:107:121:_find_slots:CC=8 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/services/booking_tools.py", "line": "107" }, { "message": "Cyclomatic complexity >6 (python): ./app/adapters/voice/selfhosted/llm.py:104:118:build:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/adapters/voice/selfhosted/llm.py", "line": "104" }, { "message": "Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:25:37:_reply:CC=12 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/adapters/messaging/meta_inbound.py", "line": "25" }, { "message": "Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:37:44:_profile_name:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/adapters/messaging/meta_inbound.py", "line": "37" }, { "message": "Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:69:82:inbound_events:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/adapters/messaging/meta_inbound.py", "line": "69" }, { "message": "Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:50): to: str, /template_name: str, /params: Mapping[str, str], /self,", "file": "./app/adapters/messaging/in_memory.py", "line": "50" }, { "message": "Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:51): template_name: str, /params: Mapping[str, str], /buttons: Sequence[Button] = (), /to: str,", "file": "./app/adapters/messaging/in_memory.py", "line": "51" }, { "message": "Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:49): self, /to: str, /template_name: str, /def send_template(", "file": "./app/adapters/messaging/in_memory.py", "line": "49" }, { "message": "Possible duplication (3x identical 4-line block, first at ./app/adapters/calendar/calcom.py:59): if isinstance(sent, Err): /return sent /try: /)", "file": "./app/adapters/calendar/calcom.py", "line": "59" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:12): validate_rows, /) /from app.domain.ports import MessagingResult /validate_buttons,", "file": "./app/adapters/messaging/in_memory.py", "line": "12" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/api/routers/inbox.py:119): tenant = _tenant(container, token) /conv = _handed_off(store, tenant, digits) /form = await _form(request) /) -> Response:", "file": "./app/api/routers/inbox.py", "line": "119" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/adapters/voice/selfhosted/output_tap.py:19): super().__init__() /self._session = session /self._flow = flow /def __init__(self, session: CallSession, flow: CallFlow) -> None:", "file": "./app/adapters/voice/selfhosted/output_tap.py", "line": "19" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/api/routers/inbox.py:116): store: ConversationStoreDep, /lang: LangQuery = None, /) -> Response: /container: ContainerDep,", "file": "./app/api/routers/inbox.py", "line": "116" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/api/routers/inbox.py:114): request: Request, /container: ContainerDep, /store: ConversationStoreDep, /digits: str,", "file": "./app/api/routers/inbox.py", "line": "114" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/api/routers/meta_webhooks.py:55): raise ApiError(400, \"INVALID_PAYLOAD\", \"body is not valid JSON\") from None /if not isinstance(payload, dict): /raise ApiError(400, \"INVALID_PAYLOAD\", \"body must be a JSON object\") /except ValueError:", "file": "./app/api/routers/meta_webhooks.py", "line": "55" }, { "message": "SRP: possible god file (python) — ./app/core/tenant_config.py: 322 lines, 20 methods (split by responsibility)", "file": "./app/core/tenant_config.py", "line": "" }, { "message": "SRP: possible god file (python) — ./app/core/tenant_factories.py: 145 lines, 18 methods (split by responsibility)", "file": "./app/core/tenant_factories.py", "line": "" }, { "message": "SRP: possible god file (python) — ./app/domain/ports.py: 102 lines, 16 methods (split by responsibility)", "file": "./app/domain/ports.py", "line": "" }, { "message": "LSP: 5 isinstance checks in one file (python) — ./app/services/booking_tools.py (suggests broken substitutability or type dispatch)", "file": "./app/services/booking_tools.py", "line": "" }, { "message": "LSP: 3 isinstance checks in one file (python) — ./app/services/booking_service.py (suggests broken substitutability or type dispatch)", "file": "./app/services/booking_service.py", "line": "" }, { "message": "LSP: 7 isinstance checks in one file (python) — ./app/adapters/voice/selfhosted/processors.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "" }, { "message": "LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/staff_calendar.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "" }, { "message": "LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/http_client.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/calendar/http_client.py", "line": "" }, { "message": "LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/calendly.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/calendar/calendly.py", "line": "" }, { "message": "Comments: comment restates the following line (./session-start-check.sh:25)", "file": "./session-start-check.sh", "line": "25" }, { "message": "Comments: comment restates the following line (./session-start-check.sh:43)", "file": "./session-start-check.sh", "line": "43" }, { "message": "Comments: comment restates the following line (./session-end-check.sh:14)", "file": "./session-end-check.sh", "line": "14" }, { "message": "Comments: comment restates the following line (./session-end-check.sh:38)", "file": "./session-end-check.sh", "line": "38" }, { "message": "Comments: commented-out code (./scripts/backup-sqlite.sh:6)", "file": "./scripts/backup-sqlite.sh", "line": "6" }, { "message": "Naming: more than three parameters (_send) (./app/adapters/calendar/calcom.py:33)", "file": "./app/adapters/calendar/calcom.py", "line": "33" }, { "message": "Naming: more than three parameters (_attempt) (./app/adapters/calendar/http_client.py:83)", "file": "./app/adapters/calendar/http_client.py", "line": "83" }, { "message": "Naming: more than three parameters (__init__) (./app/adapters/calendar/staff_calendar.py:48)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "48" }, { "message": "Naming: more than three parameters (_fetch_slots) (./app/adapters/calendar/staff_calendar.py:66)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "66" }, { "message": "Naming: more than three parameters (request) (./app/adapters/calendar/staff_calendar.py:108)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "108" }, { "message": "Naming: more than three parameters (send_buttons) (./app/adapters/messaging/in_memory.py:41)", "file": "./app/adapters/messaging/in_memory.py", "line": "41" }, { "message": "Naming: more than three parameters (send_list) (./app/adapters/messaging/in_memory.py:46)", "file": "./app/adapters/messaging/in_memory.py", "line": "46" }, { "message": "Naming: more than three parameters (send_buttons) (./app/adapters/messaging/meta_cloud.py:68)", "file": "./app/adapters/messaging/meta_cloud.py", "line": "68" }, { "message": "Naming: more than three parameters (send_list) (./app/adapters/messaging/meta_cloud.py:75)", "file": "./app/adapters/messaging/meta_cloud.py", "line": "75" }, { "message": "Naming: more than three parameters (_post) (./app/adapters/messaging/meta_cloud.py:108)", "file": "./app/adapters/messaging/meta_cloud.py", "line": "108" }, { "message": "Naming: more than three parameters (__init__) (./app/adapters/voice/selfhosted/llm.py:28)", "file": "./app/adapters/voice/selfhosted/llm.py", "line": "28" }, { "message": "Naming: more than three parameters () (./app/adapters/voice/selfhosted/llm.py:68)", "file": "./app/adapters/voice/selfhosted/llm.py", "line": "68" }, { "message": "Naming: more than three parameters (CallSession) (./app/adapters/voice/selfhosted/media_pipeline.py:96)", "file": "./app/adapters/voice/selfhosted/media_pipeline.py", "line": "96" }, { "message": "Naming: noise word in type name (CallProcessor) (./app/adapters/voice/selfhosted/processors.py:52)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "52" }, { "message": "Naming: more than three parameters (_speak) (./app/adapters/voice/selfhosted/processors.py:203)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "203" }, { "message": "Naming: noise word in type name (VadProcessor) (./app/adapters/voice/selfhosted/vad_processor.py:19)", "file": "./app/adapters/voice/selfhosted/vad_processor.py", "line": "19" }, { "message": "Naming: more than three parameters (_ignore) (./app/adapters/voice/selfhosted/vad_processor.py:50)", "file": "./app/adapters/voice/selfhosted/vad_processor.py", "line": "50" }, { "message": "Naming: more than three parameters (__init__) (./app/api/errors.py:12)", "file": "./app/api/errors.py", "line": "12" }, { "message": "Naming: more than three parameters (_forms) (./app/api/inbox_pages.py:72)", "file": "./app/api/inbox_pages.py", "line": "72" }, { "message": "Naming: more than three parameters () (./app/api/routers/admin/preview.py:24)", "file": "./app/api/routers/admin/preview.py", "line": "24" }, { "message": "Naming: more than three parameters (datetime) (./app/api/routers/admin/preview.py:46)", "file": "./app/api/routers/admin/preview.py", "line": "46" }, { "message": "Naming: more than three parameters (render_settings) (./app/api/routers/admin/settings_routes.py:60)", "file": "./app/api/routers/admin/settings_routes.py", "line": "60" }, { "message": "Naming: more than three parameters (_conversation_page) (./app/api/routers/inbox.py:132)", "file": "./app/api/routers/inbox.py", "line": "132" }, { "message": "Naming: more than three parameters (InboundConversationService) (./app/api/routers/meta_webhooks.py:75)", "file": "./app/api/routers/meta_webhooks.py", "line": "75" }, { "message": "Naming: more than three parameters (_check_signature) (./app/api/routers/twilio_webhooks.py:59)", "file": "./app/api/routers/twilio_webhooks.py", "line": "59" }, { "message": "Naming: more than three parameters (_check_signature) (./app/api/routers/twilio_webhooks.py:105)", "file": "./app/api/routers/twilio_webhooks.py", "line": "105" }, { "message": "Naming: more than three parameters (_serve) (./app/api/routers/voice_media.py:124)", "file": "./app/api/routers/voice_media.py", "line": "124" }, { "message": "Naming: more than three parameters (CallEnd) (./app/api/routers/voice_media.py:150)", "file": "./app/api/routers/voice_media.py", "line": "150" }, { "message": "Naming: more than three parameters (run_media_call) (./app/api/routers/voice_media.py:151)", "file": "./app/api/routers/voice_media.py", "line": "151" }, { "message": "Naming: single-character identifier (s) (./app/api/routers/voice_media.py:158)", "file": "./app/api/routers/voice_media.py", "line": "158" }, { "message": "Naming: more than three parameters (Factories) (./app/core/tenant_factories.py:136)", "file": "./app/core/tenant_factories.py", "line": "136" }, { "message": "Naming: more than three parameters () (./app/core/tenant_loader.py:19)", "file": "./app/core/tenant_loader.py", "line": "19" }, { "message": "Naming: more than three parameters (send_buttons) (./app/domain/ports.py:60)", "file": "./app/domain/ports.py", "line": "60" }, { "message": "Naming: more than three parameters (send_list) (./app/domain/ports.py:62)", "file": "./app/domain/ports.py", "line": "62" }, { "message": "Naming: more than three parameters (record_call) (./app/domain/ports.py:100)", "file": "./app/domain/ports.py", "line": "100" }, { "message": "Naming: more than three parameters (record_activity) (./app/repositories/conversation_store.py:63)", "file": "./app/repositories/conversation_store.py", "line": "63" }, { "message": "Naming: more than three parameters (LoggedMessage) (./app/repositories/conversation_store.py:113)", "file": "./app/repositories/conversation_store.py", "line": "113" }, { "message": "Naming: more than three parameters (record_onboarding) (./app/repositories/conversation_store.py:126)", "file": "./app/repositories/conversation_store.py", "line": "126" }, { "message": "Naming: more than three parameters (record_call) (./app/repositories/voice_usage.py:18)", "file": "./app/repositories/voice_usage.py", "line": "18" }, { "message": "Naming: more than three parameters (_add_seconds) (./app/repositories/voice_usage.py:36)", "file": "./app/repositories/voice_usage.py", "line": "36" }, { "message": "Naming: more than three parameters (record_followup) (./app/repositories/whatsapp_store.py:38)", "file": "./app/repositories/whatsapp_store.py", "line": "38" }, { "message": "Naming: more than three parameters (create_token) (./app/repositories/whatsapp_store.py:71)", "file": "./app/repositories/whatsapp_store.py", "line": "71" }, { "message": "Naming: more than three parameters (get_choice) (./app/repositories/whatsapp_store.py:84)", "file": "./app/repositories/whatsapp_store.py", "line": "84" }, { "message": "Naming: more than three parameters (_set_booked) (./app/repositories/whatsapp_store.py:98)", "file": "./app/repositories/whatsapp_store.py", "line": "98" }, { "message": "Naming: more than three parameters () (./app/services/admin_auth.py:68)", "file": "./app/services/admin_auth.py", "line": "68" }, { "message": "Naming: more than three parameters (_book) (./app/services/booking_tools.py:141)", "file": "./app/services/booking_tools.py", "line": "141" }, { "message": "Naming: more than three parameters (__init__) (./app/services/end_of_call.py:29)", "file": "./app/services/end_of_call.py", "line": "29" }, { "message": "Naming: more than three parameters (record_first_response) (./app/services/first_response.py:43)", "file": "./app/services/first_response.py", "line": "43" }, { "message": "Naming: more than three parameters (report_first_response) (./app/services/first_response.py:49)", "file": "./app/services/first_response.py", "line": "49" }, { "message": "Naming: more than three parameters (_quota_exhausted) (./app/services/followup.py:63)", "file": "./app/services/followup.py", "line": "63" }, { "message": "Naming: more than three parameters (notify_owner_text) (./app/services/followup.py:70)", "file": "./app/services/followup.py", "line": "70" }, { "message": "Naming: more than three parameters (send_template) (./app/services/followup.py:81)", "file": "./app/services/followup.py", "line": "81" }, { "message": "Naming: more than three parameters (record_followup) (./app/services/followup.py:83)", "file": "./app/services/followup.py", "line": "83" }, { "message": "Naming: more than three parameters (reply) (./app/services/inbox.py:62)", "file": "./app/services/inbox.py", "line": "62" }, { "message": "Naming: more than three parameters (_payload) (./app/services/media_call.py:79)", "file": "./app/services/media_call.py", "line": "79" }, { "message": "Naming: more than three parameters (notify_owner_text) (./app/services/outbound.py:23)", "file": "./app/services/outbound.py", "line": "23" }, { "message": "Naming: more than three parameters (should_connect) (./app/services/selfhosted_inbound.py:27)", "file": "./app/services/selfhosted_inbound.py", "line": "27" }, { "message": "Naming: more than three parameters (handle) (./app/services/selfhosted_inbound.py:31)", "file": "./app/services/selfhosted_inbound.py", "line": "31" }, { "message": "Naming: more than three parameters (_row) (./app/services/slot_offer.py:65)", "file": "./app/services/slot_offer.py", "line": "65" }, { "message": "Naming: more than three parameters (create_token) (./app/services/slot_offer.py:67)", "file": "./app/services/slot_offer.py", "line": "67" }, { "message": "Naming: more than three parameters (select) (./app/services/whatsapp_booking.py:79)", "file": "./app/services/whatsapp_booking.py", "line": "79" }, { "message": "Naming: more than three parameters (decline) (./app/services/whatsapp_booking.py:90)", "file": "./app/services/whatsapp_booking.py", "line": "90" }, { "message": "Naming: more than three parameters (notify_owner_text) (./app/services/whatsapp_booking.py:122)", "file": "./app/services/whatsapp_booking.py", "line": "122" }, { "message": "Naming: more than three parameters (_route) (./app/services/whatsapp_conversation.py:101)", "file": "./app/services/whatsapp_conversation.py", "line": "101" }, { "message": "Naming: more than three parameters (notify_owner_text) (./app/services/whatsapp_conversation.py:135)", "file": "./app/services/whatsapp_conversation.py", "line": "135" }]
}


## Evidence: scenario-to-behavior spot check (attempt 2)

command: grep -h '^## AC-' specs/014-booksy-booking-link/20-acceptance/*.md | sed 's/^## //' | shuf -n 2
exit: 0
at: 2026-11-28T15:52:50Z

Random pick: AC-014-08 — booksy is still not a calendar provider; AC-014-02 — An http URL is rejected.
- AC-014-02 (Given booking_url = `http://example.com/book/acme`, When TenantConfig validates, Then
  validation fails and the failing key is `booking_url`) →
  `tests/acceptance/test_s014_booking_url_config.py::test_ac_014_02_an_http_url_is_rejected` asserts
  `"booking_url" in failed_keys(valid(booking_url="http://example.com/book/acme"))`; `failed_keys`
  re-raises nothing, it collects `err["loc"]` from the caught ValidationError, so a non-raising
  config would fail the test with an unbound `caught`. Both Then clauses asserted literally. OK.
- AC-014-08 (Given booking_url set and `calendar.provider` = `booksy`, When TenantConfig validates,
  Then validation fails and the failing key is `calendar.provider`) →
  `test_ac_014_08_booksy_is_still_not_a_calendar_provider` asserts `"calendar.provider" in
  failed_keys(valid(booking_url=BOOKING_URL, calendar={"provider": "booksy"}))`. Exact key, not a
  substring of the message. OK.
- Additional read of the new addition against AC-014-14: the e2e test asserts exactly one accepted
  `text` whose body equals `Reserva tu cita aquí: <E2E_BOOKING_URL>`, `accepted("interactive",
  "list") == []`, and `calendar.calls == []`; the production path it exercises
  (`SlotOfferService.offer` link gate → `send_text` → `FlowOutcome.NO_SLOTS`) is the same path the
  acceptance test covers. The production text is built from `Messages.booking_link`
  (`"Reserva tu cita aquí: {booking_url}"`), so the test's literal template yields the identical
  string. No false-green assertion found.

## Evidence: vendor host literal absent (attempt 2)

command: ! grep -rniE 'booksy|cal\.com|calendly\.com|https://cal' tests/e2e/test_s014_booking_link.py tests/e2e/flow.py
exit: 0
at: 2026-11-28T15:54:19Z

(no output — no match; the new test reads its URL only from `E2E_BOOKING_URL` and names no booking
vendor. The vendor strings that do exist in `app/adapters/calendar/` are pre-existing provider
adapters, outside this diff.)

## Evidence: unaccounted behavior (attempt 2)

command: git diff --stat; git status --porcelain
exit: 0
at: 2026-11-28T15:53:45Z

 tests/e2e/flow.py | 20 ++++++++++++++++----
 1 file changed, 16 insertions(+), 4 deletions(-)
 M tests/e2e/flow.py
?? tests/e2e/test_s014_booking_link.py
Both paths are test-only; no production file changed.
- tests/e2e/flow.py — imports `Callable` and `CalendarGateway`; adds keyword-only
  `wrap_calendar: Callable[[CalendarGateway], CalendarGateway] | None = None`; when supplied,
  `replace(tenant, messaging=gateway, calendar=wrap_calendar(tenant.calendar))`, otherwise the
  original `replace(tenant, messaging=gateway)`. Behaviour with the default is identical to HEAD.
  Traces to the human-approved addition (the e2e lane needs to observe calendar calls without
  swapping the provider).
- tests/e2e/test_s014_booking_link.py — the approved addition itself: the AC-014-14 real-provider
  lane. Traces to AC-014-14 and the test's docstring records why the missed-call follow-up is out
  of scope (its template is not Meta-approved).
Note: neither `10-tasks.md` nor `45-decisions.md` records this addition — the authorization is the
orchestrator's human-approved instruction for this re-verification, and the behaviour it exercises
is already specified by AC-014-14. Flag to the Architect: record the lane in the task/spec trail if
it is to survive the archive.

## Raw log: full test suite (attempt 2)

command: uv run pytest
exit: 0
at: 2026-11-28T15:42:56Z

........................................................................ [  6%]
........................................................................ [ 13%]
........................................................................ [ 19%]
........................................................................ [ 26%]
........................................................................ [ 32%]
........................................................................ [ 39%]
........................................................................ [ 45%]
........................................................................ [ 52%]
........................................................................ [ 58%]
........................................................................ [ 65%]
........................................................................ [ 71%]
........................................................................ [ 78%]
........................................................................ [ 84%]
..........................................................s............. [ 91%]
........................................................................ [ 97%]
.......................                                                  [100%]
1102 passed, 1 skipped, 29 deselected in 575.70s (0:09:35)

## Telemetry record — re-verification attempt 2, phase 1

record-gate-run.sh appended on 2026-11-28T15:54:26Z (exit 0):
{"specSlug":"014-booksy-booking-link","gatesFailed":[],"warnings":2,"durationSec":743,"outcome":"pass","runId":"11eaaa6a-eafb-4f66-ba91-9cdb14a88849","loopCount":0,"phase1Retries":0,"phase2Retries":0}

---

# Post-PR CI check — round 2, phase 2

Round: 2, phase 2 (`SPEC_LOOP_COUNT=0`, `SPEC_PHASE1_RETRIES=0`, `SPEC_PHASE2_RETRIES=0`).
PR: https://github.com/RexiAI/recepcionista-ai/pull/27 (open, not draft), branch
`spec/014-booksy-booking-link`, head `3e3ea945b0b63ce30ab15f57644bc9337e866ef7`.
Round 1's per-check evidence stands unchanged (above); this round re-queries CI on the new head,
which carries the human-approved e2e addition (`2cc82d0`), the `origin/main` merge (`fa1696c`,
spec 015) and the round-1 docs record (`3e3ea94`). Scoped re-check: CI status only — attempt 2
(phase 1) already re-ran the local gates against this content.

Polled to terminal before querying: `gh pr checks 27 --repo RexiAI/recepcionista-ai --watch
--interval 30` started 2026-11-28T15:56:12Z, returned 2026-11-28T16:02:52Z, **exit 0** — every
check reached a terminal state; nothing pending at query time, so no check is reported green from
a `pending` state.

## Evidence: post-PR CI check (round 2)

command: gh pr checks 27 --repo RexiAI/recepcionista-ai --json name,state,bucket,workflow,link
exit: 0
at: 2026-11-28T16:02:54Z

```json
[{"bucket":"skipping","link":"https://github.com/RexiAI/recepcionista-ai/actions/runs/46162389086/job/141034356596","name":"Build & Release","state":"SKIPPED","workflow":"CI"},{"bucket":"skipping","link":"https://github.com/RexiAI/recepcionista-ai/actions/runs/46162389086/job/141034356523","name":"Docker Build & Push","state":"SKIPPED","workflow":"CI"},{"bucket":"pass","link":"https://github.com/RexiAI/recepcionista-ai/actions/runs/46162389086/job/141034225811","name":"Integration Tests","state":"SUCCESS","workflow":"CI"},{"bucket":"pass","link":"https://github.com/RexiAI/recepcionista-ai/actions/runs/46162389086/job/141034129712","name":"Contract Tests","state":"SUCCESS","workflow":"CI"},{"bucket":"skipping","link":"https://github.com/RexiAI/recepcionista-ai/actions/runs/46162389119/job/141032622728","name":"Deploy with Kamal","state":"SKIPPED","workflow":"Deploy"},{"bucket":"pass","link":"https://github.com/RexiAI/recepcionista-ai/actions/runs/46162389086/job/141032365730","name":"Unit Tests","state":"SUCCESS","workflow":"CI"},{"bucket":"pass","link":"https://github.com/RexiAI/recepcionista-ai/actions/runs/46162389119/job/141032365725","name":"Build image","state":"SUCCESS","workflow":"Deploy"},{"bucket":"pass","link":"https://github.com/RexiAI/recepcionista-ai/actions/runs/46162389571/job/141032367374","name":"security / CodeQL SAST","state":"SUCCESS","workflow":"Security scans"},{"bucket":"pass","link":"https://github.com/RexiAI/recepcionista-ai/actions/runs/46162389571/job/141032367173","name":"security / Trivy Filesystem Scan","state":"SUCCESS","workflow":"Security scans"},{"bucket":"pass","link":"https://github.com/RexiAI/recepcionista-ai/actions/runs/46162389086/job/141032365849","name":"Typecheck","state":"SUCCESS","workflow":"CI"},{"bucket":"pass","link":"https://github.com/RexiAI/recepcionista-ai/actions/runs/46162389086/job/141032365535","name":"Lint & Format","state":"SUCCESS","workflow":"CI"},{"bucket":"pass","link":"https://github.com/RexiAI/recepcionista-ai/actions/runs/46162389086/job/141032365794","name":"Security Scan","state":"SUCCESS","workflow":"CI"}]
```

### Per-check result (round 2)

| Check | Workflow | State | Bucket | Result |
|---|---|---|---|---|
| Unit Tests | CI | SUCCESS | pass | PASS (6m31s) |
| Integration Tests | CI | SUCCESS | pass | PASS (27s) |
| Contract Tests | CI | SUCCESS | pass | PASS (18s) |
| Lint & Format | CI | SUCCESS | pass | PASS (11s) |
| Typecheck | CI | SUCCESS | pass | PASS (33s) |
| Security Scan | CI | SUCCESS | pass | PASS (9s) |
| security / CodeQL SAST | Security scans | SUCCESS | pass | PASS (57s) |
| security / Trivy Filesystem Scan | Security scans | SUCCESS | pass | PASS (16s) |
| Build image | Deploy | SUCCESS | pass | PASS (55s) |
| Build & Release | CI | SKIPPED | skipping | skipped (main-only lane) |
| Docker Build & Push | CI | SKIPPED | skipping | skipped (main-only lane) |
| Deploy with Kamal | Deploy | SKIPPED | skipping | skipped (deploy guard, no secrets) |

9 pass, 0 fail, 3 skipping, 0 pending.

### Failing checks (round 2)

None. `gh api repos/RexiAI/recepcionista-ai/commits/3e3ea945b0b63ce30ab15f57644bc9337e866ef7/check-runs`
(2026-11-28T16:02:54Z) returns `total: 12`, every run `status: "completed"`, `conclusion` ∈
{`success` × 9, `skipped` × 3} and **zero `conclusion == "failure"`**:

command: gh api repos/RexiAI/recepcionista-ai/commits/3e3ea945b0b63ce30ab15f57644bc9337e866ef7/check-runs --jq '{total: .total_count, runs: [.check_runs[] | {name, status, conclusion, id}]}'
exit: 0
at: 2026-11-28T16:02:54Z

```json
{"runs":[{"conclusion":"skipped","id":141034356596,"name":"Build & Release","status":"completed"},{"conclusion":"skipped","id":141034356523,"name":"Docker Build & Push","status":"completed"},{"conclusion":"success","id":141034225811,"name":"Integration Tests","status":"completed"},{"conclusion":"success","id":141034129712,"name":"Contract Tests","status":"completed"},{"conclusion":"skipped","id":141032622728,"name":"Deploy with Kamal","status":"completed"},{"conclusion":"success","id":141032367374,"name":"security / CodeQL SAST","status":"completed"},{"conclusion":"success","id":141032367173,"name":"security / Trivy Filesystem Scan","status":"completed"},{"conclusion":"success","id":141032365849,"name":"Typecheck","status":"completed"},{"conclusion":"success","id":141032365794,"name":"Security Scan","status":"completed"},{"conclusion":"success","id":141032365730,"name":"Unit Tests","status":"completed"},{"conclusion":"success","id":141032365725,"name":"Build image","status":"completed"},{"conclusion":"success","id":141032365535,"name":"Lint & Format","status":"completed"}],"total":12}
```

Workflow-level (`gh run list --branch spec/014-booksy-booking-link --limit 15 --json
name,status,conclusion,headSha,databaseId`, 2026-11-28T16:02:59Z): CI `success` (46162389086),
Deploy `success` (46162389119), Security scans `success` (46162389571) — all `headSha`
`3e3ea945b0b63ce30ab15f57644bc9337e866ef7`. The earlier `fa1696c` and `77457bc` runs are `success`;
only the superseded `d6359bc` runs are `cancelled`, and they gate no head in this round.

### Mergeable state (round 2)

command: gh pr view 27 --repo RexiAI/recepcionista-ai --json number,url,state,isDraft,baseRefName,headRefName,headRefOid,mergeable,mergeStateStatus,reviewDecision
exit: 0
at: 2026-11-28T16:03:35Z

```json
{"baseRefName":"main","headRefName":"spec/014-booksy-booking-link","headRefOid":"3e3ea945b0b63ce30ab15f57644bc9337e866ef7","isDraft":false,"mergeStateStatus":"BLOCKED","mergeable":"MERGEABLE","number":27,"reviewDecision":"REVIEW_REQUIRED","state":"OPEN","url":"https://github.com/RexiAI/recepcionista-ai/pull/27"}
```


- `mergeable: MERGEABLE` — **round 1's `runs.jsonl` conflict is resolved**: the merge commit
  `fa1696c` brings `origin/main` in, and `git diff --stat origin/main...HEAD` now lists
  `runs.jsonl | 3 +` as this branch's own append, with no conflicting-path report.
- `mergeStateStatus: BLOCKED` with `reviewDecision: REVIEW_REQUIRED` — the block is the
  **pending human approval**, not CI and not a conflict. `gh api
  repos/RexiAI/recepcionista-ai/rules/branches/main` (2026-11-28T16:03:03Z) returns ruleset
  `28295383` (`pull_request`, `required_approving_review_count: 1`) plus `deletion` and
  `non_fast_forward`; the branch-protection endpoint is `404 Branch not protected`, so the review
  requirement comes from the repository ruleset, and no required-status-check rule sits alongside
  it. The PR is no longer a draft (`isDraft: false`), so it is ready for that review.

Verdict for this round: **CI PASS** — all 12 checks terminal on head `3e3ea94`, 9 pass / 3
skipped / 0 fail / 0 pending, `mergeable: MERGEABLE`. The only open blocker is
`REVIEW_REQUIRED` (human approval under ruleset 28295383), which is outside this stage's authority
and outside the phase-2 budget. No fix round consumed: phase 2 stands at 0/3.

## Telemetry record — phase 2 round 2

record-gate-run.sh appended on 2026-11-28T16:03:53Z (exit 0):

{"specSlug":"014-booksy-booking-link","gatesFailed":[],"warnings":[],"durationSec":470,"outcome":"pass","loopCount":0,"phase1Retries":0,"phase2Retries":0,"runId":"3875bb86-57cb-4c9f-9ed5-b72ace0599ad"}
