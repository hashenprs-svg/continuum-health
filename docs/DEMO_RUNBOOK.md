# Demo runbook

NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY.

## Release 3 notes for the presenter

- Three ways to run, in order of safety: (1) release 3 offline, the default: `./run.sh`, modes read "Recorded extraction" and "Offline workflow assistance"; (2) release 3 with live Claude, only after LIVE_AI_SETUP.md has been completed and `scripts/live_eval.py` has passed on this Mac; (3) the qualified offline fallback, tag `qualified-q2`, from `continuum-source-af14272.zip`, started the same way with `./run.sh`.
- The mode chip in the top bar and the CONTINUUM Intelligence panel always show the mode the server is actually in. Say which mode you are in.
- "Presentation view" in the top bar enlarges type for a 1080p Zoom share and changes nothing in the case.
- Demo controls are in the left rail under "Demo controls (synthetic)".
- Beat 6 can be read from the caption on the Blast radius screen. Selecting a node explains it in one sentence.
- Optional eighth beat, about 10 seconds: in CONTINUUM Intelligence press "Why did other packages remain unchanged?". The answer is computed from recorded state; in offline mode no model is involved, and the panel says so.
- Scripted run of the seven beats through the real interface: 4.59 s at machine speed, no narration (source: screenshots/rehearsal.json). Spoken timing has not been measured: rehearse aloud with a stopwatch.
- Guest visitors use the separate instance on port 8001 (GUEST_ACCESS.md). Never tunnel port 8000.

## 90 second judged demo

Before the call (not on screen): `./run.sh`, then in a second terminal `.venv/bin/python scripts/demo_stage.py http://127.0.0.1:8000`. This resets the demo and, through the real API, captures the synthetic summary, bulk accepts the three allowlisted administrative values, confirms every other supported value individually except heart rate, and leaves the unsupported allergy candidate held. Sign in as the referrer (Dr Mira Castellan) in the browser. Every screen then shows real state from real operations. To rehearse the whole sequence without a browser: `.venv/bin/python scripts/demo_stage.py http://127.0.0.1:8000 beats` (then stage again before the call).

| Time | Beat, what to click | What to say |
| :- | :- | :- |
| 0 to 12 s | 1. Capture and review tab: source beside candidates. On Observation (hr) press "Confirm value" | "Captured once. Each value is tied to the words it came from, and clinical values are confirmed one at a time, because text in the source is not the same as the right meaning." |
| 12 to 25 s | 2. Packages and release: allergy missing, listed once for two teams. Capture and review: on the held allergy candidate press "Enter manual value", type Penicillin, rash, reported by patient | "This is a recorded extraction with one deliberately faulty candidate, 'no known allergies', which is not in the source. It was held back. The gap shows once, for the two teams that need it." |
| 25 to 37 s | 3. Packages and release: three drafts ticked, press "Release ticked drafts" | "Three tailored packages, one release. Each is now available in that team's worklist." |
| 37 to 45 s | 4. Left rail, Demo controls: "Demo: recipients open and acknowledge" | "Each team acknowledges the exact version it saw. This button performs the real acknowledgements as those users and is marked as a demo control in the audit." |
| 45 to 58 s | 5. Capture and review, Reviewed information: "Correct" on ondansetron, 4 mg to 8 mg, keep "Submit as reviewed" | "A quantity was wrong. One correction, with a direct communication notice." |
| 58 to 72 s | 6. Blast radius opens on its own | "Only retrieval and receiving are stale. The coordinator is unchanged and keeps its acknowledgement." |
| 72 to 90 s | 7. Packages and release: release the two version 2 drafts. Left rail: "Demo: acknowledge, skip retrieval". Optionally "Demo: advance clock 20 min" | "Version 2 goes only where it matters. Receiving has confirmed; retrieval is outstanding, and once overdue a follow up task appears for the coordinator. Clinical acceptance still reads: not recorded in CONTINUUM." |

If the second acknowledge button is not visible, the one line equivalent is: `curl -X POST http://127.0.0.1:8000/api/demo/recipients-ack -H 'content-type: application/json' -b <referrer session cookie> -d '{"skip": ["retrieval"]}'`. Using the button is simpler.

## Full eight step runbook

## Before the pitch

- Python 3.11 or later must be installed. On the Mac the default `python3` is 3.9.6, so if run.sh says no suitable Python was found, run `brew install python@3.12` and rerun.
- Start: `./run.sh` then open http://127.0.0.1:8000
- Reset to a clean demo: the "Demo: reset data" control in the left rail, or `curl -X POST http://127.0.0.1:8000/api/demo/reset`, or stop the app and run `./run.sh` again (it reseeds).
- Rehearse without a browser: `.venv/bin/python scripts/demo_walkthrough.py http://127.0.0.1:8000` (resets the data, then runs all eight steps).
- Use four browser windows (or one normal and three private windows) so each demo account keeps its own session. The page refreshes every 2 seconds.

## The eight steps

| Step | Who, what to click | What to say (one line) |
| :- | :- | :- |
| 1 | Referrer: Capture and review, "Load synthetic summary", "Capture and propose", then "Accept low risk administrative fields only", then "Confirm value" on each clinical and identity candidate | "Captured once. Every candidate is tied to the exact words it came from; clinical values are confirmed one at a time, and the deliberately faulty allergy candidate in the recorded extraction is held back." |
| 2 | Referrer: Reject the unsupported allergy candidate, "Add a value manually" with property allergy | "Allergy was missing for two teams, listed once. Only those two drafts changed; the coordinator never asked for it." |
| 3 | Referrer: Packages and release, "Release ticked drafts". Each recipient: "Acknowledge version 1" | "One release, three tailored packages. Each team acknowledges the exact version it saw." |
| 4 | Referrer: Reviewed information, "Correct" on ondansetron, change 4 mg to 8 mg, keep "Submit as reviewed". The Blast radius tab opens | "Only retrieval and receiving go stale, with a direct communication notice. The coordinator keeps its acknowledgement because nothing it holds changed." |
| 5 | Referrer: release the two drafts. Receiving: "Acknowledge version 2". Retrieval: do nothing | "Version 2 goes only to the affected teams. Receiving has confirmed it; retrieval has not." |
| 6 | Left rail: "Demo: advance clock 20 min" | "Retrieval's acknowledgement is now overdue on the referrer and coordinator screens, and a follow up task appears for the coordinator. Nothing is reassigned." |
| 7 | Referrer: "Correct" next of kin phone (0491 570 006 to 0491 570 156) | "An allowlisted administrative field: only the two packages that hold it are reissued automatically, and the policy is named as the actor." |
| 8 | Any role: Receipt on a package; Referrer: Receipt and audit, "Load audit", "Verify hash chain" | "Every value has lineage back to its source words or to a named person. Clinical acceptance still reads: not recorded in CONTINUUM." |

## Offline fallback

Everything runs with no network: the recorded extraction fixture (labelled "Recorded extraction") and the rule extractor need no key. If the browser misbehaves, run `.venv/bin/python scripts/demo_walkthrough.py` in a terminal and narrate its eight printed lines.

## Likely judge questions

1. **What is new compared with existing referral systems?** Referral systems move a document. CONTINUUM tracks which recipient holds which version of each piece of information, so a correction reaches exactly the people holding the old value, and everyone else keeps their acknowledgement. The prototype shows this on synthetic data; we have not compared it against a specific product.
2. **How does this avoid becoming another approval bottleneck?** Review happens once per piece of information, not once per package; one release covers every package. Warnings travel with no approval: anyone on the case can raise a dispute and affected teams see it on their next refresh. Only new clinical values need an authorised release, and allowlisted administrative fields can be reissued by a named policy.
3. **What happens when the information itself is wrong?** The span check only proves the words are in the source, not that they are right, and we say so on screen ("Text found in source"). Negation, timing and attribution errors need the clinician's review. When a value is wrong later, a dispute or correction marks exactly the affected packages stale, keeps the last known value visible with a warning, and requires direct communication through the existing escalation process.
