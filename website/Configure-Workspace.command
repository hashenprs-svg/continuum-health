#!/bin/bash
set -e
cd "$(dirname "$0")"
exec python3 tools/configure_workspace.py "$@"
