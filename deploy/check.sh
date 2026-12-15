#!/usr/bin/env bash
set -euo pipefail
for script in deploy/*.sh deploy/azure/*.sh observability/*.sh; do bash -n "$script"; done
python3 -B deploy/test-config.py
python3 -B deploy/azure/test_release.py
export EXPECTED_ENGINE_VERSION=9.8.7
export RELEASE_ID=lint SECRET_REVISION=1 AUTH0_ISSUER_URI=https://login.example.org/
export AUTH0_CLIENT_ID=public AUTH0_AUDIENCE=example AUTH0_CLAIMS_NAMESPACE=https://example.org/
export NR_ACCOUNT=123 NR_REGION=us NR_REVISION=1
digest=$(printf '%064d' 0)
export AUTH_IMAGE="ghcr.io/ingsis26-g14/auth-service@sha256:$digest"
export UI_IMAGE="ghcr.io/ingsis26-g14/printscript-ui@sha256:$digest"
export PRINTSCRIPT_IMAGE="ghcr.io/ingsis26-g14/printscript-service@sha256:$digest"
export SNIPPET_IMAGE="ghcr.io/ingsis26-g14/snippetservice@sha256:$digest"
for env in dev prod; do
  export DEPLOY_ENV=$env DOMAIN=$env.example.org
  ENABLE_NEW_RELIC=false deploy/release.sh check
  ENABLE_NEW_RELIC=true deploy/release.sh check
done
if DOMAIN='bad;input' deploy/release.sh check 2>/dev/null; then exit 1; fi
if UI_IMAGE=latest deploy/release.sh check 2>/dev/null; then exit 1; fi

echo '{"engineVersion":"9.8.7"}' | python3 deploy/verify-engine.py
for response in '{"engineVersion":"9.8.70"}' '{"old":"9.8.7"}' '[]' 'invalid'; do
  if echo "$response" | python3 deploy/verify-engine.py 2>/dev/null; then exit 1; fi
done
if EXPECTED_ENGINE_VERSION='' deploy/release.sh check 2>/dev/null; then exit 1; fi
deploy/check-log-filter.sh
