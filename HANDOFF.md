# Handoff

State at the end of S6. Resume from PROJECT_STATE.md.

## What works (each backed by a test or a recorded run)

- Transfer workflow end to end: capture, recorded or rule extraction with span checks, single review pass, three recipient packages, one release action, open and acknowledge by hash, correction and dispute with selective invalidation, reissue of only affected packages, overdue acknowledgement follow up task, allowlisted administrative auto release, evidence receipts, hash chained audit with verification, explicit attestation only by the receiving role.
- Interface for referrer, coordinator, retrieval and receiving with blast radius view, receipt and audit panels, polling every 2 seconds and a connection lost bar.
- Oracle property test and hand specified expected output tests.
- Credential example and minimal protocol example on the same core.
- Live Anthropic extractor implemented, gated behind ANTHROPIC_API_KEY and CONTINUUM_ALLOW_LIVE_AI=1, tested with mocked HTTP only.

## Start and rehearse

```
./run.sh                                                              # http://127.0.0.1:8000
.venv/bin/python scripts/demo_walkthrough.py http://127.0.0.1:8000    # resets demo data, runs the 8 steps
```

On the Mac, install Python 3.11 or later first if needed: `brew install python@3.12`.

## Archives

- dist/continuum-source.zip (git archive of the final commit)
- dist/continuum.bundle (full history; clone with `git clone continuum.bundle continuum`)
dist/ is ignored by Git.

## Known limitations

- Policy changes mark every package on that policy stale, even when a package's visible content is unchanged (literal reading of directive section 6).
- Draft compile and invalidation are synchronous inside each request; fine for one case, untested at scale.
- Demo login has no passwords. Sessions are not bound to a device.
- The span check proves textual support only (see ASSUMPTIONS.md).
- macOS run not verified in the build workspace.

## Exact next action

Rehearse DEMO_RUNBOOK.md on the founder's Mac. If anything fails, run `python -m pytest -q tests` there and record the result in TEST_RESULTS.md.
