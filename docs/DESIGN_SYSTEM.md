# CONTINUUM design system (release 3)

NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY.

## Provenance

Design guidance: Anthropic frontend-design skill, as provided in this session, upstream https://github.com/anthropics/skills/tree/main/skills/frontend-design, revision not exposed by the session. No other skills or tools were installed. The founder brief is DIRECTIVE_003.md sections 12 to 22 and 25.

## Point of view

A calm clinical instrument, not a dashboard. Midnight canvas, tonal navy surfaces separated by hairlines rather than floating cards, editorial serif for headings and for the words of the clinical record, sans serif for the interface, monospace only for identifiers and hashes. Boldness is spent in one place: the blast radius graph. Everything around it is quiet.

Colour has jobs, never decoration:

- Champagne gold marks the primary action, the current revision and the brand.
- Intelligence Blue is reserved for CONTINUUM Intelligence and nothing else, so a viewer can always tell assistance apart from recorded state.
- Green, amber and red appear only for operational states (acknowledged or text found; affected, stale or disputed; missing, overdue or text not found), and always next to words that say the same thing.

## Tokens (static/tokens.css)

Colour tokens, named without their CSS prefix:

| Token | Value | Role |
| :- | :- | :- |
| color-midnight | #080E1B | Page canvas |
| color-navy | #101C30 | Raised surfaces: rail, side panel, source document, package columns |
| color-navy-2 | #172640 | Selected and hover surfaces |
| color-navy-3 | #1F3150 | Strongest surface: toast, pressed |
| color-line | #22324D | Hairline dividers |
| color-line-strong | #34486A | Control borders |
| color-ivory | #F4F0E8 | Primary text |
| color-mist | #AEB6C4 | Secondary text |
| color-faint | #8893A6 | Superseded and rejected rows only, on midnight |
| color-gold | #D9B875 | Primary action, current revision, brand |
| color-gold-soft | #EBD7A8 | Focus ring, links |
| color-blue | #70BFFF | CONTINUUM Intelligence only |
| color-ok | #8BD3A8 | Acknowledged, text found in source, hash chain intact |
| color-warn | #F2A65E | Affected, stale, disputed, uncertainty |
| color-bad | #F28B80 | Missing, overdue, text not found, failed checks |

Washes (the same hues at 10 to 12 percent opacity) back status pills and notes.

Type: display and record text use `ui-serif, "New York", "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, serif`; interface uses `ui-sans-serif, -apple-system, "SF Pro Text", "Segoe UI", Roboto, sans-serif`; identifiers use `ui-monospace, "SF Mono", Menlo, monospace`. System fonts only, no font files, no network.

Type scale (rem at a 16 px root): 0.75, 0.8125, 0.875 (interface base), 1 (reading), 1.25, 1.5625, 2, 2.75. Headings are serif at weight 400 to 500; labels are sentence case, never all capitals (the safety banner is the one exception because its wording is fixed). Reading text uses line height 1.7 to 1.85; interface text 1.45.

Spacing: a 4 point scale (4, 8, 12, 16, 24, 32, 48, 64 px).

Shape: radius grows with hierarchy: 2 px for marks, 6 px for controls and notes, 10 px for panels, dialogs and graph nodes, full round for status pills.

Layout: left rail 252 px, centre workspace (content up to 1240 px), right panel 348 px, top bar 60 px. Controls are 34 px tall on desktop and at least 44 px on small screens.

Motion: 120 ms for hover and press, 200 ms for view and dialog entrances, 420 ms for drawers and progress, 1100 ms for the single orchestrated moment (affected paths drawing in the blast radius). All durations become zero under prefers-reduced-motion, and the path animation is removed.

## Components

- Status pill: a dot plus words. The words carry the meaning; the colour repeats it. Hollow dot for "awaiting" states.
- Note: a 2 px left rule with a wash, used for changes since the previous version (amber), exceptions and missing information (red), and integrity results (green).
- Buttons: primary (gold fill, one per decision area), default (navy with border), ghost (text only), link (underlined gold), danger (red text). Disabled at 42 percent opacity with a not-allowed cursor.
- Candidate row: property, a serif value, origin, check pill, failure reason, guidance, then its own "Confirm value" (clinical and identity) or "Accept" (allowlisted administrative). A gold rule marks the selected row; a red rule marks an unsupported candidate.
- Administrative bulk control: a dashed box headed "Administrative fields only" that names the allowlisted fields, separate from every clinical control.
- Steps track: a sequence of recorded facts (Captured, Reviewed, Released, Acknowledged) with counts taken from the server. Done in green, in progress in gold, needs attention in amber.
- Attestation strip: a dashed box that always shows clinical acceptance and transfer of care exactly as the server labels them.
- Timeline: oldest first, time, actor, action, identifier.
- Dialog: native dialog element (focus is trapped by the browser and returned to the opener on close).

## States

- Focus: a 2 px gold-soft outline offset by 2 px on every interactive element.
- Hover: surface steps up one tone; borders lighten.
- Loading: the intelligence panel shows a thin blue progress line, a sentence and a Cancel control; the workflow stays usable.
- Error: red note that says what happened and what to do; the connection banner says "Connection lost, showing last loaded state. Retrying every 2 seconds."
- Empty: a sentence that explains what will appear and what action creates it.
- Success: toast with the same verb as the button ("Value confirmed", "Acknowledged this version").
- Warning: amber note for stale or changed content, always with "Direct communication required. Use the existing escalation process." where the server requires it.

## Contrast (computed, WCAG relative luminance formula)

| Text token | on midnight | on navy | on navy-2 | on navy-3 |
| :- | :- | :- | :- | :- |
| color-ivory | 16.97 | 15.01 | 13.31 | 11.45 |
| color-mist | 9.45 | 8.36 | 7.41 | 6.38 |
| color-faint | 6.22 | 5.50 | 4.88 | 4.20 (not used on this surface) |
| color-gold | 10.16 | 8.99 | 7.97 | 6.86 |
| color-gold-soft | 13.61 | 12.04 | 10.68 | 9.18 |
| color-blue | 9.72 | 8.60 | 7.63 | 6.56 |
| color-ok | 11.00 | 9.73 | 8.63 | 7.43 |
| color-warn | 9.54 | 8.44 | 7.49 | 6.44 |
| color-bad | 8.06 | 7.13 | 6.33 | 5.44 |

Midnight text on the gold banner and gold buttons: 10.16. Every pair in use is at least 4.5 to 1. This is a principled aim at WCAG 2.2 AA, not a compliance claim; no full assessment has been done.

## Iconography

Inline SVG, 16 to 20 px, 1.4 to 1.6 px strokes, drawn in the current text colour: check, cross, alert, ring, and one glyph per view (document, compiler, branching paths, timeline, list). Icons never stand alone as the only signal.

## Presentation view

A display toggle in the top bar ("Presentation view"). It raises the root size to 18 px, widens the rail and side panel slightly, and hides secondary notes. It is stored in the browser only and changes nothing in the case. Demo controls stay visible and labelled.

## Small screens (below 900 px)

The rail becomes a horizontal tab strip with the demo controls beneath it, the right panel becomes a drawer opened by "Attention and Intelligence", tables become stacked rows, and the blast radius stacks the change, each package and its recipients vertically with "Reads" or "Does not read" written on every package in place of drawn lines.
