# Changelog

All releases are non-clinical prototypes using synthetic data only. Commit identifiers refer to this public repository. The build history was cleaned before publication (one internal planning document removed, local paths and private project names scrubbed, invented phone numbers replaced with numbers the Australian Communications and Media Authority reserves for fiction), so identifiers differ from the team's private build records; the internal tag names are listed for traceability.

## v0.3.0: Release 3 (5 December 2026)

Internal tag: `r3-release`. Release 3 code at public commit `1055b5e`; v0.3.0 adds the public repository files and regenerated evidence.

### Added
- CONTINUUM Intelligence: a shared Anthropic provider with model discovery from the account's model list, a pricing file, a budget guard with aggregate spend and request caps persisted in the usage ledger, and an explicit enable switch. Live Claude stays off by default.
- Structured live extraction with server side quote location and span computation, uncertainty notes, schema validation and a plain JSON fallback when structured output is rejected.
- Read only assistant with permission filtered facts, deterministic answers for every supported question, a boundary screen before any model call, optional live explanation and streaming.
- Mode labels everywhere: Live Claude extraction, Recorded extraction, Deterministic extraction, Live Claude assistance, Offline workflow assistance, Provider unavailable.
- Redesigned interface: design tokens, role aware shell, side by side source and candidate review, "One record, three packages" compiler view, interactive blast radius built from the engine's graph, readable receipts and audit timeline, presentation view for 1080p screen sharing.
- Isolated guest instance on port 8001: one database file per visitor sandbox, CSRF and Origin checks, rate limits, bounded lifetime, no administrative routes, live AI impossible for guests, scripts for an email protected Cloudflare Quick Tunnel.
- Bounded live evaluation script and macOS Keychain key setup.
- Evidence file sections for live AI evaluation, mock tested results, unvalidated assumptions and previous releases.
- Public repository files: README, CONTRIBUTING, SECURITY, CHANGELOG, GitHub Actions tests, issue and pull request templates.

### Fixed
- Task titles no longer name a field to roles that cannot see it.
- Tasks cannot reference a package from another case.

### Tests
- 144 passed, 1 skipped (source: `evidence.json`, key `measured.tests`).

## v0.2.0: Qualified release (5 December 2026)

Internal tag: `qualified-q2`. Public commit `825829f`.

- Clinical and identity values require individual confirmation; bulk accept limited to an explicit administrative allowlist (invariant I25).
- Tests proving administrative corrections cannot carry clinical changes out.
- 90 second judged demo: staging script, demo acknowledge controls recorded as the real recipients, timed runbook.
- Model list check script that never makes a paid request.
- Machine readable `evidence.json` with measured and modelled results separated.
- 89 tests passed.

## v0.1.0: Baseline (5 December 2026)

Internal tag: `baseline-s6`. Public commit `ec15e1c`.

- CONTINUUM Core: evidence block revisions, compiler with read set tracking, fingerprint based selective invalidation, version bound acknowledgement, seven separately recorded accountability states, hash chained audit, evidence receipts, simulated clock.
- CONTINUUM Transfer: four role workflow, recipient specific packages, correction and dispute handling, overdue acknowledgement follow up.
- Credentialling and protocol demonstrations on the same core.
- Property based oracle for invalidation and hand specified expected output tests.
- 68 tests passed.
