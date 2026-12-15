#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 deploy/prepare.py
python3 deploy/verify-engine.py --check-setting
stack="snippet_$DEPLOY_ENV"
files=(-c stack.yml)
services=(proxy ui auth-service snippet-service printscript-service auth-db snippet-db asset-service azurite redis)
case "${ENABLE_NEW_RELIC:-false}" in
  true)
    [[ $NR_ACCOUNT =~ ^[0-9]+$ && $NR_REGION =~ ^(eu|us)$ && $NR_REVISION =~ ^[0-9]+$ ]]
    services+=(log-forwarder)
    files+=(-c observability/stack.yml)
    ;;
  false) ;;
  *) exit 2 ;;
esac
docker stack config "${files[@]}" >/dev/null
case "${1:-check}" in
  check) exit 0 ;;
  deploy) ;;
  *) exit 2 ;;
esac
[[ $(docker node ls -q | wc -l) -eq 1 ]]
[[ $(docker node inspect "$(docker info --format '{{.Swarm.NodeID}}')" --format '{{index .Spec.Labels "snippet.environment"}}') == "$DEPLOY_ENV" ]]
[[ $(uname -m) == x86_64 ]]
if [[ ${ENABLE_NEW_RELIC:-false} == true ]]; then
  bash observability/install-agent.sh --verify
fi
# The proxy's nginx -t checks the mounted certificate. The runner does not
# need filesystem permission to read the host's private key.
docker stack deploy "${files[@]}" --with-registry-auth --resolve-image always "$stack"

check_gateway() {
  local tls=(curl -fsS --max-time 8 --resolve "$DOMAIN:443:127.0.0.1")
  local redirect denied
  redirect=$(curl -sS --max-time 5 --resolve "$DOMAIN:80:127.0.0.1" -o /dev/null \
    -w '%{http_code} %{redirect_url}' "http://$DOMAIN/login") || return 1
  [[ $redirect == "308 https://$DOMAIN/login" ]] || return 1
  "${tls[@]}" "https://$DOMAIN/api/actuator/health" |
    python3 -c 'import json,sys; sys.exit(json.load(sys.stdin)["status"] != "UP")' || return 1
  "${tls[@]}" "https://$DOMAIN/auth-settings.json" | cmp -s - deploy/generated/auth-settings.json || return 1
  "${tls[@]}" "https://$DOMAIN/login" | grep 'id="root"' >/dev/null || return 1
  denied=$(curl -sS --max-time 8 --resolve "$DOMAIN:443:127.0.0.1" -o /dev/null \
    -w '%{http_code}' "https://$DOMAIN/api/snippets") || return 1
  [[ $denied == 401 ]]
}

# Wait for the actual requested release. A rolled-back task can also return HTTP 200.
for attempt in {1..90}; do
  ready=true
  replicas=$(docker service ls --format '{{.Name}} {{.Replicas}}')
  for service in "${services[@]}"; do
    name="${stack}_$service"
    state=$(docker service inspect --format '{{if .UpdateStatus}}{{.UpdateStatus.State}}{{end}}' "$name")
    case "$state" in
      paused|rollback*) echo "Update failed for $service" >&2; exit 1 ;;
      completed|"") ;;
      *) ready=false ;;
    esac
    grep -Fx "$name 1/1" <<<"$replicas" >/dev/null || ready=false
    case "$service" in
      ui) expected=$UI_IMAGE ;;
      auth-service) expected=$AUTH_IMAGE ;;
      snippet-service) expected=$SNIPPET_IMAGE ;;
      printscript-service) expected=$PRINTSCRIPT_IMAGE ;;
      *) continue ;;
    esac
    actual=$(docker service inspect --format '{{.Spec.TaskTemplate.ContainerSpec.Image}}' "$name")
    if [[ "$actual" != "$expected" ]]; then
      echo "Unexpected image for $service" >&2
      exit 1
    fi
  done
  if [[ "$ready" == true ]] &&
    docker exec "$(docker ps -q --filter "label=com.docker.swarm.service.name=${stack}_printscript-service")" \
      curl -fsS --max-time 5 http://localhost:8084/api/printscript/version | python3 deploy/verify-engine.py &&
    docker service ps "${stack}_redis-init" --format '{{.CurrentState}}' | head -1 | grep -q '^Complete ' &&
    check_gateway; then
      exit 0
  fi
  sleep 5
done
echo "Stack did not become ready" >&2
exit 1
