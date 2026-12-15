#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
printf '%s\n' '{"license":"unit-test-only"}' > "$dir/license.json"
docker run --rm --network none -e DEPLOY_ENV=dev -e NR_REGION=us -e NR_ACCOUNT=123 \
  -v "$dir/license.json:/run/secrets/nr_log:ro" -v "$PWD/vector.yaml:/vector.yaml:ro" \
  timberio/vector:0.50.0-debian test /vector.yaml
