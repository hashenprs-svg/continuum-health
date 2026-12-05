# Test results

Synthetic data only. The current release is release 3 (v0.3.0). Its figures come from `evidence.json`, which `python -m continuum.eval` generates from real runs; if this page and `evidence.json` ever differ, `evidence.json` is right. Release 2 results are kept at the end as history and are not current.

| Release | Tests passed | Oracle mutations checked | Oracle mismatches |
| :- | -: | -: | -: |
| 3 (current) | 144, with 1 skipped | 2079 | 0 |
| 2 (history, tag `qualified-q2`) | 89 | 2077 | 0 |

## Release 3 (current)

Recorded from runs in a Linux cloud workspace (Linux x86_64, Python 3.13) on Saturday 5 December 2026.

### Full suite

Command: `python -m pytest -q tests`. Result recorded by `python -m continuum.eval` in evidence.json (measured.tests): **144 passed, 0 failed, 1 skipped**. 145 tests are collected. The skipped test captures the screenshot set and runs only with `CONTINUUM_SCREENSHOTS=1`.

The 8 browser tests need Playwright and Chromium, which are not in `requirements.txt`. Where they are not installed those tests skip and the suite reports 136 passed, 9 skipped. The Tests workflow on GitHub Actions installs both and fails if the browser tests are skipped, so a green run there means the browser tests ran. To run them locally: `.venv/bin/python -m pip install playwright==1.63.0`, then `.venv/bin/python -m playwright install chromium`.

| File | Tests | Covers |
| :- | -: | :- |
| tests/test_core_invariants.py | 32 | directive section 14 items, I1 to I18, I21, I23 |
| tests/test_intelligence.py | 31 | mocked transport only: model discovery and selection, structured output and its fallback, malformed output, timeout, provider unavailable, prompt injection, budget and request caps, mode labels, permission isolation, cross case leakage, read only behaviour, offline fallback, streaming |
| tests/test_qualification.py | 16 | I25 clinical review (including 4 parametrised adversarial fixtures), administrative path isolation (item B), task case check (item G) |
| tests/test_guest.py | 15 | guest sandboxes, all in process: lifetime, cross sandbox isolation, judging database untouched, CSRF and Origin, rate limits, sandbox cap, disabled routes, security headers, live AI off for guests |
| tests/test_api.py | 12 | sessions, error format, I20 revocation on every read route, audit detail withholding, demo control limits, idempotent release, stale ack 409, full walkthrough over HTTP |
| tests/test_extraction.py | 12 | I18, I19 adversarial fixtures, mocked live extractor, timeout and provider unavailable, live gating |
| tests/test_expected_outputs.py | 10 | I22 hand specified expected outputs |
| tests/test_browser.py | 9 (8 run, 1 skipped) | seven beat demo through the real interface, status labels and roles, small viewport, intelligence panel, guest welcome, start, end, expiry, rate limit and CSRF |
| tests/test_demo_and_evidence.py | 5 | staged 90 second demo beats over HTTP, demo acknowledge control, live AI readiness check with mocked HTTP, evidence.json keys |
| tests/test_examples.py | 2 | credential demo, protocol example |
| tests/test_oracle_property.py | 1 | oracle property test, run twice to confirm identical counts |

### Oracle property test

Eval run (evidence.json, measured.oracle): **200 sequences, 2079 mutations checked, 0 mismatches**, 0 post operation recompile failures, 721 skipped steps.

Counts are reproducible. The harness uses a fixed seed and takes every random choice from rows in an order that does not depend on the random identifiers, and the test runs the harness twice and requires identical counts. Before this change the same seed gave slightly different counts on each run (2074 in the earlier release 3 evidence, 2077 and 2079 on re-runs), because the draft chosen for release depended on identifier order. The mismatch count was 0 in every one of those runs. The engine itself was not changed.

### Demo walkthrough and staged demo

`python scripts/demo_walkthrough.py`: 8 of 8 steps passed (in process). `python scripts/demo_stage.py`: 7 of 7 beats passed (in process). Both also run in the Tests workflow.

### Integrator notes (5 December 2026)

- New test files in release 3: tests/test_intelligence.py (31), tests/test_guest.py (15), tests/test_browser.py (8 run, 1 skipped), plus 1 added to tests/test_api.py.
- Live Claude: mocked transport only. No real request was made. Not claimed as working.
- Guest mode: in process tests plus one real server start on 127.0.0.1 in guest mode driven by a browser (welcome, staged start, sign in). No tunnel was run.
- Browser run of the merged build: primary and guest modes, no page errors; the only console message is the expected 401 from the signed out check.
- Scripted seven beat run through the interface: 5.06 s at machine speed in the committed screenshots/rehearsal.json. The browser tests rewrite that file on every run. Not a spoken rehearsal.

### Text checks

`python scripts/check_text.py`: em dash characters 0, double hyphens in documents 0, over claiming wording hits 0.

## Release 2 qualification (history, not current)

Everything below this heading describes release 2 (tag `qualified-q2`) and the S6 baseline before it. It is kept unchanged as a record. The figures here, including 89 tests and 2077 mutations, are not the current results.

Recorded from real runs in the build workspace (Linux, Python 3.13) on Saturday 5 December 2026. Synthetic data only.

### Full suite (Q1 final qualification)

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

### Oracle property test

Eval run (evidence.json, measured.oracle): **200 sequences, 2077 mutations checked, 0 mismatches**, 0 post operation recompile failures, 723 skipped steps. A separate full suite run (data/oracle_last_run.json) recorded 200 sequences, 2075 mutations, 0 mismatches. Counts vary slightly between runs because identifiers are random. The oracle found one real defect during S1; it was fixed.

### Item B findings

No defect found. A correction keeps the property and item of the block it supersedes (no API field can redirect it; the database trigger also forbids it). Auto release did not fire when a clinical correction, a clinical dispute or a clinical conflict was pending on the same package; the administrative change waited with the clinical change for authorised release, and the released version still held the old clinical value. Users without the correct permission were refused; a role given correct without review could only propose a candidate, which never auto released.

### Demo walkthrough

`python scripts/demo_walkthrough.py`: 8 of 8 steps passed (in process). Step 1 now bulk accepts 3 allowlisted administrative values and confirms 20 clinical and identity values individually through the review route. `python scripts/demo_stage.py`: 7 of 7 beats passed (in process). Also passed against a live uvicorn server with httpx during S3 interface checks.

### Interface checks (manual, Playwright in the build workspace)

- Referrer capture, candidate review, manual allergy entry dialog, release, coordinator acknowledgement, ondansetron correction dialog, blast radius view: completed through the page with no page errors.
- Retrieval worklist after the correction shows "Under reassessment" with the last known values and the direct communication notice.
- Network disconnection: the server was stopped while the page was open; the bar "Connection lost, showing last loaded state. Retrying every 2 seconds." became visible and the last loaded data stayed on screen.

### Text checks

`python scripts/check_text.py`: em dash characters 0, double hyphens in documents 0, over claiming wording hits 0.

### Clean extract verification (S6)

Archive `dist/continuum-source.zip` (from `git archive`) was extracted to an empty temporary directory. In that copy:

- `PORT=8799 ./run.sh` found /usr/local/bin/python3.13, created a fresh .venv, installed the pinned requirements, seeded `data/continuum.db` and served the page with the banner on 127.0.0.1:8799.
- `.venv/bin/python scripts/demo_walkthrough.py http://127.0.0.1:8799` against that server: 8 of 8 steps passed.
- `.venv/bin/python -m pytest -q tests`: 68 passed, 0 failed, 1 warning (StarletteDeprecationWarning from the FastAPI test client, harmless).
- `git bundle verify dist/continuum.bundle`: okay.

Not verified here: the macOS run itself (no Mac in the build workspace). run.sh was syntax checked and its interpreter search was exercised on Linux only.
