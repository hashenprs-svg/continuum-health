#!/bin/bash
# Release 3 guest service and invited HTTPS only. Existing landing and judging services untouched.
set -e
cd "$(dirname "$0")"
exec python3 -B tools/recover_guest.py "$@"
