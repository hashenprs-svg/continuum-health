# Project state

NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY.

## Release 3 (branch release-3), 5 December 2026

- Tests: 144 passed, 0 failed, 1 skipped (`python -m pytest -q tests`; the skipped test only captures screenshots and runs with CONTINUUM_SCREENSHOTS=1). Breakdown by origin: 89 from the qualified release, 32 intelligence and review, 15 guest, 8 browser.
- Fallbacks kept: tag `qualified-q2` = af14272 (89 tests, offline), tag `baseline-s6` = d531444. Archives and bundles of both are stored outside the repository.
- Done: live Claude provider (mock tested only), model discovery, budget guard, structured extraction, bounded assistant with offline mode, redesigned interface, blast radius visualisation, presentation view, isolated guest instance on port 8001, tunnel scripts, evidence export.
- Not done, needs the founder's Mac: any real model call (LIVE_AI_SETUP.md, then scripts/live_eval.py); a real Cloudflare tunnel (GUEST_ACCESS.md); a spoken rehearsal with a stopwatch; running anything on macOS.
- Cut: bounded live AI for guests (live Claude is impossible in guest mode); independent external design critique (integrator reviewed screenshots).
- Known defects and limits: keyword boundary screen is a limited safeguard; free text assistant questions map to fixed intents only; long names are truncated in the top bar; no screen reader testing; any policy change marks every package on that policy stale; demo login has no passwords.
- Next executable action: on the Mac, unzip the release 3 archive, `./run.sh`, then `.venv/bin/python scripts/demo_stage.py http://127.0.0.1:8000 beats`.

## Earlier state (qualified release, af14272)


- Completed: stages S0 to S6 (tag baseline-s6), coordinator review commit d531444, and Q1 final qualification (items A to G).
- Git commit: the "Q1: final qualification" commit (`git log -1`). dist/ archives were NOT rebuilt in Q1; the coordinator does the export.
- Test counts: 89 passed, 0 failed (`python -m pytest -q tests`, recorded in evidence.json).
- Oracle: 200 sequences, 2077 mutations, 0 mismatches (evidence.json).
- Walkthrough: 8 of 8 steps (3 bulk accepted, 20 individual confirmations). Staged judged demo: 7 of 7 beats.
- Text check: run `python scripts/check_text.py` (0 at the Q1 commit).
- Known defects: none failing. Item B found no defect. Limitations in HANDOFF.md.
- Unresolved assumptions: ASSUMPTIONS.md.
- Next executable action: coordinator export (zip and bundle) and Mac rehearsal of the 90 second demo in DEMO_RUNBOOK.md.
