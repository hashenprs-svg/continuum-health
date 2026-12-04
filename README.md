# CONTINUUM Transfer

**NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY.** Team AJAX, Hacks of Kindness 2026, Melbourne. Challenge: "Nothing Stays With the Doctor".

A rural referring clinician captures a patient summary once. CONTINUUM proposes evidence linked information blocks, the clinician reviews them once, and a small reusable core (CONTINUUM Core) compiles recipient specific packages for a transfer coordinator, a retrieval team and a receiving team. Recipients acknowledge specific versions. When information is corrected or disputed, the core computes exactly which packages and recipients are affected, marks only those stale, leaves the rest untouched, prepares corrected versions for authorised release and tracks re acknowledgement. Evidence receipts and a hash chained audit trail record lineage.

## Start on macOS (Apple Silicon) or Linux

Requirements: Python 3.11 or later. The macOS system `python3` is 3.9.6, which is too old. If `./run.sh` reports that no suitable Python was found, install one with Homebrew and rerun:

```
brew install python@3.12
./run.sh
```

`run.sh` looks for python3.13, python3.12 and python3.11 on your PATH and in /opt/homebrew/bin and $HOME/.homebrew/bin, then for `uv` (it creates the environment with Python 3.12), creates `.venv`, installs the pinned `requirements.txt`, seeds the synthetic demo and starts the app at http://127.0.0.1:8000 (bound to this computer only). Use the PORT environment variable to pick another port. The database lives at `data/continuum.db` by default; set CONTINUUM_DB to move it.

## Demo walkthrough without a browser

```
.venv/bin/python scripts/demo_walkthrough.py                         # in process, fresh temporary database
.venv/bin/python scripts/demo_walkthrough.py http://127.0.0.1:8000   # against the running app (resets demo data)
```

## 90 second judged demo

```
.venv/bin/python scripts/demo_stage.py http://127.0.0.1:8000          # pre stage before the call
.venv/bin/python scripts/demo_stage.py http://127.0.0.1:8000 beats    # rehearse all seven beats
```

See the top of DEMO_RUNBOOK.md. To check an Anthropic key without spending: `.venv/bin/python scripts/check_live_ai.py` (models list only).

## Tests and evaluation

```
.venv/bin/python -m pytest -q tests
.venv/bin/python -m continuum.eval          # rewrites EVALUATION.md and evidence.json from real runs
.venv/bin/python examples/credential_demo.py
.venv/bin/python examples/protocol_demo.py
```

No API key is needed. The live Anthropic extractor stays disabled unless both ANTHROPIC_API_KEY and CONTINUUM_ALLOW_LIVE_AI=1 are set; it is tested with mocked HTTP only.

## Where to look

- `continuum/core`: the library (schema, compiler and invalidation, operations, read models). No web code, no model calls, no hospital knowledge.
- `continuum/app`: FastAPI routes, synthetic transfer templates and policy, extractors, seed, and the single page interface in `static/`.
- `tests`: invariant, oracle, hand specified expected output, extraction, API and example tests.
- Harness files: PROJECT_STATE.md (resume point), DEMO_RUNBOOK.md, ARCHITECTURE.md, SECURITY_INVARIANTS.md, TEST_RESULTS.md, EVALUATION.md, BUSINESS_EVIDENCE.md, HANDOFF.md.

Nothing here is treatment advice, diagnosis, triage or risk scoring. CONTINUUM never dispatches a transfer, never records clinical acceptance on its own and never implies transfer of care.
