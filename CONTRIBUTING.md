# Contributing to CONTINUUM

Thank you for helping. CONTINUUM is a non-clinical prototype built by Team AJAX for Hacks of Kindness 2026. Every change must keep it safe to demonstrate.

## Ground rules

1. **Synthetic data only.** Never commit, paste or upload real patient, clinician or hospital information, including in issues and pull requests.
2. **No secrets.** API keys live in your server environment or the macOS Keychain only (see `docs/LIVE_AI_SETUP.md`). Never commit `.env` files, databases or `guest_site_config.json`.
3. **No clinical advice.** Do not add diagnosis, prescribing, dosing, triage, treatment, risk scoring or automated clinical acceptance.
4. **Keep the safety invariants.** Read `docs/SECURITY_INVARIANTS.md`. A change that weakens one needs an issue, a team discussion and a test.
5. **Status words must match recorded events.** Do not describe availability in a worklist as anything more, and do not overstate how quickly updates appear (the page refreshes every 2 seconds). `scripts/check_text.py` checks this.
6. **Protect the judging release.** Tags `v0.1.0` to `v0.3.0` and the locked `judging` branch are never changed.

## Workflow

1. Pick or open an issue (bug, feature proposal or research question) and assign yourself, so work is not duplicated.
2. Create a branch from `main`: `feature/<short-name>`, `fix/<short-name>`, `docs/<short-name>` or `research/<short-name>`.
3. Make small, focused commits.
4. Run the checks locally:
   ```bash
   ./run.sh                                   # first time: creates .venv
   .venv/bin/python -m pytest -q tests
   .venv/bin/python scripts/demo_walkthrough.py
   .venv/bin/python scripts/check_text.py
   ```
5. Open a pull request into `main` using the template. The Tests workflow must pass and one teammate must approve.
6. The author merges after approval. Prefer "Squash and merge".

Nobody pushes directly to `main`.

## Ownership

| Area | Paths | Owner |
|:-|:-|:-|
| Engine | `continuum/core`, `tests/test_core*`, `tests/test_expected*`, `tests/test_oracle*` | Assigned in the issue |
| Application and intelligence | `continuum/app/*.py`, `scripts`, related tests | Assigned in the issue |
| Interface | `continuum/app/static`, `docs/DESIGN_SYSTEM.md`, `tests/test_browser.py` | Assigned in the issue |
| Storytelling website | `website/` | Website owner |
| Evidence and docs | `docs`, `evidence.json`, `README.md` | Assigned in the issue |

The person assigned to an issue owns the change until it merges. Ask before editing files that another open pull request is changing.

## Evidence

If your change affects measured results, regenerate them with `.venv/bin/python -m continuum.eval` after committing your code, then commit `evidence.json` and `docs/EVALUATION.md` on their own. Never edit figures by hand, and never present a modelled or mock tested result as measured.

## Questions

Open a research question issue, or ask in the team channel.
