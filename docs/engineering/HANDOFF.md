# Handoff

NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY.

## Release 3: start here

1. Read PROJECT_STATE.md (top section), then RELEASE_3_PLAN.md for contracts, R3_INTELLIGENCE_NOTES.md and R3_EXPERIENCE_NOTES.md for detail.
2. Run: `./run.sh` (primary, port 8000). Guests: `./run_guest.sh` (port 8001) and GUEST_ACCESS.md. Live Claude: LIVE_AI_SETUP.md.
3. Verify: `.venv/bin/python -m pytest -q tests`, `.venv/bin/python scripts/demo_walkthrough.py`, `.venv/bin/python scripts/demo_stage.py`.
4. First things still to do on the Mac: live model check and bounded live evaluation, tunnel test, spoken rehearsal.

## Earlier handoff (qualified release)


State at the end of S6. Resume from PROJECT_STATE.md.

## What works (each backed by a test or a recorded run)

- Transfer workflow end to end: capture, recorded or rule extraction with span checks, single review pass, three recipient packages, one release action, open and acknowledge by hash, correction and dispute with selective invalidation, reissue of only affected packages, overdue acknowledgement follow up task, allowlisted administrative auto release, evidence receipts, hash chained audit with verification, explicit attestation only by the receiving role.
- Interface for referrer, coordinator, retrieval and receiving with blast radius view, receipt and audit panels, polling every 2 seconds and a connection lost bar.
- Oracle property test and hand specified expected output tests.
- Credential example and minimal protocol example on the same core.
- Live Anthropic extractor implemented, gated behind ANTHROPIC_API_KEY and CONTINUUM_ALLOW_LIVE_AI=1, tested with mocked HTTP only.

## Added in Q1 final qualification

- I25: clinical and identity values are confirmed one at a time (confirm_meaning); bulk accept covers only the policy's allowlisted administrative fields.
- Task references are checked to stay within their case (item G).
- `scripts/demo_stage.py` pre stages the 90 second judged demo; header buttons "Demo: recipients open and acknowledge" and "Demo: acknowledge, skip retrieval" perform real acknowledgements as the recipients, marked via demo_control.
- `scripts/check_live_ai.py` checks a key against the models list only (no paid request). Not run against the network in the build.
- `python -m continuum.eval` writes evidence.json with measured and modelled sections kept apart.

## Start and rehearse

```
./run.sh                                                              # http://127.0.0.1:8000
.venv/bin/python scripts/demo_walkthrough.py http://127.0.0.1:8000    # resets demo data, runs the 8 steps
```

On the Mac, install Python 3.11 or later first if needed: `brew install python@3.12`.

## Archives

- dist/ was built at S6 and is stale after Q1. The coordinator rebuilds it after review.
- dist/continuum-source.zip (git archive)
- dist/continuum.bundle (full history; clone with `git clone continuum.bundle continuum`)
dist/ is ignored by Git.

## Known limitations

- Policy changes mark every package on that policy stale, even when a package's visible content is unchanged (literal reading of directive section 6).
- Draft compile and invalidation are synchronous inside each request; fine for one case, untested at scale.
- Demo login has no passwords. Sessions are not bound to a device.
- The span check proves textual support only (see ASSUMPTIONS.md).
- macOS run not verified in the build workspace.

## Exact next action

Coordinator export, then rehearse the 90 second demo in DEMO_RUNBOOK.md on the founder's Mac. If anything fails, run `python -m pytest -q tests` there and record the result in TEST_RESULTS.md.
