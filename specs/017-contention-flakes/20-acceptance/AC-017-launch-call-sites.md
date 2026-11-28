# AC-017: e2e launch sites move onto the owned socket

Files under test: `tests/e2e/conftest.py`, `tests/e2e/test_s008_voice.py`,
`tests/e2e/harness.py`.

## AC-017-15 — `free_port` is retired
Given the imported module `tests.e2e.harness`
Then `hasattr(harness, "free_port")` is false
And no `*.py` file under `tests/` contains the text `free_port(`.

## AC-017-16 — Both e2e launch sites pass the owned socket
Given the source text of `tests/e2e/conftest.py` and `tests/e2e/test_s008_voice.py`
Then each source contains `listening_socket(`, `uvicorn_command(` and `pass_fds=`
And neither source contains `free_port(`.
