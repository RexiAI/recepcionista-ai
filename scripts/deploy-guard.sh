#!/usr/bin/env bash
# Deploy guard: report whether every deploy credential is configured.
# Writes `configured=true|false` to $GITHUB_OUTPUT; always exits 0 so an unconfigured repo
# stays green (the deploy is skipped, not failed).
set -euo pipefail

required=(DEPLOY_HOST DEPLOY_SSH_KEY APP_DOMAIN REGISTRY_HOST REGISTRY_TOKEN)
configured=true
for name in "${required[@]}"; do
  if [ -z "${!name:-}" ]; then
    configured=false
  fi
done

if [ "$configured" = false ]; then
  echo "deploy skipped: secrets not configured"
fi
echo "configured=$configured" >> "${GITHUB_OUTPUT:-/dev/null}"
