#!/usr/bin/env bash
set -euo pipefail
[[ ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted && $DEPLOY_ENV == dev ]]
python3 deploy/prepare.py
python3 deploy/verify-engine.py --check-setting
export VITE_AUTH0_DOMAIN=${AUTH0_ISSUER_URI#https://}
export VITE_AUTH0_DOMAIN=${VITE_AUTH0_DOMAIN%/}
export VITE_AUTH0_CLIENT_ID=$AUTH0_CLIENT_ID VITE_AUTH0_AUDIENCE=$AUTH0_AUDIENCE
export CORS_ALLOWED_ORIGINS=http://localhost:3000
export AUTH_DB_USER=auth SNIPPET_DB_USER=snippet
for variable in AUTH_DB_PASSWORD SNIPPET_DB_PASSWORD SERVICE_API_KEY; do
  value=$(openssl rand -hex 32)
  echo "::add-mask::$value"
  export "$variable=$value"
done
stack=(docker compose -p "acceptance-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT" -f docker-compose.yml -f compose.frontend.yml -f deploy/acceptance.yml)
"${stack[@]}" pull --policy always
for image in "$UI_IMAGE" "$AUTH_IMAGE" "$PRINTSCRIPT_IMAGE" "$SNIPPET_IMAGE"; do
  [[ $(docker image inspect --format '{{.Os}}/{{.Architecture}}' "$image") == linux/amd64 ]]
done
[[ $(docker image inspect --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' "$UI_IMAGE") == "$UI_REVISION" ]]
"${stack[@]}" up -d --no-build --pull never
curl -fsS --retry 40 --retry-delay 3 --retry-all-errors http://localhost:3000/api/actuator/health | grep -q '"UP"'
curl -fsS --max-time 5 http://localhost:8084/api/printscript/version | python3 deploy/verify-engine.py
