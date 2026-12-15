#!/bin/sh
# Exercise the stderr filter with a synthetic producer, without a running gateway.
set -eu
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cat > "$tmp/nginx" <<'PRODUCER'
#!/bin/sh
echo '2026/12/01 [error] upstream timed out, request GET /?code=PRIVATE' >&2
echo '[warn] connect() failed, Authorization: Bearer PRIVATE' >&2
echo 'PRIVATE' >&2
PRODUCER
chmod +x "$tmp/nginx"
result=$(TMPDIR="$tmp" PATH="$tmp:$PATH" sh nginx/start.sh 2>&1)
test "$result" = 'nginx [error] upstream timeout
nginx [warn] upstream connection failed
nginx [error] nginx diagnostic'
