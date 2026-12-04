# Test results

Recorded from real runs in the build workspace (Linux, Python 3.13) on Saturday 5 December 2026. Synthetic data only.

## Full suite

Command: `python -m pytest -q tests`. Result of the final S6 run: **68 passed, 0 failed** (66 at the end of S6, plus 2 added by independent review).

| File | Tests | Covers |
| :- | -: | :- |
| tests/test_core_invariants.py | 32 | directive section 14 items, I1 to I18, I21, I23 |
| tests/test_expected_outputs.py | 10 | I22 hand specified expected outputs (each role, missing slot, disputed, expired, hidden field, multi valued slot, both demo corrections) |
| tests/test_extraction.py | 12 | I18, I19 adversarial fixtures, mocked live extractor, timeout and provider unavailable, live gating |
| tests/test_api.py | 11 | sessions, error format, I20 revocation on every read route, idempotent release, stale ack 409, full walkthrough over HTTP |
| tests/test_examples.py | 2 | credential demo, protocol example |
| tests/test_oracle_property.py | 1 | oracle property test |

## Oracle property test

Final suite run (data/oracle_last_run.json): **200 sequences, 2077 mutations checked, 0 mismatches**, 0 post operation recompile failures, 723 attempted steps skipped as not applicable or refused by an invariant. Mutation kinds: add candidate, review, reject, dispute, supersede, add with expiry or future effective time, clock advance, template change, policy visibility change, release, manual entry. Counts vary slightly between runs because identifiers are random. The oracle found one real defect during S1 (a block that becomes effective later was not tracked when the fingerprint did not change); it was fixed and the run then showed 0 mismatches.

## Demo walkthrough

`python scripts/demo_walkthrough.py`: 8 of 8 steps passed (in process). Also passed against a live uvicorn server with httpx during S3 interface checks.

## Interface checks (manual, Playwright in the build workspace)

- Referrer capture, candidate review, manual allergy entry dialog, release, coordinator acknowledgement, ondansetron correction dialog, blast radius view: completed through the page with no page errors.
- Retrieval worklist after the correction shows "Under reassessment" with the last known values and the direct communication notice.
- Network disconnection: the server was stopped while the page was open; the bar "Connection lost, showing last loaded state. Retrying every 2 seconds." became visible and the last loaded data stayed on screen.

## Text checks

`python scripts/check_text.py`: em dash characters 0, double hyphens in documents 0, over claiming wording hits 0.

## Clean extract verification (S6)

Archive `dist/continuum-source.zip` (from `git archive`) was extracted to an empty temporary directory. In that copy:

- `PORT=8799 ./run.sh` found /usr/local/bin/python3.13, created a fresh .venv, installed the pinned requirements, seeded `data/continuum.db` and served the page with the banner on 127.0.0.1:8799.
- `.venv/bin/python scripts/demo_walkthrough.py http://127.0.0.1:8799` against that server: 8 of 8 steps passed.
- `.venv/bin/python -m pytest -q tests`: 68 passed, 0 failed, 1 warning (StarletteDeprecationWarning from the FastAPI test client, harmless).
- `git bundle verify dist/continuum.bundle`: okay.

Not verified here: the macOS run itself (no Mac in the build workspace). run.sh was syntax checked and its interpreter search was exercised on Linux only.
