#!/usr/bin/env bash
set +x
set -euo pipefail
case "${DEPLOY_ENV:-}" in dev|prod) ;; *) echo "Set DEPLOY_ENV to dev or prod" >&2; exit 1;; esac
revision=${NR_REVISION:-1}
[[ $revision =~ ^[0-9]+$ ]] || { echo "Invalid NR_REVISION" >&2; exit 1; }
[[ $(docker node inspect "$(docker info --format '{{.Swarm.NodeID}}')" --format '{{index .Spec.Labels "snippet.environment"}}') == "$DEPLOY_ENV" ]] || {
  echo "Swarm manager environment mismatch" >&2
  exit 1
}
read -rsp 'New Relic ingest license key: ' license
echo
[[ $license =~ ^[a-zA-Z0-9_-]+$ ]] || exit 1
# Keep the secret out of process arguments, env dumps, stack specs and disk.
docker secret create "${DEPLOY_ENV}_nr_apm_$revision" - <<AGENT
common: &default_settings
  license_key: '$license'
  app_name: snippet-${DEPLOY_ENV}
  log_file_name: STDOUT
  log_level: warning
  strip_exception_messages:
    enabled: true
  attributes:
    enabled: false
  transaction_tracer:
    record_sql: "off"
  distributed_tracing:
    enabled: true
  error_collector:
    enabled: true
  application_logging:
    forwarding:
      enabled: false
  browser_monitoring:
    auto_instrument: false
production:
  <<: *default_settings
AGENT
printf '{"license":"%s"}' "$license" | docker secret create "${DEPLOY_ENV}_nr_log_$revision" -
