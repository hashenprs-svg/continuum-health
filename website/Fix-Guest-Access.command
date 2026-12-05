#!/bin/bash
set -e
cd "$(dirname "$0")"
exec python3 -B tools/fix_guest_access.py "$@"
