Condition: Pipeline mode for /tmp/opencode/ra-008/specs/008-e2e-and-wiki
Options: lite, full
Chosen: full
Why: classifier: 38 named path(s) include '.github/workflows/ci-e2e.yml', outside docs/, specs/, *.md and scripts/
Reversibility: append a new entry with an explicit lite or full token
At: 2026-11-27T23:12:05Z


## PR notes: authorized change to a merged test (docs/TESTING.md §Tests That Encode a Defect)

Condition: spec-008 e2e tests skip naming other vars, so the spec-011 assertion (only STT/TTS names) cannot hold.
Chosen: human-authorized loosening of `test_s011_ac_011_35_missing_credentials_skip_with_reason` (name and scenario ID unchanged).
At: 2026-11-28T00:00:00Z

Before:
```python
    assert skipped and all(
        "RECEPTIONIST_STT_API_KEY" in line or "RECEPTIONIST_TTS" in line for line in skipped
    )
    assert any("RECEPTIONIST_STT_API_KEY" in line for line in skipped)
```
After:
```python
    named = re.compile(r"missing env var\(s\): [A-Z][A-Z0-9_]*")
    assert skipped and all(named.search(line) for line in skipped)
    assert any("RECEPTIONIST_STT_API_KEY" in line for line in skipped)
```
