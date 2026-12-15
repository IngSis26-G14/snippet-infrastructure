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
