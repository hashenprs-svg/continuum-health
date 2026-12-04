# Demo runbook

NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY.

## Before the pitch

- Python 3.11 or later must be installed. On the Mac the default `python3` is 3.9.6, so if run.sh says no suitable Python was found, run `brew install python@3.12` and rerun.
- Start: `./run.sh` then open http://127.0.0.1:8000
- Reset to a clean demo: the "Reset demo" button in the header, or `curl -X POST http://127.0.0.1:8000/api/demo/reset`, or stop the app and run `./run.sh` again (it reseeds).
- Rehearse without a browser: `.venv/bin/python scripts/demo_walkthrough.py http://127.0.0.1:8000` (resets the data, then runs all eight steps).
- Use four browser windows (or one normal and three private windows) so each demo account keeps its own session. The page refreshes every 2 seconds.

## The eight steps

| Step | Who, what to click | What to say (one line) |
| :- | :- | :- |
| 1 | Referrer: Capture and review, "Load synthetic summary", "Capture and propose", then "Accept all with text found in source" | "Captured once. Every candidate is tied to the exact words it came from, and the one the extractor made up about allergies is held back." |
| 2 | Referrer: Reject the unsupported allergy candidate, "Add a value manually" with property allergy | "Allergy was missing for two teams, listed once. Only those two drafts changed; the coordinator never asked for it." |
| 3 | Referrer: Packages and release, "Release ticked drafts". Each recipient: "Acknowledge version 1" | "One release, three tailored packages. Each team acknowledges the exact version it saw." |
| 4 | Referrer: Reviewed information, "Correct" on ondansetron, change 4 mg to 8 mg, keep "Submit as reviewed". The Blast radius tab opens | "Only retrieval and receiving go stale, with a direct communication notice. The coordinator keeps its acknowledgement because nothing it holds changed." |
| 5 | Referrer: release the two drafts. Receiving: "Acknowledge version 2". Retrieval: do nothing | "Version 2 goes only to the affected teams. Receiving has confirmed it; retrieval has not." |
| 6 | Header: "Advance clock 20 min" | "Retrieval's acknowledgement is now overdue on the referrer and coordinator screens, and a follow up task appears for the coordinator. Nothing is reassigned." |
| 7 | Referrer: "Correct" next of kin phone (0491 570 006 to 0491 570 156) | "An allowlisted administrative field: only the two packages that hold it are reissued automatically, and the policy is named as the actor." |
| 8 | Any role: Receipt on a package; Referrer: Receipt and audit, "Load audit", "Verify hash chain" | "Every value has lineage back to its source words or to a named person. Clinical acceptance still reads: not recorded in CONTINUUM." |

## Offline fallback

Everything runs with no network: the recorded extraction fixture (labelled "Recorded extraction") and the rule extractor need no key. If the browser misbehaves, run `.venv/bin/python scripts/demo_walkthrough.py` in a terminal and narrate its eight printed lines.

## Likely judge questions

1. **What is new compared with existing referral systems?** Referral systems move a document. CONTINUUM tracks which recipient holds which version of each piece of information, so a correction reaches exactly the people holding the old value, and everyone else keeps their acknowledgement. The prototype shows this on synthetic data; we have not compared it against a specific product.
2. **How does this avoid becoming another approval bottleneck?** Review happens once per piece of information, not once per package; one release covers every package. Warnings travel with no approval: anyone on the case can raise a dispute and affected teams see it on their next refresh. Only new clinical values need an authorised release, and allowlisted administrative fields can be reissued by a named policy.
3. **What happens when the information itself is wrong?** The span check only proves the words are in the source, not that they are right, and we say so on screen ("Text found in source"). Negation, timing and attribution errors need the clinician's review. When a value is wrong later, a dispute or correction marks exactly the affected packages stale, keeps the last known value visible with a warning, and requires direct communication through the existing escalation process.
