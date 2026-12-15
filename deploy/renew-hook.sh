#!/bin/sh
# Install as a Certbot deploy hook on the dedicated single-node manager.
set -eu
env=$(docker node inspect "$(docker info --format '{{.Swarm.NodeID}}')" --format '{{index .Spec.Labels "snippet.environment"}}')
case "$env" in dev|prod) ;; *) exit 1 ;; esac
proxy=$(docker ps -q --filter "label=com.docker.swarm.service.name=snippet_${env}_proxy")
test -n "$proxy" || { echo "No active proxy for $env" >&2; exit 1; }
if [ -n "${RENEWED_LINEAGE:-}" ]; then
    sources=$(docker inspect --format '{{range .Mounts}}{{println .Source}}{{end}}' "$proxy")
    printf '%s\n' "$sources" | grep -Fx "$RENEWED_LINEAGE" >/dev/null || exit 0
fi
docker exec "$proxy" nginx -t
docker exec "$proxy" nginx -s reload
