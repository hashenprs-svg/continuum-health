# Test results

Recorded from real runs in the build workspace (Linux, Python 3.13) on Saturday 5 December 2026. Synthetic data only.

## Full suite (Q1 final qualification)

Command: `python -m pytest -q tests`. Result recorded by `python -m continuum.eval` in evidence.json: **89 passed, 0 failed**. The S6 baseline was 66 passed (tag baseline-s6, plus 2 review tests in d531444).

| File | Tests | Covers |
| :- | -: | :- |
| tests/test_core_invariants.py | 32 | directive section 14 items, I1 to I18, I21, I23 |
| tests/test_qualification.py | 16 | I25 clinical review (including 4 parametrised adversarial fixtures), administrative path isolation (item B), task case check (item G) |
| tests/test_api.py | 11 | sessions, error format, I20 revocation on every read route, audit detail withholding, demo control limits, idempotent release, stale ack 409, full walkthrough over HTTP |
| tests/test_expected_outputs.py | 10 | I22 hand specified expected outputs |
| tests/test_extraction.py | 12 | I18, I19 adversarial fixtures, mocked live extractor, timeout and provider unavailable, live gating |
| tests/test_demo_and_evidence.py | 5 | staged 90 second demo beats over HTTP, demo acknowledge control, live AI readiness check with mocked HTTP, evidence.json keys |
| tests/test_examples.py | 2 | credential demo, protocol example |
| tests/test_oracle_property.py | 1 | oracle property test |

## Oracle property test

Eval run (evidence.json, measured.oracle): **200 sequences, 2077 mutations checked, 0 mismatches**, 0 post operation recompile failures, 723 skipped steps. A separate full suite run (data/oracle_last_run.json) recorded 200 sequences, 2075 mutations, 0 mismatches. Counts vary slightly between runs because identifiers are random. The oracle found one real defect during S1; it was fixed.

## Item B findings

No defect found. A correction keeps the property and item of the block it supersedes (no API field can redirect it; the database trigger also forbids it). Auto release did not fire when a clinical correction, a clinical dispute or a clinical conflict was pending on the same package; the administrative change waited with the clinical change for authorised release, and the released version still held the old clinical value. Users without the correct permission were refused; a role given correct without review could only propose a candidate, which never auto released.

## Demo walkthrough

`python scripts/demo_walkthrough.py`: 8 of 8 steps passed (in process). Step 1 now bulk accepts 3 allowlisted administrative values and confirms 20 clinical and identity values individually through the review route. `python scripts/demo_stage.py`: 7 of 7 beats passed (in process). Also passed against a live uvicorn server with httpx during S3 interface checks.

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

## Release 3 results (integrator run, Linux cloud workspace, 5 December 2026)

- `python -m pytest -q tests`: 144 passed, 0 failed, 1 skipped.
- New files: tests/test_intelligence.py (31), tests/test_guest.py (15), tests/test_browser.py (8 run, 1 skipped), plus 1 added to tests/test_api.py.
- Live Claude: mocked transport only. No real request was made. Not claimed as working.
- Guest mode: in process tests plus one real server start on 127.0.0.1 in guest mode driven by a browser (welcome, staged start, sign in). No tunnel was run.
- Browser run of the merged build: primary and guest modes, no page errors; the only console message is the expected 401 from the signed out check.
- Scripted seven beat run: 4.59 s at machine speed (screenshots/rehearsal.json). Not a spoken rehearsal.
