# AC-001: Verify unverified facts

## AC-001-01 — Research addendum present
Given docs/research/voz-ia-self-hosted.md
When its section "## Verificación spec 010" is read
Then it contains a DeepSeek model id, a source URL and a date YYYY-MM-DD
And a TTFT p50 and p95 in ms with sample size ≥ 20
And a Twilio Spain inbound per-minute price with source URL and date, or "NO PUBLICADO" with the source checked

## AC-001-02 — Example config uses the verified model id
Given the verified DeepSeek model id in the research addendum
When config/tenants/example.yml is loaded
Then voice.selfhosted.llm.model equals that id
