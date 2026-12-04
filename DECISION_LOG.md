# Decision log

One line per reversible engineering choice. Format: stage, decision, reason.

- S0: run.sh uses the system python3 (overridable through the PYTHON environment variable) and a local .venv folder. Reason: portable to macOS.
- S0: database path defaults to data/continuum.db relative to the project, overridable through CONTINUUM_DB. Reason: portability.
- S0: run.sh searches python3.13, python3.12, python3.11 (PATH, /opt/homebrew/bin, $HOME/.homebrew/bin, /usr/local/bin), then python3 if it is 3.11 or later, then uv with Python 3.12, else prints a one line brew install message. Reason: the founder's Mac ships Python 3.9.6.
- S0: requirements.txt pins the versions verified in the build workspace. Reason: addendum 002 export rule.
- S1: cases carry a policy_name column and packages carry an optional context_org_id column (not in directive section 5). Reason: policy per case kind, and review scope per package context for the credential demo.
- S1: extra tables disputes (free text reasons kept out of the audit log), changes (stored blast radius per change), releases (idempotency and release records), faults (simulated delivery failure), usage, seqgen. Reason: I17, I16, section 14.
- S1: a draft that is replaced by a newer draft is marked superseded, never edited. Draft version number is last released version plus one, so replaced drafts share a number.
- S1: if a recompile leaves the fingerprint unchanged but moves the next time boundary, the head's valid_until and clock dependency are refreshed in place. Reason: the oracle found missed expiries for blocks that become effective later. Content columns stay immutable.
- S1: conflicting_values is raised only when reviewed values in one slot differ. Release is also blocked by a clinical conflict (stricter than I5).
- S1: a recipient cannot acknowledge a released revision that is flagged stale (409). Reason: I7 spirit, the content is under reassessment.
- S1: administrative auto release happens only for evidence changes (slot changes), never for template or policy changes, and only when every changed property is on the policy allowlist (I21).
- S1: a policy change alters the policy hash in every fingerprint, so every package on that policy is flagged stale even if its visible content is unchanged. This follows directive section 6 literally.
- S1: a correction submitted without reviewer permission creates a candidate and marks the old reviewed value disputed, so the warning travels at once (D7).
- S2: the demo login has no password and lists synthetic demo accounts, labelled as such. Sessions are random 32 byte tokens in an HttpOnly SameSite=Strict cookie with a 12 hour lifetime.
- S2: `POST /api/cases/{id}/compile` reports current drafts and whether each equals a fresh compile, because the engine keeps drafts current after every change.
- S2: extra routes (demo accounts, participants, sources, accept supported, redeliver, changes, demo faults, demo summary text). Reason: interface and tests for I20 and delivery failure.
- S3: blast radius labels follow recorded facts (I24): "unchanged, acknowledgement preserved" only when every recipient acknowledged; otherwise "unchanged, not reissued".
- S4: the recorded extraction fixture deliberately includes one unsupported allergy candidate ("No known allergies", not in the source) to show the support check in the demo. It is labelled Recorded extraction.
- S5: finding, one core change for the credential example: `add_manual` accepts `ops.UNSCOPED` to record a review valid in every institutional context. Without it every manual review was scoped to the case origin organisation.
- S5: the protocol example was built (minimal) with no core change: document, version and page are recorded as the first line of each immutable source.
- S5: scripts/check_text.py enforces the founder rule and the I24 wording rule on created files.
- S6: starlette pinned to 1.7.0 (the version verified in the build workspace) because a fresh install otherwise pulled 1.10.0. A clean install shows one harmless StarletteDeprecationWarning from the test client in pytest output with either version.

## Q1 final qualification

- Q1: the seed stores transfer_policy version 1 (as first issued) and then version 2, which adds `bulk_accept_allowlist`. Policy actor strings are now `policy:transfer_policy:2`.
- Q1: accepting an allowlisted administrative candidate individually does not need confirm_meaning; every other property does. The interface shows "Accept" for allowlisted fields and "Confirm value" for the rest.
- Q1: `POST /api/demo/recipients-ack` performs the real open and acknowledge operations as each recipient user. Audit actor is the recipient; detail carries `via: demo_control`. Demo mode only, case participants only. Stale or unavailable revisions are skipped, never acknowledged.
- Q1: item B checks all held with the existing code; no defect found. Item G fixed in `ops.assign_task`.
- Q1: evidence.json is written by `python -m continuum.eval`, first with tests pending (so the key check inside the test run can read it), then with the final test counts.

## Independent review, after S6

- Finding: the audit route let the coordinator read the names of medications (the `item` of restricted properties) in event details. Values were not exposed. Fix: `views.audit_view` withholds the detail of any event about a property the viewer cannot see, evaluated at read time. The event keeps its id, time, actor, action and hash. Test: `test_audit_detail_withheld_for_properties_the_viewer_cannot_see`.
- Finding: demo clock and demo fault routes accepted any signed in user, including one outside every case. Fix: they now require a case participant. Test: `test_demo_controls_refuse_users_outside_every_case`.
- Known and accepted: any case participant can advance the simulated clock in demo mode. This is a demo control, not a product feature.

## Release 3 (5 December 2026)

- Two parallel workstreams on separate branches with file ownership (RELEASE_3_PLAN.md), merged into `release-3`. Baselines kept as tags `baseline-s6` and `qualified-q2`.
- Live Claude: model discovered from the account's model list, never assumed; structured output through `output_config.format` with a plain JSON fallback on HTTP 400; aggregate spend clamped to 2.00 USD and enforced from the usage table before every request.
- Assistant: deterministic facts from permission filtered views first; the model, when live, only rewords those facts and has no tools; free text is mapped to a fixed intent and is never sent to the model; boundary refusals happen before any model call (keyword screen, a limited safeguard).
- Guest access: a separate process on port 8001 with one database file per visitor; live Claude is impossible for guests in this release (the bounded guest ledger was cut for time).
- Integration review fixes: task titles never name a property hidden from the viewer; the idle release bar no longer floats over package content; task text shows readable words in place of raw keys (display only).
- Origin check: a non GET request with an Origin header for a different site is refused in both modes.
