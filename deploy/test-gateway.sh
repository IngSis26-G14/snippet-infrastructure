#!/usr/bin/env bash
# Disposable GitHub runner only. No public DNS, live certificates or app secrets.
set -euo pipefail
[[ $GITHUB_ACTIONS == true && $RUNNER_ENVIRONMENT == github-hosted ]]
[[ $(docker info --format '{{.Swarm.LocalNodeState}}') == inactive ]]
export DEPLOY_ENV=dev DOMAIN=dev.example.org RELEASE_ID=probe SECRET_REVISION=1
export NR_ACCOUNT=123 NR_REVISION=1 NR_REGION=us
export AUTH0_ISSUER_URI=https://login.example.org/ AUTH0_AUDIENCE=example
export AUTH0_CLIENT_ID=public AUTH0_CLAIMS_NAMESPACE=https://example.org
digest=$(printf '%064d' 0)
export AUTH_IMAGE="ghcr.io/ingsis26-g14/auth-service@sha256:$digest"
export UI_IMAGE="ghcr.io/ingsis26-g14/printscript-ui@sha256:$digest"
export PRINTSCRIPT_IMAGE="ghcr.io/ingsis26-g14/printscript-service@sha256:$digest"
export SNIPPET_IMAGE="ghcr.io/ingsis26-g14/snippetservice@sha256:$digest"
source deploy/stack.sh
prepare_stack
work=$(mktemp -d)
export PROBE_ROOT=$work
live=$work/etc/letsencrypt/live/$DOMAIN
mkdir -p "$live" "$work/etc/letsencrypt/archive/$DOMAIN" "$work/var/www/acme/.well-known/acme-challenge"
echo probe > "$work/var/www/acme/.well-known/acme-challenge/check"
certificate() {
  openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj "/CN=$DOMAIN" \
    -addext "subjectAltName=DNS:$DOMAIN" -keyout "$live/privkey.pem" -out "$live/fullchain.pem" 2>/dev/null
}
certificate
# Check the merged service contracts before selecting just the real proxy for this test.
docker stack config -c stack.yml -c observability/stack.yml | ruby -ryaml -rjson -e '
  stack = YAML.safe_load(STDIN.read)
  services = stack.fetch("services")
  abort "Unexpected published ports" unless services.select { |_,s| s["ports"] }.keys == ["proxy"]
  %w[auth-service printscript-service snippet-service].each do |name|
    svc = services.fetch(name)
    keys = svc.fetch("secrets").map { |item| item["source"] }
    required = %w[nr_apm service_key]
    required << name.split("-")[0] + "_password" unless name == "printscript-service"
    abort "Missing secrets on #{name}" unless (required - keys).empty?
    abort "Missing config tree" unless svc.dig("environment","SPRING_CONFIG_IMPORT") == "configtree:/run/secrets/"
  end
  proxy = services.fetch("proxy")
  expected = %w[gateway nginx_main nginx_start telemetry_nginx]
  abort "Missing proxy configuration" unless proxy.fetch("configs").map { |c| c["source"] }.sort == expected
  proxy.fetch("volumes").each do |v|
    v["source"] = ENV.fetch("PROBE_ROOT") + v["source"] if v["type"] == "bind"
  end
  stack["configs"].select! { |name,_| expected.include?(name) }
  stack["services"] = {"proxy" => proxy}
  stack.delete("secrets")
  stack["volumes"].select! { |name,_| name == "telemetry_socket" }
  puts JSON.generate(stack)
' > probe-stack.json
docker swarm init --advertise-addr "$(hostname -I | cut -d' ' -f1)" >/dev/null
docker node update --label-add snippet.environment=dev "$(docker info --format '{{.Swarm.NodeID}}')"
docker stack deploy -c probe-stack.json snippet_dev
curl -fsS --retry-all-errors --retry 15 --retry-delay 2 --max-time 5 \
  --resolve "$DOMAIN:80:127.0.0.1" "http://$DOMAIN/.well-known/acme-challenge/check" | grep -Fx probe
[[ $(curl -sS --resolve "$DOMAIN:80:127.0.0.1" -o /dev/null -w '%{http_code} %{redirect_url}' \
  "http://$DOMAIN/login") == "308 https://$DOMAIN/login" ]]
# Verify the presented certificate by fingerprint, including after the actual reload.
check_leaf() {
  local served expected
  expected=$(openssl x509 -in "$live/fullchain.pem" -noout -fingerprint -sha256)
  served=$(openssl s_client -connect 127.0.0.1:443 -servername "$DOMAIN" </dev/null 2>/dev/null |
    openssl x509 -noout -fingerprint -sha256) || return 1
  [[ "$served" == "$expected" ]]
}
check_leaf
certificate
RENEWED_LINEAGE="$live" deploy/renew-hook.sh
for attempt in {1..15}; do
  if check_leaf; then
    echo "Swarm proxy, ACME webroot, redirect and certificate reload verified"
    exit 0
  fi
  sleep 1
done
echo "Renewed certificate was not served" >&2
exit 1
