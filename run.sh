#!/usr/bin/env bash
# CONTINUUM Transfer: create a virtual environment, install, seed, start on 127.0.0.1:8000.
# Synthetic data only. Non-clinical prototype.
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"
if ! "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)'; then
  echo "Python 3.11 or later is required. Found: $("$PY" --version 2>&1)"
  exit 1
fi

if [ ! -d .venv ]; then
  "$PY" -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt

export CONTINUUM_DEMO="${CONTINUUM_DEMO:-1}"
export CONTINUUM_DB="${CONTINUUM_DB:-data/continuum.db}"
mkdir -p "$(dirname "$CONTINUUM_DB")"

python -m continuum.app.seed
echo "CONTINUUM is starting at http://127.0.0.1:8000  (NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY.)"
exec python -m uvicorn continuum.app.main:app --host 127.0.0.1 --port "${PORT:-8000}"
