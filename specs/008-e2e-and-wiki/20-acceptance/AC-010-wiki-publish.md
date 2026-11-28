# AC-010: Wiki publication script

## AC-008-44 — Dry run by default
Given a reachable wiki remote (a local bare repo in the test)
When `scripts/publish_wiki.sh` runs without `--push`
Then it exits 0, copies `docs/wiki/*.md` into a temp clone and shows the diff
And the remote has no new commit

## AC-008-45 — Push publishes the pages
Given a local bare repo as wiki remote and `--push`
When the script runs
Then the remote's latest commit contains every `docs/wiki/*.md` file

## AC-008-46 — Push without credentials refuses
Given `--push`, an https remote and `WIKI_PUSH_TOKEN` unset
When the script runs
Then it exits non-zero with a message naming `WIKI_PUSH_TOKEN` without prompting

## AC-008-47 — Token never in argv or output
Given `WIKI_PUSH_TOKEN` set to a sentinel value
When the script runs
Then the sentinel does not appear in its stdout/stderr nor in any `git` command-line argument it executes

## AC-008-48 — Publication documented, no auto-publish workflow
Given `README.md` and `docs/wiki/Operaciones-y-pruebas-E2E.md`
Then both mention `scripts/publish_wiki.sh`
And no file in `.github/workflows/` invokes `publish_wiki`
