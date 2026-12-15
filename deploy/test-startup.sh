#!/usr/bin/env bash
# Real, unscaled Swarm health timings on an empty disposable hosted VM.
set -euo pipefail
[[ ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted ]]
[[ -z ${DOCKER_HOST:-} && $(docker context show) == default ]]
[[ $(docker info --format '{{.Swarm.LocalNodeState}}') == inactive ]]
source deploy/stack.sh
docker swarm init --advertise-addr "$(hostname -I | cut -d' ' -f1)" >/dev/null
docker pull busybox:1.37 >/dev/null
IMAGE=$(docker image inspect --format '{{index .RepoDigests 0}}' busybox:1.37)
export IMAGE
[[ $IMAGE == *@sha256:* ]]

# Use actual deploy and health policies with an HTTP fixture in place of the JVM.
# One task needs longer than the old failure window. The other receives a bad update.
ruby -ryaml -rjson -e '
  services = YAML.safe_load(File.read("stack.yml"), aliases: true).fetch("services")
  result = {}
  {"auth-service" => "125", "snippet-service" => "0"}.each do |name, delay|
    service = services.fetch(name)
    health = service.fetch("healthcheck").merge(
      "test" => ["CMD","wget","-q","-O","/dev/null","http://127.0.0.1:8080/health"])
    result[name] = {
      "image" => ENV.fetch("IMAGE"), "deploy" => service.fetch("deploy"),
      "healthcheck" => health, "environment" => {"DELAY" => delay},
      "command" => ["sh", "-ec", %q{sleep "$$DELAY"; echo UP >/tmp/health; exec httpd -f -p 8080 -h /tmp}]
    }
  end
  puts JSON.generate({"version" => "3.8", "services" => result})
' > startup-stack.json

deploy_stack --detach=true -c startup-stack.json startup
slow=startup_auth-service
broken=startup_snippet-service
deadline=$((SECONDS + 90))
until initial=$(healthy_container "$broken" "$IMAGE"); do
  (( SECONDS < deadline )) || { echo 'Baseline failed to become healthy'; exit 1; }
  sleep 2
done
first=$(docker ps -q --no-trunc --filter "label=com.docker.swarm.service.name=$slow")
[[ $(docker container inspect --format '{{.State.Health.Status}}' "$first") == starting ]]
if healthy_container "$slow" "$IMAGE"; then echo 'Accepted a starting task'; exit 1; fi
echo 'Starting HTTP fixture rejected by release health check'

# Keep the process alive but its health endpoint unavailable past all retries.
docker service update --detach=true --env-add DELAY=900 "$broken" >/dev/null
deadline=$((SECONDS + 480))
while (( SECONDS < deadline )); do
  state=$(docker service inspect --format '{{if .UpdateStatus}}{{.UpdateStatus.State}}{{end}}' "$broken")
  case "$state" in
    ''|updating|rollback_started) ;;
    rollback_completed) break ;;
    *) echo "Unexpected update status $state"; exit 1 ;;
  esac
  sleep 5
done
[[ $state == rollback_completed ]]
[[ $(healthy_container "$slow" "$IMAGE") == "$first" ]]
echo 'Delayed HTTP startup succeeded after 125 seconds without replacing the task'
# Allow the restored task to converge after rollback.
deadline=$((SECONDS + 90))

until restored=$(healthy_container "$broken" "$IMAGE"); do
  if (( SECONDS >= deadline )); then
    echo 'Restored container failed to become healthy'
    docker service ps --no-trunc "$broken"
    exit 1
  fi
  sleep 3
done

echo "Initial container: $initial"
echo "Restored container: $restored"

if [[ $restored == "$initial" ]]; then
  echo 'Rollback did not create a replacement container'
  exit 1
fi

errors=$(docker service ps --no-trunc --format '{{.Error}}' "$broken")
printf '%s\\n' "$errors"

if ! grep -qi unhealthy <<< "$errors"; then
  echo 'Expected unhealthy task error not found'
  exit 1
fi

envs=$(docker container inspect --format '{{range .Config.Env}}{{println .}}{{end}}' "$restored")

if ! grep -Fxq 'DELAY=0' <<< "$envs"; then
  echo 'Rollback did not restore the original DELAY configuration'
  exit 1
fi

echo 'Unhealthy update rolled back automatically to a healthy original configuration'
