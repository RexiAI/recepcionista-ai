#!/usr/bin/env bash
# Publish docs/wiki/*.md to the repository's GitHub wiki.
#
# Usage: scripts/publish_wiki.sh [--push]
#   (default) dry run: clone <origin>.wiki.git into a temp dir, copy the pages, show the diff, push nothing.
#   --push    commit and push. An https remote needs WIKI_PUSH_TOKEN; an ssh/local remote needs none.
# Env: WIKI_REMOTE_URL overrides the wiki remote; WIKI_SRC overrides the pages directory.
# The token travels only through git's environment config, never argv, and is never printed.
set -euo pipefail

push=0
case "${1:-}" in
  "") ;;
  --push) push=1 ;;
  *) echo "usage: $0 [--push]" >&2; exit 2 ;;
esac

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
src="${WIKI_SRC:-$root/docs/wiki}"
export GIT_TERMINAL_PROMPT=0

remote="${WIKI_REMOTE_URL:-}"
if [ -z "$remote" ]; then
  origin="$(git -C "$root" remote get-url origin)"
  remote="${origin%.git}.wiki.git"
fi

if [ "$push" -eq 1 ] && [[ "$remote" == https://* ]] && [ -z "${WIKI_PUSH_TOKEN:-}" ]; then
  echo "refusing to push to an https wiki remote: WIKI_PUSH_TOKEN is not set" >&2
  exit 1
fi

if [ -n "${WIKI_PUSH_TOKEN:-}" ] && [[ "$remote" == https://* ]]; then
  header="AUTHORIZATION: basic $(printf 'x-access-token:%s' "$WIKI_PUSH_TOKEN" | base64 -w0)"
  export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=http.extraheader GIT_CONFIG_VALUE_0="$header"
fi

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
git clone --quiet "$remote" "$work/wiki"
cp "$src"/*.md "$work/wiki/"

cd "$work/wiki"
git add -A
git status --short
git diff --cached --stat

if [ "$push" -eq 0 ]; then
  echo "dry run: nothing pushed (use --push to publish)"
  exit 0
fi

if git diff --cached --quiet; then
  echo "wiki already up to date"
  exit 0
fi
git -c user.name="wiki-publisher" -c user.email="wiki-publisher@users.noreply.github.com" \
  commit --quiet -m "docs(wiki): publish pages from docs/wiki"
git push --quiet origin HEAD
echo "wiki published"
