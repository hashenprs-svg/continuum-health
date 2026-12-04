#!/usr/bin/env bash
# Share the guest instance (port 8001 only) through a protected Cloudflare Quick Tunnel.
# Visitors must use an invited email address and receive a one time PIN by email.
# Usage: ./run_guest_tunnel.sh alice@example.com [bob@example.com ...]
# NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY.
set -euo pipefail
cd "$(dirname "$0")"

PORT="${GUEST_PORT:-8001}"
if [ "$PORT" != "8001" ]; then
  echo "Refusing: only the guest instance on port 8001 may be tunnelled. Never tunnel port 8000."
  exit 1
fi
if ! command -v cloudflared >/dev/null 2>&1; then
  echo "cloudflared is not installed. Install it with: brew install cloudflared"
  exit 1
fi
if [ "$#" -lt 1 ]; then
  echo "Refusing: give at least one invited email address, for example ./run_guest_tunnel.sh alice@example.com"
  exit 1
fi
MAIL_ARGS=()
for addr in "$@"; do
  case "$addr" in
    *@*.*) MAIL_ARGS+=(--allowed-mail "$addr") ;;
    *) echo "Refusing: $addr is not an email address."; exit 1 ;;
  esac
done
if ! curl -s -o /dev/null --max-time 3 "http://127.0.0.1:8001/api/guest/status"; then
  echo "The guest instance is not answering on http://127.0.0.1:8001. Start it first with ./run_guest.sh"
  exit 1
fi

echo "Starting a protected Quick Tunnel to http://127.0.0.1:8001 for $# invited address(es)."
echo "The public URL changes on every start and stops working when this process stops (Control C)."
echo "After the URL appears, record it with: python scripts/set_guest_url.py https://..."
exec cloudflared tunnel --url http://127.0.0.1:8001 "${MAIL_ARGS[@]}"
