#!/usr/bin/env bash
# Version and SHA from the pinned Paketo metadata linked in README.md.
set -euo pipefail
dir=$(cd "$(dirname "$0")" && pwd)
target=/opt/snippet-observability
if [[ ${1:-} == --verify ]]; then
  cd "$target"
  exec sha256sum --check "$dir/agent.sha256"
fi
[[ $# == 0 && $EUID == 0 ]] || { echo "Run as root to install or use --verify" >&2; exit 2; }
version=9.5.0
work=$(mktemp -d)
trap 'rm -f "$work/newrelic.jar"; rmdir "$work"' EXIT
cd "$work"
curl --proto '=https' --fail --silent --show-error --retry 3 --max-time 180 \
  "https://repo1.maven.org/maven2/com/newrelic/agent/java/newrelic-agent/$version/newrelic-agent-$version.jar" \
  --output newrelic.jar
sha256sum --check "$dir/agent.sha256"
install -d -m 0755 "$target"
install -m 0444 newrelic.jar "$target/.newrelic.jar.next"
mv -f "$target/.newrelic.jar.next" "$target/newrelic.jar"
