# Architecture

Brief restatement of directive sections 3, 5 and 6. Full text: OPUS_EXECUTION_DIRECTIVE.md.

## Layers

- `continuum.core` (pure library): `db.py` schema with immutability triggers, `compiler.py` compile and affected, `ops.py` operations with authorisation, `views.py` read models with read time redaction, `audit.py` hash chain, `support.py` span check, `clock.py` simulated time.
- `continuum.app`: `main.py` FastAPI routes, `domain.py` synthetic templates and policy, `extractors.py` rules, recorded fixture and gated Anthropic extractor, `seed.py`, `static/` single page (polls every 2 seconds).
- One SQLite file, foreign keys on, writes in transactions (BEGIN IMMEDIATE).

## Compiler and invalidation

`compile_package` reads the template and policy, asks for every required slot (recording the slot in the read set even when empty), selects eligible block revisions (state, expiry, effective time, review scope, policy visibility), and outputs content, missing list and exceptions. The fingerprint hashes the template hash, policy hash, role, selected revision ids with states, missing, exceptions and withheld fields. `valid_until` is the next time boundary among blocks in the read slots and becomes a clock dependency.

`affected(change)` finds package heads (open draft, else released revision) with a dependency on a changed slot, template or policy, or whose `valid_until` has passed, recomputes their fingerprints, and for each that differs flags the released revision stale and compiles a draft successor with a field level diff. Unchanged heads are not touched (same revision, hash and acknowledgements). Draft successors whose diff touches only allowlisted administrative properties are released under the named policy. The oracle test compares this with a brute force full recompile.

## Additions to the directive schema

See DECISION_LOG.md: `cases.policy_name`, `packages.context_org_id`, and tables `disputes`, `changes`, `releases`, `faults`, `usage`, `seqgen`.

## Reuse demonstrations

- Credentialling: `examples/credential_demo.py`, same core, different templates and policy, scoped review and insurance expiry. One core change was needed (an unscoped review marker), recorded in DECISION_LOG.md.
- Protocol: `examples/protocol_demo.py` (built, minimal). A protocol page is stored as an immutable source whose first line records document, version and page. A deterministic rule proposes the passage as a block revision with its exact span, and a fictional document owner reviews it. Each hospital context has a template that selects only its own passage, so a compile returns that passage verbatim with the source line as provenance. A revised document is ingested as a new source, and the owner records a correction that cites the new span: the correction changes one slot, and `affected` flags exactly the outputs that read it. A dispute on the other hospital's passage stales only that output. No text is generated at any point.

## Extension interface for protocols at scale (not built)

Location would move from the first source line into structured fields on the source (document id, version, page). Template requirements would name passages by document and section. Nothing else in the invalidation path changes.
