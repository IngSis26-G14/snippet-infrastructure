# Shared by the release and the disposable Swarm checks. Run from the repo root.
prepare_stack() {
  local names assignment
  names=$(python3 deploy/prepare.py --swarm) || return 1
  while IFS= read -r assignment; do
    export "$assignment"
  done <<< "$names"
}

deploy_stack() {
  # Retain the resolved digest for unchanged dependency tags. Application
  # images are always supplied as explicit, reviewed digest references.
  docker stack deploy --with-registry-auth --resolve-image changed "$@"
}

# Single-node, single-replica services only. Match the desired task to its
# actual container, excluding old tasks that may still be healthy during rollback.
healthy_container() {
  local task status container health
  task=$(docker service ps --filter desired-state=running --no-trunc --format '{{.ID}}' "$1") || return 1
  [[ -n $task && $task != *$'\n'* ]] || return 1
  status=$(docker inspect --type task --format \
    '{{.Status.State}} {{.Spec.ContainerSpec.Image}} {{if .Status.ContainerStatus}}{{.Status.ContainerStatus.ContainerID}}{{end}}' \
    "$task") || return 1
  container=${status##* }
  [[ -n $container && $status == "running $2 $container" ]] || return 1
  health=$(docker container inspect --format \
    '{{.State.Running}} {{if .State.Health}}{{.State.Health.Status}}{{end}}' "$container") || return 1
  [[ $health == 'true healthy' ]] || return 1
  printf '%s\n' "$container"
}
