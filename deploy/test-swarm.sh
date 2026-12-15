#!/usr/bin/env bash
# CI fixture only. The entire VM, including this single-node Swarm, is disposable.
set -euo pipefail
[[ ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted ]]
[[ -z ${DOCKER_HOST:-} && $(docker context show) == default ]]
[[ $(docker info --format '{{.Swarm.LocalNodeState}}') == inactive ]]
source deploy/stack.sh
stack=isolation
docker swarm init --advertise-addr "$(hostname -I | cut -d' ' -f1)" >/dev/null
for key in auth_password snippet_password service_key nr_apm nr_log; do
  printf 'fixture' | docker secret create "dev_${key}_1" - >/dev/null
done
for key in nr_apm nr_log; do
  printf 'rotated-fixture' | docker secret create "dev_${key}_2" - >/dev/null
done

# Exercise file edits on a private copy of the public stack inputs.
work=$(mktemp -d)
mkdir "$work/deploy"
cp deploy/prepare.py deploy/manifest.json "$work/deploy/"
cp -R stack.yml nginx observability "$work/"
cd "$work"

export DEPLOY_ENV=dev DOMAIN=dev.example.org SECRET_REVISION=1
export NR_ACCOUNT=123 NR_REVISION=1 NR_REGION=us
export AUTH0_ISSUER_URI=https://login.example.org/ AUTH0_AUDIENCE=example
export AUTH0_CLIENT_ID=public AUTH0_CLAIMS_NAMESPACE=https://example.org
while IFS='=' read -r key value; do
  export "$key=$value"
done < <(jq -r 'to_entries[] | select(.key | endswith("_IMAGE")) | "\(.key)=\(.value)"' deploy/manifest.json)
original_auth=$AUTH_IMAGE
original_engine=$PRINTSCRIPT_IMAGE

# Use two different pulled digests for the processes, with no application access.
for tag in alpine:3.21 alpine:3.22; do docker pull "$tag" >/dev/null; done
BASE=$(docker image inspect --format '{{index .RepoDigests 0}}' alpine:3.21)
NEXT=$(docker image inspect --format '{{index .RepoDigests 0}}' alpine:3.22)
[[ $BASE == *@sha256:* && $NEXT == *@sha256:* && $BASE != "$NEXT" ]]
export BASE NEXT
export CHANGE="sha256:$(printf '%064d' 1)"
declare -A previous=()
services=(auth-db snippet-db redis redis-init azurite asset-service printscript-service
          auth-service snippet-service ui proxy log-forwarder)

rollout() {
  export RELEASE_ID=$1
  shift
  prepare_stack
  # Keep the merged service environments, configs, secrets and update policies.
  # Replace workloads (including the one-shot initializer) with sleeping tasks.
  docker stack config -c stack.yml -c observability/stack.yml | ruby -ryaml -rjson -e '
    stack = YAML.safe_load(STDIN.read)
    stack.delete("volumes")
    stack.fetch("services").each_value do |service|
      image = service.fetch("image")
      service["image"] = if image.end_with?("@" + ENV.fetch("CHANGE"))
        ENV.fetch("NEXT")
      elsif image.include?("@")
        ENV.fetch("BASE")
      else
        "alpine:3.21"
      end
      %w[volumes ports healthcheck].each { |key| service.delete(key) }
      service["entrypoint"] = ["/bin/sleep"]
      service["command"] = ["3600"]
      update = service.dig("deploy", "update_config")
      update["monitor"] = "1s" if update
    end
    puts JSON.generate(stack)
  ' > probe-stack.json
  deploy_stack --detach=false -c probe-stack.json "$stack" > rollout.log || {
    tail -30 rollout.log
    return 1
  }
  local service id state
  local changed=()
  for service in "${services[@]}"; do
    state=$(docker service inspect --format '{{if .UpdateStatus}}{{.UpdateStatus.State}}{{end}}' "${stack}_$service")
    [[ -z $state || $state == completed ]] || { echo "$service update $state"; return 1; }
    id=$(docker service ps --no-trunc --filter desired-state=running \
      --format '{{.ID}} {{.CurrentState}}' "${stack}_$service")
    [[ $id == *" Running "* && $id != *$'\n'* ]] || { echo "$service unhealthy"; return 1; }
    id=${id%% *}
    echo "$RELEASE_ID $service $id"
    if [[ ${previous[$service]:-} != "$id" ]]; then changed+=("$service"); fi
    previous[$service]=$id
  done
  echo "$RELEASE_ID changed [${changed[*]}] expected [$*]"
  [[ ${changed[*]} == "$*" ]]
}

check_image() {
  local current
  current=$(docker service inspect --format '{{.Spec.TaskTemplate.ContainerSpec.Image}}' "${stack}_$1")
  [[ ${current##*@} == "${2##*@}" ]]
}

rollout baseline "${services[@]}"
original_config=$(docker config inspect --format '{{.ID}}' "$AUTH_SETTINGS_CONFIG")
rollout identical
export AUTH_IMAGE="${original_auth%@*}@$CHANGE"
rollout auth-only auth-service
check_image auth-service "$NEXT"
export PRINTSCRIPT_IMAGE="${original_engine%@*}@$CHANGE"
rollout printscript-only printscript-service
check_image printscript-service "$NEXT"
export AUTH0_CLIENT_ID=updated
rollout settings-only ui
[[ $(docker config inspect --format '{{.ID}}' "$AUTH_SETTINGS_CONFIG") != "$original_config" ]]
export AUTH0_CLIENT_ID=public
rollout settings-rollback ui
[[ $(docker service inspect --format '{{(index .Spec.TaskTemplate.ContainerSpec.Configs 0).ConfigID}}' "${stack}_ui") == "$original_config" ]]
export PRINTSCRIPT_IMAGE=$original_engine AUTH_IMAGE=$original_auth
rollout image-rollback printscript-service auth-service
check_image auth-service "$BASE"
check_image printscript-service "$BASE"
cp observability/logback.xml original.xml
printf '\n<!-- fixture -->\n' >> observability/logback.xml
rollout shared-logback printscript-service auth-service snippet-service
mv original.xml observability/logback.xml
rollout logback-rollback printscript-service auth-service snippet-service
export NR_REVISION=2
rollout telemetry-rotation printscript-service auth-service snippet-service log-forwarder
export NR_REVISION=1
rollout telemetry-rollback printscript-service auth-service snippet-service log-forwarder
rollout unchanged-after-rollback
