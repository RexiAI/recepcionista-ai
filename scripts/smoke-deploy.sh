#!/usr/bin/env bash
# Post-deploy smoke test: smoke-deploy.sh <base_url>   (e.g. https://$APP_DOMAIN)
# Exits 0 only if: /health is 200, an unsigned voice webhook POST is refused (401/403/503),
# and a WebSocket upgrade to /v1/voice/media-stream reaches the app (101 or an app-level 403).
# shellcheck disable=SC2329  # the check_* functions are invoked indirectly by name below
set -uo pipefail

base="${1:-}"
[ -n "$base" ] || { echo "usage: smoke-deploy.sh <base_url>" >&2; exit 2; }
base="${base%/}"
media_path="/v1/voice/media-stream"
failed=0

status_of() {
  curl -sS -o /dev/null --max-time 10 -w '%{http_code}' "$@" 2>/dev/null || true
}

check_health() {
  local code
  code="$(status_of "$base/health")"
  [ "$code" = "200" ] && return 0
  echo "FAIL /health returned ${code:-no response}, expected 200" >&2
  return 1
}

check_webhook_refused() {
  local code
  code="$(status_of -X POST "$base/v1/webhooks/twilio/voice")"
  case "$code" in 401 | 403 | 503) return 0 ;; esac
  echo "FAIL unsigned webhook POST returned ${code:-no response}, expected 401/403/503" >&2
  return 1
}

check_websocket_upgrade() {
  local code
  code="$(status_of --http1.1 --max-time 4 \
    -H 'Connection: Upgrade' -H 'Upgrade: websocket' \
    -H 'Sec-WebSocket-Version: 13' -H 'Sec-WebSocket-Key: c21va2UtdGVzdC1rZXkxMg==' \
    "$base$media_path")"
  case "$code" in 101 | 403) return 0 ;; esac
  echo "FAIL websocket upgrade on ${media_path} returned ${code:-no response}, expected 101 (or app 403)" >&2
  return 1
}

# Plain HTTP must redirect to HTTPS. Checked when the base is https (or SMOKE_HTTP_BASE is set).
check_http_redirect() {
  local plain="${SMOKE_HTTP_BASE:-}" out code target
  [ -z "$plain" ] && [[ "$base" == https://* ]] && plain="http://${base#https://}"
  [ -z "$plain" ] && return 0
  out="$(curl -sS -o /dev/null --max-time 10 -w '%{http_code} %{redirect_url}' "${plain%/}/health" 2>/dev/null || true)"
  code="${out%% *}"
  target="${out#* }"
  case "$code" in 301 | 308) [[ "$target" == https://* ]] && return 0 ;; esac
  echo "FAIL http redirect: ${plain}/health returned ${code:-no response} -> '${target}', expected 301/308 to https" >&2
  return 1
}

for check in check_health check_webhook_refused check_websocket_upgrade check_http_redirect; do
  "$check" || failed=1
done

[ "$failed" = 0 ] && echo "smoke ok: $base"
exit "$failed"
