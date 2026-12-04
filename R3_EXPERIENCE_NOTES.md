# Release 3 experience notes (branch r3-experience)

NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY.

## What changed

- New no build frontend under `continuum/app/static/`: `tokens.css` (design tokens), `style.css` (components and views), `app.js` (shell, polling, actions), `js/util.js`, `js/views.js`, `js/blast.js`, `js/intel.js`. Plain ES modules, inline SVG, system fonts, no network.
- Shell: banner, top bar (identity, encounter, role, simulated time with "Refreshes every 2 seconds", intelligence mode chip, guest chip when relevant, presentation toggle, sign out), left role aware navigation with labelled demo controls, centre workspace, right panel with "Needs your attention" and CONTINUUM Intelligence. Below 900 px: tab strip, drawer for the right panel, stacked tables and graph.
- Blast radius: HTML nodes with SVG edges measured from the layout. Edges exist only where the engine reports a relationship (package reads the changed field, recipient holds the package). Affected edges draw once when a change id arrives that the browser tab has not shown before; none under reduced motion. Inspector explains any selected node in one plain sentence.
- Packages: "One record, three packages" compiler view with the shared field list, fields each package reads beyond the shared ones, consolidated missing list, and a compact sticky release bar.
- Recipient worklist: the acknowledge action sits directly under the changes since the previous version, with the line that acknowledgement is not clinical acceptance or transfer of care.
- Receipt and audit: readable lineage per value (original passage, reviewer, time, each check in words), acknowledgements, chronological timeline, hash chain verification wording that it does not show the information is true. The audit trail loads when the tab opens.
- Design system: `DESIGN_SYSTEM.md`, including computed contrast pairs.

## Safety wording and behaviour preserved

Banner on every screen; "Text found in source" with the note that it is not a check of meaning; one "Confirm value" per clinical candidate, Enter acts only on the focused candidate, no client loop confirms several; separate "Accept low risk administrative fields only (n)" control in its own dashed group; attestation labels shown exactly as the server returns them ("Not recorded in CONTINUUM. Follow the existing clinical process."); demo controls in a group titled "Demo controls (synthetic)", each button prefixed "Demo:".

## Runbook changes the integrator should make

- Demo controls moved from the header to the left rail (on small screens, beneath the tab strip). The clock button now reads "Demo: advance clock 20 min" and reset reads "Demo: reset data" ("Reset my sandbox" in guest mode). The two acknowledge buttons keep their exact wording.
- Beat 2: the missing allergy appears in the "One record, three packages" panel and in "Needs your attention".
- Beat 6 narration can read the caption verbatim: "Retrieval team and Receiving team read medication given, so their packages changed. Transfer coordinator does not, so version 1 and its acknowledgement stand." Clicking the coordinator node shows why in one sentence.
- "Presentation view" in the top bar enlarges type for Zoom at 1080p and changes nothing in the case.
- Measured scripted rehearsal (machine speed, no narration, 1440 by 900): about 5 seconds for all seven beats (`screenshots/rehearsal.json`). Narration time is not measured here; rehearse aloud.

## Intelligence and guest integration

- Panel consumes the contract: status, suggestions, ask, and the stream route only when status `streaming` is true; any stream failure or 404 falls back to the plain route. 25 second client timeout, Cancel control, retry. 404 on status shows "Offline workflow assistance is unavailable in this build". Shows `extraction_fallback`, `last_error`, `usage.cost_label`; question input capped at 500 characters. References navigate by type, resolving a package id to its released revision for receipts.
- Capture toast uses `origin_label` and shows `degraded` as a calm note when extraction still produced candidates. Candidate `uncertainty` (or `checks.uncertainty`) is shown beside the candidate.
- Guest mode: `GET /api/guest/status` on load; welcome screen with the required lines and both start buttons (staged falls back to unstaged on 422 or 404, and the staged button is then hidden for the browser session); "Simulated roles" heading; top bar "Guest sandbox, expires in N min" refreshed by polling and "End sandbox"; 401 `guest_sandbox_required` returns to the welcome screen with "Your sandbox expired. Start a new one."; 429 shows "Too many requests, retrying shortly" and pauses polling for Retry-After seconds. Every non GET request sends `X-CSRF-Token` from the `continuum_csrf` cookie when present.
- All of the above is tested with Playwright route interception in `tests/test_browser.py`; nothing fake is in application code.

## Backend fields I wished for

- A change's human readable before and after value on `/graph` (I take it from `/blast` diff entries).
- The actor's display name on audit events and tasks (status strings such as "Task accepted by u_referrer" come from the server with a user id).
- A per package flag saying whether it reads the changed field (computed client side from `reads` and `change.slots`).

## Tests

`tests/test_browser.py` (skipped when Playwright or Chromium is missing): the seven beats through the real interface with page error checks; recipient labels; no horizontal overflow at 390 by 844 for every role and tab; intelligence panel against the contract, with streaming, and with missing routes; guest welcome, start, end, expiry, rate limit and CSRF. `CONTINUUM_SCREENSHOTS=1` also writes the screenshot set.

## Known defects and limits

- `scripts/check_text.py` reports one over claiming wording hit at `DIRECTIVE_003.md` line 7, a founder supplied document outside my ownership. It does not flag CSS custom properties.
- The candidate list relies on visible focus and labelled list items rather than a full ARIA listbox pattern; screen reader behaviour was not tested with a real screen reader.
- WCAG 2.2 AA is an aim, not a claim.
- Topbar encounter and role text truncate with an ellipsis at 1440 px when both are long; the full names appear in the case header.
