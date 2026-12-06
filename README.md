<div align="center">

# CONTINUUM

**Capture once. Reuse responsibly. Adapt to context. Preserve accountability.**

An evidence-linked information continuity engine for healthcare, developed by Team AJAX at Hacks of Kindness 2026, Melbourne.

`NON-CLINICAL PROTOTYPE` · `SYNTHETIC DATA ONLY` · `LOCAL FIRST` · `OFFLINE BY DEFAULT`

![Blast radius view after a medication quantity correction](screenshots/desktop_referrer_blast.png)

</div>

> CONTINUUM is a hackathon prototype. It is not a medical device, has no clinical validation, and must never be used with real patient information. It does not diagnose, prescribe, triage, dispatch transfers or record clinical acceptance.

## Contents

1. [The challenge](#the-challenge)
2. [Our hypothesis](#our-hypothesis)
3. [How the engine works](#how-the-engine-works)
4. [CONTINUUM Transfer: the patient transfer MVP](#continuum-transfer-the-patient-transfer-mvp)
5. [Blast radius and selective invalidation](#blast-radius-and-selective-invalidation)
6. [Credentialling and protocol companion demonstrations](#credentialling-and-protocol-companion-demonstrations)
7. [CONTINUUM Intelligence](#continuum-intelligence)
8. [Screenshots](#screenshots)
9. [Install and run](#install-and-run)
10. [Tests and reproducible evidence](#tests-and-reproducible-evidence)
11. [Clinical safety boundaries and known limitations](#clinical-safety-boundaries-and-known-limitations)
12. [Repository map](#repository-map)
13. [Team AJAX and acknowledgements](#team-ajax-and-acknowledgements)
14. [Licence](#licence)

## The challenge

**"Nothing Stays With the Doctor"**, set by challenge owner Dr Anu G, a medical doctor who has worked across more than 30 Australian healthcare facilities.

> How might we use AI to solve any one of three problems that take up a rural doctor's time: credentialling, finding the right hospital protocol, and arranging a patient transfer?

From the challenge owner's own experience (personal observations, not national averages):

| Problem | What it costs the doctor |
|:-|:-|
| **Credentialling** | 3 to 5 hours of paperwork, and about 2 to 4 weeks for approval, at each individual hospital |
| **Finding the right protocol** | One hospital held more than 1,000 PDF clinical protocols, fragmented across separate documents |
| **Arranging a patient transfer** | Five to eight telephone calls for one transfer, repeating the same patient information to each party |

The challenge owner's longer term vision is to capture information once and reuse it everywhere.

## Our hypothesis

Most approaches treat these as three separate products: a credential wallet, a protocol chatbot, a handover assistant. We think they share one underlying cause:

> **Information loses its operational usefulness when it moves between institutional, temporal, professional or organisational contexts.** So it is collected, interpreted, checked and communicated again, by hand, every time it moves.

CONTINUUM is one reusable engine for that discontinuity rather than three applications. It treats information as typed, versioned evidence; compiles context specific outputs from it; knows exactly which outputs depend on which evidence; and tracks who has opened, acknowledged and taken responsibility for each version.

This is a proposed architectural contribution, tested here on synthetic cases. It is not a proven clinical improvement.

## How the engine works

```
                 ┌──────────────────────────┐
  summary  ───▶  │  ingest + extract        │  AI or rules propose candidates
  (once)         │  (candidates + spans)    │  exact quote and offsets in the source
                 └────────────┬─────────────┘
                              ▼
                 ┌──────────────────────────┐
                 │  human review            │  clinical values confirmed one at a time
                 │  (block revisions)       │  allowlisted admin fields in bulk
                 └────────────┬─────────────┘
                              ▼
   requirement   ┌──────────────────────────┐   permission
   templates ──▶ │  compile(case, role)     │ ◀── policy
                 │  records every read,     │
                 │  including absent fields │
                 └────────────┬─────────────┘
              ┌───────────────┼───────────────┐
              ▼               ▼               ▼
        coordinator       retrieval        receiving       recipient-specific packages
         package          package          package         each with an evidence receipt
              │               │               │
              ▼               ▼               ▼
         release ▶ available ▶ opened ▶ acknowledged (bound to one version by hash)
```

**CONTINUUM Core** (`continuum/core`) is a plain Python library with no web code and no model calls:

* **Evidence blocks.** Every value is an immutable block revision with its slot (case, property, item), verbatim value and unit, source id, exact span offsets, extraction method, review state, reviewer, validity window and scope. Corrections create new revisions that supersede old ones; nothing is overwritten.
* **Compiler.** `compile(case, role)` is a pure function of database state. While compiling it records a read set: every slot it looked at, including slots that were empty. That is how the engine knows that a newly added allergy affects a package that previously reported allergy as missing.
* **Fingerprints.** Each compiled package has a fingerprint over the template, policy, selected revisions and their states, and missing and exception lists. Staleness is decided by recomputing the fingerprint, not by trusting a declared dependency list.
* **Accountability states.** Available in worklist, opened, acknowledged, task accepted, task completed, clinical acceptance and transfer of care are seven separately recorded facts. None is inferred from another.
* **Audit.** An append only, hash chained audit log, plus a per package evidence receipt describing lineage and the checks performed. A receipt records lineage; it does not certify that information is true.

**The application** (`continuum/app`) is a FastAPI server with SQLite and a no build interface of plain HTML, CSS and ES modules, served locally at `127.0.0.1:8000`. No CDN, no remote fonts, no network needed for the demo.

Full design: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/INTERFACE_CONTRACTS.md](docs/INTERFACE_CONTRACTS.md). The 31 safety invariants enforced in code are in [docs/SECURITY_INVARIANTS.md](docs/SECURITY_INVARIANTS.md).

## CONTINUUM Transfer: the patient transfer MVP

We chose patient transfer as the primary workflow because it has a concrete, testable burden: repeated calls and repeated patient information. CONTINUUM complements existing retrieval services; it does not replace the clinical referral, specialist consultation, retrieval team conversations, bedside handover or formal transfer of care.

Four simulated roles at fictional organisations: a **referring clinician** at a rural hospital, a **transfer coordinator**, a **retrieval team** and a **receiving team**.

1. The referrer captures a synthetic patient summary once.
2. Candidates appear beside the source text, each with its supporting quote highlighted. Unsupported candidates are held back.
3. Clinical and identity values are confirmed one at a time. Only three low risk administrative fields (next of kin, referrer contact, documents sent) can be accepted in bulk.
4. The engine lists missing information once, with the roles that need it.
5. One release action publishes three different packages. Each recipient sees only the fields its template and role permit.
6. Recipients open and acknowledge a specific version, bound to its content hash.
7. A correction marks only dependent packages stale, prepares corrected versions for authorised release, and tracks acknowledgement of the new version.
8. Overdue acknowledgements create an administrative follow up task. Nothing is silently reassigned.

What CONTINUUM aims to reduce is re-entry of documented information, repeated administrative detail, chasing receipt and rebuilding whole summaries after a small correction. Mandatory clinical communication stays where it is.

## Blast radius and selective invalidation

The decisive demo moment: the referring clinician corrects a medication quantity that was given before transfer.

* The engine finds which packages read that field. The retrieval and receiving packages do, so they are marked stale with a direct communication notice, and corrected versions are prepared for release.
* The coordinator package never read medications. It keeps its version, its content hash and its acknowledgement.
* The blast radius view draws this from the engine's real dependency graph: the changed evidence, the packages, the recipients and their delivery states. No decorative edges.

**Warnings travel automatically; new clinical values need authority.** Any participant can raise a dispute and the stale flag reaches affected worklists without approval, while a corrected clinical value reaches recipients only through an authorised release. Administrative corrections on an explicit, versioned allowlist are reissued automatically, with the policy recorded as the actor.

**How we test it.** A property based oracle runs 200 random sequences of mutations (new candidates, reviews, disputes, supersessions, expiry, template and policy changes) and checks after every step that the set of packages the incremental engine flags equals the set whose full recompile differs. Hand specified expected output tests guard against defects that both paths could share.

## Credentialling and protocol companion demonstrations

Both run on the same core, with no separate engine, as executable scripts with tests (no user interface).

* **Credentialling** ([examples/credential_demo.py](examples/credential_demo.py)): one synthetic doctor, two fictional hospitals with different requirements. The same reviewed evidence compiles into two application packages with different missing lists. A review scoped to one hospital is not reused at the other. An indemnity insurance expiry, driven by the simulated clock, makes exactly the dependent packages stale. Institutional credentialling decisions remain with the institution.
* **Protocols** ([examples/protocol_demo.py](examples/protocol_demo.py)): synthetic policy passages from two fictional hospitals with document version and page provenance. A query for one hospital returns only that hospital's current passage, verbatim. A revised or disputed document invalidates exactly the outputs that depended on it. No clinical text is generated.

## CONTINUUM Intelligence

AI proposes. The deterministic engine calculates. The authorised human decides.

* **Extraction.** A provider independent interface with three modes, always labelled on screen: *Live Claude extraction*, *Recorded extraction* and *Deterministic extraction*. Live extraction asks Claude for structured candidates with an exact supporting quote; the server locates the quote, computes the offsets, validates the schema and runs the support check. Nothing the model returns can change a review state, release a package, grant a permission or acknowledge on anyone's behalf.
* **Assistant.** A read only panel that answers questions about what the signed in role can already see: what is missing and for whom, what was released and acknowledged, what a correction changed and why another package did not, outstanding tasks, where a value came from, and how to use the application. The answer is computed from permission filtered data first. In live mode Claude only rewords those facts, has no tools, and never receives free text questions. Requests for diagnosis, dosing, triage, treatment, risk scores, transfer authorisation or real patient data are declined before any model call.
* **Off by default.** Live Claude requires both an API key in the server environment and `CONTINUUM_ALLOW_LIVE_AI=1`. The model is discovered from the account's model list, never assumed. Spending is capped (default and maximum US$2 in this release) and enforced from a persisted usage ledger before every request. The whole workflow runs with the provider unavailable.
* **Status of live AI.** Live integration has been tested with mocked HTTP only. The bounded live evaluation in [docs/LIVE_AI_SETUP.md](docs/LIVE_AI_SETUP.md) records real results in `data/live_eval_result.json` when run; until then `evidence.json` reports it as not run.

## Screenshots

All screens show real application state produced by the staged synthetic demo. More in [screenshots/](screenshots/), including mobile and 1080p presentation views.

| Capture and review | One record, three packages |
|:-|:-|
| ![Capture and review](screenshots/desktop_referrer_capture_review.png) | ![Packages](screenshots/desktop_referrer_packages.png) |
| **Receiving team worklist** | **CONTINUUM Intelligence** |
| ![Receiving team](screenshots/desktop_receiving_work.png) | ![Intelligence panel](screenshots/desktop_intelligence_panel.png) |
| **Evidence receipt and audit trail** | **Guest sandbox** |
| ![Receipt and audit](screenshots/desktop_referrer_trail.png) | ![Guest welcome](screenshots/desktop_guest_welcome.png) |

## Install and run

Requirements: Python 3.11 or later and Git. The macOS system `python3` (3.9) is too old; install a current one with `brew install python@3.12`.

```bash
git clone https://github.com/hashenprs-svg/continuum-health.git
cd continuum-health
./run.sh
```

`run.sh` finds a suitable Python, creates `.venv`, installs the pinned `requirements.txt`, seeds the synthetic demo and serves http://127.0.0.1:8000 on this computer only. `PORT` and `CONTINUUM_DB` override the port and database path. Live AI stays off.

| Task | Command |
|:-|:-|
| Walkthrough of all eight steps, no browser | `.venv/bin/python scripts/demo_walkthrough.py` |
| Stage the 90 second judged demo | `.venv/bin/python scripts/demo_stage.py http://127.0.0.1:8000` |
| Rehearse its seven beats | `.venv/bin/python scripts/demo_stage.py http://127.0.0.1:8000 beats` |
| Credentialling and protocol demos | `.venv/bin/python examples/credential_demo.py` and `examples/protocol_demo.py` |
| Optional live Claude | follow [docs/LIVE_AI_SETUP.md](docs/LIVE_AI_SETUP.md) |
| Optional guest sandbox on port 8001 | follow [docs/GUEST_ACCESS.md](docs/GUEST_ACCESS.md) |

Presenter notes are in [docs/DEMO_RUNBOOK.md](docs/DEMO_RUNBOOK.md).

## Tests and reproducible evidence

```bash
.venv/bin/python -m pytest -q tests        # full suite
.venv/bin/python -m continuum.eval         # regenerates evidence.json and docs/EVALUATION.md from real runs
.venv/bin/python scripts/check_text.py     # wording checks for status language
```

At v0.3.0 the suite reports **144 passed, 1 skipped** (source: `evidence.json`, key `measured.tests`). The skipped test captures screenshots and runs only with `CONTINUUM_SCREENSHOTS=1`. The 8 browser tests need Playwright and Chromium, which are not in `requirements.txt`; where they are not installed those tests skip and the suite reports 136 passed, 9 skipped. To run them locally: `.venv/bin/python -m pip install playwright==1.63.0`, then `.venv/bin/python -m playwright install chromium`. GitHub Actions installs both, runs the full suite on every pull request, and fails if the browser tests are skipped.

`evidence.json` keeps measured results, mock tested results, live AI evaluation, modelled scenarios, unvalidated assumptions and known limitations under separate keys, each figure with its source. It records the tested source commit. At v0.3.0 it reports:

* the selective invalidation oracle: 200 sequences, 0 mismatches against full recompilation (source: `evidence.json`, key `measured.oracle`)
* the eight step walkthrough: 8 of 8 steps passed (source: `evidence.json`, key `measured.walkthrough`)
* compile and invalidation latency on the test machine, with methodology (source: `evidence.json`, key `measured.benchmark`)

A passing finite suite is not a claim of zero errors.

## Clinical safety boundaries and known limitations

**Boundaries enforced in code**

* Synthetic data only; the banner on every screen says so.
* No diagnosis, prescribing, dosing, triage, treatment advice or risk scoring.
* No transfer dispatch. Clinical acceptance and transfer of care read "Not recorded in CONTINUUM. Follow the existing clinical process." until an authorised receiving clinician attests them.
* "Text found in source" means the quoted text exists. It is not a check of meaning: negation, timing and attribution still need human review, which is why clinical values are confirmed individually.
* Stale and disputed information stays visible with a warning and the last known value. Clinical corrections always show a direct communication notice and create a task to confirm direct contact.
* Permission is evaluated at read time, so revoked access also removes access to history, receipts, audit detail and graphs.

**Known limitations**

* Live Claude integration is mock tested only until the bounded live evaluation is run.
* The assistant's refusal screen is keyword based, a limited safeguard.
* Demo accounts have no passwords; they are not production authentication.
* Any policy change marks every package on that policy stale, even if its visible content is unchanged.
* Role responsibilities, templates and acknowledgement due times are synthetic and unvalidated with clinicians.
* No integration with hospital systems, retrieval services, referral systems or approved communication channels.
* Accessibility follows WCAG 2.2 AA principles without a formal assessment; no screen reader testing yet.
* No claim of certification, regulatory status, FHIR conformance or production readiness.

More detail: [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md), [docs/EVALUATION.md](docs/EVALUATION.md), [SECURITY.md](SECURITY.md).

## Repository map

| Path | Contents |
|:-|:-|
| `continuum/core` | Reusable engine: schema, compiler, invalidation, operations, audit |
| `continuum/app` | FastAPI application, extractors, provider, assistant, guest mode, interface under `static/` |
| `tests` | Core invariants, hand specified outputs, oracle, API, extraction, intelligence, guest and browser tests |
| `examples` | Credentialling and protocol demonstrations on the same core |
| `scripts` | Demo walkthrough and staging, live AI checks, text checks, guest URL helper |
| `docs` | Architecture, contracts, invariants, runbook, setup guides, design system, evaluation |
| `docs/engineering` | Build records: specifications, decisions, state and handoff notes from the hackathon build |
| `website` | Reserved for the separate CONTINUUM storytelling website |
| `evidence.json` | Machine readable evidence for the presentation website |

## Team AJAX and acknowledgements

| Contributor | Contribution |
|:-|:-|
| **Hashen Chandrasekara** | Project lead. The information continuity hypothesis, CONTINUUM concept, architecture direction, safety requirements and build coordination |
| **Peter** | Problem selection and governance review. Identified the legislative and institutional barriers in credentialling, the dependency of protocol tools on approved current documents, and argued for patient transfer as the primary workflow. Raised the accountability question: who follows up when nobody acknowledges |
| **Guy** | Feasibility and workflow review. Showed that verification at every step would recreate the administrative bottleneck, leading to exception driven verification, and challenged the scope to one complete application |

**Challenge owner:** Dr Anu G, whose first hand account of rural practice defined the problem.

**Event:** Hacks of Kindness 2026, Melbourne.

**AI assistance, disclosed:** the architecture, implementation and tests were produced with substantial help from Anthropic's Claude models working under the team's direction. ChatGPT assisted with strategy and research, and OpenAI Codex is building the separate storytelling website. All design decisions, scope and claims are the team's responsibility.

Want to contribute? Read [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

[Eleven CONTINUUM Core Python files](LICENCE_SCOPE.md) are available under the [Apache License, Version 2.0](continuum/core/LICENSE). This is not a blanket licence for the repository. See [attribution](continuum/core/NOTICE) and [third-party notices](THIRD_PARTY_NOTICES.md). The prototype remains non-clinical and intended for synthetic data.
