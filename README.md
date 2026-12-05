# CONTINUUM | Team AJAX

**NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY.** Hacks of Kindness 2026, Melbourne.

An evidence-linked information continuity engine. Capture once, review source-linked facts, compile role-specific transfer packages, preserve human accountability, track version acknowledgements and selectively invalidate affected packages after a correction. The companion credentialling and protocol examples are synthetic executable demonstrations, not deployed healthcare services.

## Live snapshot (5 December 2026)

This branch captures the application source actually running on port 8000 (Release 3, `426c18ff11a41dc0c5b620dffba5570b3724ed36`) and the approved storytelling website actually running on port 8080. The 68 application source, startup, fixture, test and evidence files are byte-identical to that release. `SNAPSHOT_MANIFEST.json` records source hashes. The website assets and presentation content are preserved; its temporary guest address is cleared, and local launcher paths are made relative to this checkout. Historical storytelling evidence is intentionally distinct from the newer application release evidence. No private database or credentials are included. This is not a merge of any pending pull request.

## Reproduce on a clean machine

Requirements: Python 3.11 or later (Python 3.12 recommended), Git, and optionally Node.js for website tests. On macOS install Python 3.12 if needed. The first run installs pinned Python dependencies into a local virtual environment; the demonstration itself does not require an API key or internet connection after dependencies are installed.

```sh
git clone --branch live-snapshot-5dec https://github.com/hashenprs-svg/continuum-health.git
cd continuum-health
CONTINUUM_ALLOW_LIVE_AI=0 ./run.sh
```

Open http://127.0.0.1:8000. The app binds to loopback and seeds a fresh synthetic database under `data/`. Never point it at a real clinical database. To choose a different unused local port, set `PORT` before running. On a machine already running CONTINUUM, do not reuse its port or database; use a new checkout and unused `PORT`.

In a separate terminal, from this checkout:

```sh
cd website
python3 -B tools/serve.py --mode local --port 8080 --instance local-demo
```

Open http://127.0.0.1:8080. Explore, business/impact (`business.html`), and judging presentation (`presentation.html`) are available. The local Workspace button links to port 8000. Read `website/README.md` for optional public distribution and isolated guest sharing. Never tunnel the judging application or the development directory. Guest mode uses the separate `run_guest.sh` on port 8001 and synthetic-only sandboxes with live AI disabled.

## Suggested demonstration

1. Sign in as the simulated referring clinician. Use the included fictional summary, propose evidence-linked blocks and individually review clinical and identity information.
2. Compile role-specific packages and release reviewed drafts. Switch to a simulated recipient to open and acknowledge an exact version.
3. Correct a reviewed fact. Inspect the blast radius, preserved unrelated acknowledgement, updated drafts and audit receipts. Required clinical decisions and calls remain human.

See [the detailed app demo runbook](docs/DEMO_RUNBOOK.md). The following commands run against temporary in-process synthetic databases; they do not reset any currently running application:

```sh
.venv/bin/python scripts/demo_walkthrough.py
.venv/bin/python scripts/demo_stage.py
.venv/bin/python examples/credential_demo.py
.venv/bin/python examples/protocol_demo.py
.venv/bin/python -m pytest -q tests
```

Optional browser tests require Playwright and Chromium: `python -m pip install playwright==1.63.0` in the virtual environment and `python -m playwright install chromium`. Browser tests may skip when these are unavailable. See [historical release test results](docs/TEST_RESULTS.md), [architecture](docs/ARCHITECTURE.md), [security invariants](docs/SECURITY_INVARIANTS.md) and [guest access](docs/GUEST_ACCESS.md). Website regression instructions are in `website/README.md`.

## Safety

No diagnosis, treatment recommendations, automatic clinical acceptance, dispatch, real patient information or clinical validation. The prototype is not a substitute for local authorised policies or required calls. All forecasts are illustrative. Review the [security policy](SECURITY.md) and [licensing status](docs/LICENSING.md) before reuse.
