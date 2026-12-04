# Decision log

One line per reversible engineering choice. Format: stage, decision, reason.

- S0: run.sh uses the system python3 (overridable through the PYTHON environment variable) and a local .venv folder. Reason: portable to macOS.
- S0: database path defaults to data/continuum.db relative to the project, overridable through CONTINUUM_DB. Reason: portability.
