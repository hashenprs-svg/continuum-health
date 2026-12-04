# Release 3 intelligence notes

Branch `r3-intelligence`. Workstream: INTELLIGENCE plus the HTTP contract in RELEASE_3_PLAN.md. No real model call was made; every live path is tested with mocked httpx transports.

## What was built

- `continuum/app/provider.py`: shared Anthropic client. Live switch (key and `CONTINUUM_ALLOW_LIVE_AI=1`), model discovery from `GET /v1/models` cached per process (failures cached for 60 seconds so status polling never hammers the API), selection rule (configured id must be listed, else first id containing haiku, else sonnet, else live off), pricing from `data/pricing.json`, budget guard before every request including retries, request cap, input cap (60,000 characters), 20 second timeout, one retry on timeout, network error or 5xx, none on other 4xx, HTTP 400 fallback to a plain JSON instruction once, streaming, status.
- Usage ledger: `usage` table extended in place by `continuum/core/db.py::migrate` with purpose, latency_ms, status, estimated, output_path. A timed out request is recorded at its conservative estimate (estimated = 1). The ledger is carried over by both `seed.reset` (used by `./run.sh`) and `seed.reset_in_place` (demo reset route), so the cap holds across restarts and resets.
- `continuum/app/extractors.py`: structured output via `output_config.format` json_schema; strict server side validation (malformed output rejects the whole response and stores nothing; extra keys stripped; properties outside the vocabulary dropped and counted); span offsets computed by the server from the exact quote, which must occur exactly once (absent or ambiguous quotes get offsets of minus one, fail the support check and carry an uncertainty note); prompt rules for literal statements, no inference, absence is not a negative finding, original values and units. Hard coded default model removed.
- `continuum/app/assistant.py`: authorisation, boundary screen, intent, facts from permission filtered views, deterministic answer, optional live explanation. One audit event `assistant.ask` per question with intent, mode and focus identifiers only.
- Routes in `continuum/app/main.py`: status, suggestions, ask, ask/stream, and `intelligence` inside `/api/me`.
- `scripts/live_eval.py`, `LIVE_AI_SETUP.md`, Keychain read in `run.sh`, `scripts/check_live_ai.py` now reports the model the app would choose.
- `continuum/eval.py` and evidence.json: `release`, `tested_source_commit`, `tree_dirty`, `live_ai_evaluation`, `mock_tested`, `unvalidated_assumptions`, `previous_releases` (earlier benchmark kept, copied unchanged).

## HTTP contract as implemented (differences from RELEASE_3_PLAN.md)

All shapes match the plan. Additions and precise meanings:

- Status and `/api/me.intelligence` carry one extra key `extraction_fallback` (fixed sentence). Offline, `extraction_mode` is "Recorded extraction" because the demo summary has a recording; for unseen text the actual label is "Deterministic extraction", which the proposal result reports. When the switch is on but discovery, the configured model check or the budget refuses, both modes read "Provider unavailable" and `last_error` says why.
- Proposal result: `origin_label` (Live Claude extraction, Recorded extraction, Deterministic extraction), `degraded` (reason text or null; set whenever an earlier extractor in the chain failed, even if a later one succeeded), each candidate carries `uncertainty`, and `structured_output_path` (structured or plain_json_fallback) when the live extractor was used. The older `origin` field is unchanged ("Live AI extraction", "Recorded extraction", "Deterministic rules") because receipts and the compiler use those labels.
- Ask: body `question` is limited to 500 characters (422 otherwise); `focus.type` must be block, package, task or change (422 otherwise); an unknown `intent` is 422. A non participant gets 403; a focus id belonging to another case gets 404. `usage` gains `cost_label: "estimated, pricing unverified"` when the model has no price entry.
- Reference ids: package references use the released revision id when one exists, otherwise the package id. Receipt references use the released revision id. Block references use the block revision id; change references the change id; task references the task id.
- Mode in an answer is "Offline workflow assistance" whenever no model produced the text, including boundary refusals in live mode. Provider failures set `fallback_reason` and never return 5xx.
- Stream: implemented. Events `meta` (mode, facts, references), `delta` (text), `done` (usage, limitation, fallback_reason). Offline sends one delta. Authorisation and validation errors are returned as normal JSON errors before the stream starts. If a live stream breaks after it started, `done.fallback_reason` starts with "stream interrupted".

## Decisions

- Request cap and budget are aggregate over the whole usage ledger (all history), not per session, matching "aggregate test expenditure cap".
- Refused requests (budget, request cap, input cap, disabled) are not written to the ledger because nothing was sent.
- Unmatched free text returns the capability list in both modes; it is never sent to the model.
- Task titles that name a property hidden from the viewer are replaced in the assistant's facts with "Direct contact task about an item not visible to your role". Found by the permission isolation test: `views.tasks_view` returns titles such as "Confirm direct contact made about the medication_given change" to every participant. The existing tasks route and interface still show those titles; the integrator may want to review that (pre existing behaviour, not changed here).
- Keyword screening for clinical advice, real patient data and attempted actions is a limited safeguard. It catches the phrasings it was written for, not every possible phrasing. The live system prompt repeats the boundary, and the model has no tools, receives only the permission filtered facts, and cannot change state whatever it says.

## Tests

- Full suite: 120 passed, 0 failed (`python3 -m pytest -q tests`). Baseline 89 still pass. 31 new tests in `tests/test_intelligence.py`.
- Three existing tests in `tests/test_extraction.py` were adjusted for the new contract: they now pass an explicit model to the mocked extractor (no hard coded default exists any more), and the extraction max_tokens assertion is 2000 instead of 1500 as the plan requires. Their safety assertions are unchanged.
- `scripts/check_text.py`: 0 findings. `DIRECTIVE_003.md` is exempt from the wording scan only (it is the founder's verbatim text); it is still scanned for the em dash and double hyphens.

## For the runbook and the integrator

- evidence.json was generated at 39ea8dc with a clean tree; commit bf78028 contains only the regenerated evidence. Regenerate after merging into release-3 (`python -m continuum.eval`, about one minute).
- `data/` is now ignored except `data/pricing.json` (tracked) and `data/live_eval_result.json` (not ignored, so the founder can commit it after a live run).
- No demo mode route was added; the staged demo and walkthrough pass offline unchanged.
- The live path is untested against the real API. The first founder run of `scripts/check_live_ai.py` then `scripts/live_eval.py` is the only way to confirm the `output_config` parameter and the chosen model on that account. If the account rejects `output_config`, the 400 fallback handles it and the result file records `plain_json_fallback`.

## Guest access

Implements GUEST_ACCESS_PLAN.md. Procedure and verification results: GUEST_ACCESS.md.

- `continuum/app/guest.py`: configuration, startup isolation check, registry (`data/guest/registry.db`), sandbox creation from the synthetic seed, sweep, in memory rate limiter, staged start through real core operations.
- `continuum/app/main.py`: `create_app(guest=..., guest_settings=...)`; `CONTINUUM_GUEST=1` selects guest mode. In guest mode the request connection is the sandbox file from the registry row, the judging database is never opened, demo mode is forced on, and creating cases, changing participants and fault injection return 404. The stream route is not registered (404). `/api/guest/status` exists in both modes and reports `guest_mode: false` on the primary instance.
- One middleware for both modes. Primary mode gains only the Origin check on non GET `/api` requests that carry an Origin header (same host required). Everything else in the middleware is guest only.
- Live AI for guests: impossible. The guest provider is built with an empty environment, so the key and the switch are ignored, and `run_guest.sh` removes them from its environment. The registry wide guest AI ledger and `CONTINUUM_GUEST_ALLOW_LIVE_AI` were cut under the stop loss order. The status object shows the true offline modes and `streaming: false` in guest mode (`true` on the primary instance).
- Staged start (`{"staged": true}`) is implemented and tested against the demo staging end state.
- Starting again from the same browser replaces that browser's sandbox. The in sandbox session cookie expires with the sandbox.
- Rate limits use `CF-Connecting-IP` when present in guest mode. That header is trustworthy only because the guest process binds to 127.0.0.1 and is reached only through the tunnel.
- For the frontend: in guest mode the page must call `GET /api/guest/status` (sets the CSRF cookie), then `POST /api/guest/start` with header `X-CSRF-Token` equal to the `continuum_csrf` cookie, and send that header on every non GET request. A 401 with `guest_sandbox_required` means start or restart the sandbox. The Content Security Policy blocks inline scripts (script source defaults to self); the current page uses an external module, which is allowed. Streaming must fall back to the plain ask route on 404.
- Tests: tests/test_guest.py, 15 tests, all in process. Full suite 136 passed.
