#!/bin/sh
set -eu
: "${HAIR_PUBLIC_HOST:?Set the hostname from the Lightning HTTPS app URL}"
: "${HAIR_PASSWORD_HASH:?Set the bcrypt password hash in Studio secrets}"
export HAIR_PUBLIC_ORIGIN="https://$HAIR_PUBLIC_HOST"
export HF_HUB_DISABLE_TELEMETRY=1
export PATH="$PWD/.venv/bin:$PATH"

caddy validate --config deploy/lightning/Caddyfile
sh deploy/oci/start.sh &
generator=$!
trap 'kill "$generator" "$proxy" 2>/dev/null || true' EXIT INT TERM
caddy run --config deploy/lightning/Caddyfile &
proxy=$!
while kill -0 "$generator" 2>/dev/null && kill -0 "$proxy" 2>/dev/null; do
  sleep 2
done
exit 1
