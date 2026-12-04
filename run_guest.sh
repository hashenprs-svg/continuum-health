#!/usr/bin/env bash
# CONTINUUM guest demonstration mode: a separate process on 127.0.0.1:8001 with one private,
# expiring sandbox database per visitor. It never opens the judging database (data/continuum.db)
# and never uses a Claude key. Outside access only through ./run_guest_tunnel.sh.
# NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY.
set -euo pipefail
cd "$(dirname "$0")"

version_ok() {
  "$1" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' >/dev/null 2>&1
}

PY=""
if [ -n "${PYTHON:-}" ] && version_ok "$PYTHON"; then
  PY="$PYTHON"
fi
if [ -z "$PY" ]; then
  for name in python3.13 python3.12 python3.11; do
    for cand in "$(command -v "$name" 2>/dev/null || true)" "/opt/homebrew/bin/$name" "$HOME/.homebrew/bin/$name" "/usr/local/bin/$name"; do
      if [ -n "$cand" ] && [ -x "$cand" ] && version_ok "$cand"; then
        PY="$cand"
        break 2
      fi
    done
  done
fi
if [ -z "$PY" ] && command -v python3 >/dev/null 2>&1 && version_ok python3; then
  PY="python3"
fi

if [ ! -d .venv ]; then
  if [ -n "$PY" ]; then
    echo "Using $PY ($("$PY" --version 2>&1))"
    "$PY" -m venv .venv
  elif command -v uv >/dev/null 2>&1; then
    echo "No Python 3.11+ found on PATH, creating the environment with uv (Python 3.12)"
    uv venv --python 3.12 .venv
  else
    echo "CONTINUUM needs Python 3.11 or later. Run: brew install python@3.12 and then rerun ./run.sh"
    exit 1
  fi
fi

# shellcheck disable=SC1091
source .venv/bin/activate
if ! version_ok python; then
  echo "The .venv folder uses $(python --version 2>&1). Delete .venv, run: brew install python@3.12 and then rerun ./run.sh"
  exit 1
fi
if ! python -m pip --version >/dev/null 2>&1; then
  python -m ensurepip --upgrade >/dev/null 2>&1 || true
fi
if python -m pip --version >/dev/null 2>&1; then
  python -m pip install --quiet -r requirements.txt
elif command -v uv >/dev/null 2>&1; then
  uv pip install --python .venv/bin/python -r requirements.txt
else
  echo "pip is not available in .venv. Delete .venv, run: brew install python@3.12 and then rerun ./run.sh"
  exit 1
fi

# Guest mode settings. Live Claude is impossible for guests in this release, so the Keychain is
# never read here and any key in the environment is removed from this process.
unset ANTHROPIC_API_KEY CONTINUUM_ALLOW_LIVE_AI || true
export CONTINUUM_GUEST=1
export CONTINUUM_DEMO=1
export CONTINUUM_GUEST_DIR="${CONTINUUM_GUEST_DIR:-data/guest}"
export CONTINUUM_DB="${CONTINUUM_DB:-data/continuum.db}"
mkdir -p "$CONTINUUM_GUEST_DIR"

echo "CONTINUUM guest mode is starting at http://127.0.0.1:8001  (NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY.)"
echo "Each visitor gets a private sandbox that expires after ${CONTINUUM_GUEST_TTL_MINUTES:-45} minutes."
echo "Reminder: never tunnel port 8000. Only port 8001 may be shared, with ./run_guest_tunnel.sh."
exec python -m uvicorn continuum.app.main:app --host 127.0.0.1 --port 8001 --no-access-log
