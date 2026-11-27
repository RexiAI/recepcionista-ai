# Task 1 — Pinned Pipecat dependency and license record

## AC-011-01 — Pipecat pinned exactly with needed extras
Given `pyproject.toml`
When the dependencies are read
Then `pipecat-ai` is declared with `==<version>` and extras including deepgram, google, silero and the websocket transport
And `uv.lock` contains a `pipecat-ai` package entry with that version

## AC-011-02 — e2e excluded by default
Given `pyproject.toml` pytest config
When it is read
Then marker `e2e` is registered and `addopts` contains `-m 'not e2e'`

## AC-011-03 — License recorded
Given the research doc or an ADR
When searched for the pinned Pipecat version
Then it states license `BSD-2-Clause` and a check date
