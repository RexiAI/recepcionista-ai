# 25-verification — spec 005-admin-page

Verifier attempt 1, phase 1 (full run). Branch spec/005-admin-page, worktree /tmp/opencode/ra-005, mode full.
SPEC_LOOP_COUNT=0 SPEC_PHASE1_RETRIES=0 SPEC_PHASE2_RETRIES=0.

## Verdict: PASS

Failing gate IDs: none.

- traceability: `check-scenario-traceability.sh --json` (default args) exit 0, 64 scenarios traced, 0 fails; manual
  s005-ownership check: 64/64 covered by a `test_s005_ac_NNN_NN` test.
- test-suite 671 passed / 0 skipped / 0 failed; complexity (ruff C90, max 6) clean; design-principles 0 FAIL / 67 WARN
  (exit 0, WARNs flagged); bandit clean; Task 7 merged-file diff exact; valid_csrf change accounted (Task 5).

Correction note: a first traceability invocation passed `specs/005-admin-page` as SPECS_DIR (a usage error by this
Verifier — the script expects the parent `specs` dir), which made check 1 see no headings and check 2 report AC-003-09
as dangling against archive 003 (exit 1). That run and the `fail` telemetry record it produced
(runId c4b64ebe-cdb8-4805-b855-df25e889933a) are superseded by the correct default invocation below; a corrective
`pass` record was appended (ledger is append-only).

Flagged (not stops): spec 005 scenario IDs use task numbers (AC-001..AC-007) rather than the spec number, so they share
namespace with specs 001–007; check 2 resolves `test_s005_ac_003_09` against the in-flight 005 heading. After 005 is
archived, references like AC-003-09 / AC-006-0x / AC-007-0x may resolve ambiguously against other archives —
recommend a follow-up spec (ID namespacing or renumber to AC-005-NN).

## Evidence: scenario traceability

command: .standards/scripts/check-scenario-traceability.sh --json
exit: 0
at: 2026-11-26T22:56:01Z

{"checks": [1, 2], "passes": [64 entries: AC-001-01..09, AC-002-01..16, AC-003-01..09, AC-004-01..09, AC-005-01..13, AC-006-01..04, AC-007-01..04 — traced to a test], "fails": []}

Superseded mis-invocation (kept for audit):

command: .standards/scripts/check-scenario-traceability.sh --json specs/005-admin-page
exit: 1
at: 2026-11-26T22:51:12Z

{"checks": [1, 2], "passes": [], "fails": ["AC-003-09 — referenced in a test but no matching scenario heading exists in  docs/changes/003-*.md for archived spec 003. Stale ID after a rename, or a typo."]}

Mandatory manual check (1) — s005 ownership (guards against 006's test_ac_006_*/test_ac_007_* counting for 005's
AC-006-01..04 / AC-007-01..04):

command: for id in $(grep -h '^## AC-' specs/005-admin-page/20-acceptance/*.md | awk '{print $2}'); do grep -rhoE "def test_s005_<id_underscored>(_|\b)" tests --include=*.py; done
exit: 0
at: 2026-11-26T22:51:30Z

scenarios: 64 — covered by a test_s005_ac_NNN_NN test: 64 — missing: 0
Result: no 005 scenario is covered only by a non-s005 test.

## Evidence: full test suite

command: uv run pytest -q -rs
exit: 0
at: 2026-11-26T22:51:34Z
Test-run hash: 66df1133b42a0cbdea89b0bec61bdb046d1a50355552f6db750dd6f25a23cf19

SUMMARY: mode=run exit=0 signal=0 log_lines=16 log=/tmp/opencode/pipeline/005-admin-page-verifier-suite.log
Progress lines: 671 '.' results, 0 of s/F/E/x (addopts "-q" + "-q" suppresses the totals line). Pre-run hash equals post-run hash.
full log: §Raw log: full test suite

## Evidence: complexity gate

command: uv run ruff check --select C90 app tests
exit: 0
at: 2026-11-26T22:51:35Z

All checks passed!

command: uv run ruff check .
exit: 0
at: 2026-11-26T22:51:35Z

All checks passed!

## Evidence: design-principles gate

command: .standards/scripts/check-code-principles.sh --json
exit: 0
at: 2026-11-26T22:51:37Z

tier: mvp; gates: complexity, dry, yagni, solid, component-per-file, property-tests, comments, naming, null-discipline; fails: 0; warns: 67
WARN: Cyclomatic complexity >6 (python): ./app/services/whatsapp_booking.py:50:59:_price_line:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Cyclomatic complexity >6 (python): ./app/core/tenant_config.py:255:263:_routing_problems:CC=8 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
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
WARN: Possible duplication (2x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:52): params: Mapping[str, str], /buttons: Sequence[Button] = (), /) -> MessagingResult: /template_name: str,
WARN: SRP: possible god file (python) — ./app/core/tenant_config.py: 291 lines, 17 methods (split by responsibility)
WARN: SRP: possible god file (python) — ./app/core/tenant_factories.py: 139 lines, 17 methods (split by responsibility)
WARN: LSP: 3 isinstance checks in one file (python) — ./app/services/booking_service.py (suggests broken substitutability or type dispatch)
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
WARN: Naming: more than three parameters (__init__) (./app/api/errors.py:12)
WARN: Naming: more than three parameters (_forms) (./app/api/inbox_pages.py:72)
WARN: Naming: more than three parameters () (./app/api/routers/admin/preview.py:24)
WARN: Naming: more than three parameters (datetime) (./app/api/routers/admin/preview.py:46)
WARN: Naming: more than three parameters (render_settings) (./app/api/routers/admin/settings_routes.py:60)
WARN: Naming: more than three parameters (_conversation_page) (./app/api/routers/inbox.py:132)
WARN: Naming: more than three parameters (InboundConversationService) (./app/api/routers/meta_webhooks.py:74)
WARN: Naming: more than three parameters (Factories) (./app/core/tenant_factories.py:131)
WARN: Naming: more than three parameters () (./app/core/tenant_loader.py:19)
WARN: Naming: more than three parameters (send_buttons) (./app/domain/ports.py:58)
WARN: Naming: more than three parameters (send_list) (./app/domain/ports.py:60)
WARN: Naming: more than three parameters (record_activity) (./app/repositories/conversation_store.py:63)
WARN: Naming: more than three parameters (LoggedMessage) (./app/repositories/conversation_store.py:113)
WARN: Naming: more than three parameters (record_onboarding) (./app/repositories/conversation_store.py:126)
WARN: Naming: more than three parameters (record_followup) (./app/repositories/whatsapp_store.py:38)
WARN: Naming: more than three parameters (create_token) (./app/repositories/whatsapp_store.py:71)
WARN: Naming: more than three parameters (get_choice) (./app/repositories/whatsapp_store.py:84)
WARN: Naming: more than three parameters (_set_booked) (./app/repositories/whatsapp_store.py:98)
WARN: Naming: more than three parameters () (./app/services/admin_auth.py:68)
WARN: Naming: more than three parameters (__init__) (./app/services/end_of_call.py:29)
WARN: Naming: more than three parameters (_quota_exhausted) (./app/services/followup.py:55)
WARN: Naming: more than three parameters (notify_owner_text) (./app/services/followup.py:62)
WARN: Naming: more than three parameters (record_followup) (./app/services/followup.py:77)
WARN: Naming: more than three parameters (reply) (./app/services/inbox.py:62)
WARN: Naming: more than three parameters (notify_owner_text) (./app/services/outbound.py:23)
WARN: Naming: more than three parameters (_row) (./app/services/slot_offer.py:59)
WARN: Naming: more than three parameters (create_token) (./app/services/slot_offer.py:61)
WARN: Naming: more than three parameters (select) (./app/services/whatsapp_booking.py:79)
WARN: Naming: more than three parameters (decline) (./app/services/whatsapp_booking.py:90)
WARN: Naming: more than three parameters (notify_owner_text) (./app/services/whatsapp_booking.py:122)
WARN: Naming: more than three parameters (_route) (./app/services/whatsapp_conversation.py:101)
WARN: Naming: more than three parameters (notify_owner_text) (./app/services/whatsapp_conversation.py:135)

WARNs recorded and flagged to the Architect (not a stop).

## Evidence: bandit

command: uv run bandit -q -r app/
exit: 0
at: 2026-11-26T22:51:36Z

(no output — no issues)

## Evidence: scenario-to-behavior spot check

command: manual read of 20-acceptance Given/When/Then vs test assertions (AC-003-07, AC-005-04)
exit: 0
at: 2026-11-26T22:55:56Z

- AC-003-07 Logout (Given valid session / When POST logout / Then cookie cleared and GET redirects to login) →
  test_s005_ac_003_07_logout asserts logout 303 and subsequent GET /v1/admin/acme is 303 to LOGIN. Matches; cookie
  clearing is asserted indirectly via the same client jar (no direct Set-Cookie expiry assertion — minor).
- AC-005-04 Invalid custom template (POST display_format="{staff} {hour}" ⇒ 422 INVALID_TEMPLATE, file unchanged) →
  test_s005_ac_005_04 asserts 422, data-code="INVALID_TEMPLATE", and file bytes before == after. Matches.

## Evidence: Task 7 merged-file diff (mandatory check 2)

command: git diff --stat origin/main -- tests config
exit: 0
at: 2026-11-26T22:55:56Z

 config/tenants/default.yml                         |  2 +-
 config/tenants/example.yml                         | 11 +++++--
 tests/acceptance/test_s006_ac_006_slot_offer.py    | 35 +++++++++++++---------
 .../test_s006_ac_007_confirm_and_book.py           |  2 +-
 tests/property/test_tenant_properties.py           |  4 +--
 tests/property/test_whatsapp_properties.py         | 18 +++++++++--
 tests/support/builders.py                          |  2 +-
 tests/support/whatsapp.py                          |  2 +-
 8 files changed, 51 insertions(+), 25 deletions(-)

Result: modified merged files == Task 7 list exactly (8 files). All other tests/ entries are new untracked s005 files
(tests/acceptance/test_s005_*, tests/property/test_s005_admin_properties.py, tests/support/admin.py, tests/unit/admin/*).
test_whatsapp_properties.py adds a helper `_start` alongside the authorized format_slot title change — within the
authorized test function's change.

## Finding: no unaccounted behavior

- valid_csrf (app/services/admin_auth.py:77-79) now encodes both sides and compares bytes with hmac.compare_digest,
  so a non-ASCII token returns False (route raises 403 INVALID_CSRF, settings_routes.py:91-94) instead of TypeError.
  Traces to Task 5 ("CSRF … failures ⇒ 403 before handling"; AC-005-08). Verified directly: valid_csrf(session,'é'*64)
  → False, valid_csrf(session,'ñ') → False. Covered by property tests
  test_s005_csrf_rejects_any_value_other_than_the_issued_token (st.text) and
  test_s005_csrf_rejects_a_single_character_change (Ll/Nd chars, includes non-ASCII) — coverage is Hypothesis-generated,
  not a pinned example. Accounted; flagged: recommend a deterministic non-ASCII example (@example) — not a stop.
- app/main.py _admin_auth: missing RECEPTIONIST_ADMIN_SESSION_SECRET raises at startup only when some tenant has an
  admin block; otherwise a random throwaway secret is used. Task 3 says "Missing secret ⇒ startup error"; admin block is
  optional per Task 1/open questions, so this is a scoped reading of Task 3 — flagged to the Architect for confirmation.
- No other logic found tracing to no task (diff: config.py, tenant_config.py, tenant_loader.py, main.py, slot_offer.py,
  whatsapp_booking.py, pyproject deps argon2-cffi/itsdangerous/ruamel.yaml approved).

## Raw log: full test suite

command: uv run pytest -q -rs
exit: 0
at: 2026-11-26T22:51:34Z

........................................................................ [ 10%]
........................................................................ [ 21%]
........................................................................ [ 32%]
........................................................................ [ 42%]
........................................................................ [ 53%]
........................................................................ [ 64%]
........................................................................ [ 75%]
........................................................................ [ 85%]
........................................................................ [ 96%]
.......................                                                  [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/fastapi/testclient.py:1
  /tmp/opencode/ra-005/.venv/lib/python3.12/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
