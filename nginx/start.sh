#!/bin/sh
# Nginx errors may include the entire request, including Auth0 callback codes.
# Keep severity and a fixed category on stderr. Never print the original line.
set -eu
pipe=$(mktemp -d)/errors
mkfifo -m 600 "$pipe"
awk '
{
    level = "error"
    if (match($0, /\[(warn|error|crit|alert|emerg)\]/))
        level = substr($0, RSTART + 1, RLENGTH - 2)
    event = "nginx diagnostic"
    if (/upstream timed out/) event = "upstream timeout"
    else if (/connect\(\) failed/) event = "upstream connection failed"
    else if (/could not be resolved/) event = "DNS resolution failed"
    else if (/SSL|certificate/) event = "TLS error"
    else if (/open\(\) .* failed/) event = "file unavailable"
    else if (/configuration file/) event = "configuration error"
    print "nginx [" level "] " event
    fflush()
}' <"$pipe" >&2 &
exec nginx -g 'daemon off;' 2>"$pipe"
