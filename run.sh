#!/usr/bin/env bash
# CONTINUUM Transfer: find Python 3.11 or later, create a virtual environment, install,
# seed the synthetic demo, and start on 127.0.0.1:8000.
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

# Optional live Claude key from the macOS Keychain (see docs/LIVE_AI_SETUP.md). Read only when
# ANTHROPIC_API_KEY is unset; silently skipped when absent or not on macOS. Never printed.
# Live use still needs CONTINUUM_ALLOW_LIVE_AI=1.
if [ -z "${ANTHROPIC_API_KEY:-}" ] && [ "$(uname -s)" = "Darwin" ] && command -v security >/dev/null 2>&1; then
  if KC_VALUE="$(security find-generic-password -a "$USER" -s continuum-anthropic -w 2>/dev/null)" && [ -n "$KC_VALUE" ]; then
    export ANTHROPIC_API_KEY="$KC_VALUE"
    echo "Anthropic key loaded from the macOS Keychain (value not shown). Live AI is $([ "${CONTINUUM_ALLOW_LIVE_AI:-}" = "1" ] && echo "allowed" || echo "off until CONTINUUM_ALLOW_LIVE_AI=1")."
  fi
  unset KC_VALUE
fi

export CONTINUUM_DEMO="${CONTINUUM_DEMO:-1}"
export CONTINUUM_DB="${CONTINUUM_DB:-data/continuum.db}"
mkdir -p "$(dirname "$CONTINUUM_DB")"

python -m continuum.app.seed
echo "CONTINUUM is starting at http://127.0.0.1:${PORT:-8000}  (NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY.)"
exec python -m uvicorn continuum.app.main:app --host 127.0.0.1 --port "${PORT:-8000}"
