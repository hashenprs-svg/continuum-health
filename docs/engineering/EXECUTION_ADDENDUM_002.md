# CONTINUUM: EXECUTION ADDENDUM 002

Issued 01:33 Melbourne time, Saturday 5 December 2026. This extends OPUS_EXECUTION_DIRECTIVE.md. Where the two differ, this file wins. Do not restart or redesign. Fold these into the stages you have not finished and add tests to the ones you have.

## Deadline

The semi-final is at about 15:00 Melbourne time today. Target: everything committed, tested and archived well before that. Keep working in this cloud directory. There is no team repository to merge with. Keep the project isolated and portable.

## Additional invariants (number them I19 to I24 in SECURITY_INVARIANTS.md)

- I19. The span check establishes textual support only, never semantic correctness. The interface label for a passing check is "Text found in source", not "correct" or "verified". Add adversarial extraction fixtures and tests for: negation ("no known allergy to penicillin" proposed as an allergy), historical versus current observations ("BP was 90/60 on arrival, now 124/78"), a value attached to the wrong property or wrong medication, and contradictory statements in one source. Expected behaviour: these pass the span check where the text is present, remain `candidate`, and are caught only by human review or by the conflict exception when two reviewed values land in a single-valued slot. Record in ASSUMPTIONS.md and EVALUATION.md that textual support does not detect these on its own.
- I20. Permission revocation overrides historical visibility. After a role or user loses permission (participant removed, or policy hides a field), every route must deny or redact accordingly for historical material too: stale and superseded package revisions, receipts including quoted spans, source text, audit panels, diffs, blast radius and graph data. Authorisation is evaluated against the current policy and current participation at read time, never against what the user could see when the item was created. Test each of those routes after a revocation.
- I21. Administrative auto-release uses an explicit, versioned allowlist of properties inside the policy document, for example `auto_release_allowlist: ["next_of_kin", "referrer_contact", "documents_sent"]`. The `administrative` tag alone never qualifies a field. Identity, age, sex, weight, location, destination, case association and every clinical property must never be auto-released, and a test must prove that a diff touching any non-allowlisted field waits for an authorised release even if the field is tagged administrative. The policy version and hash appear in the release record.
- I22. The oracle test only proves that incremental invalidation agrees with full recompilation. Add independently specified expected-output tests: hand-written cases where the expected package content, missing list, exceptions and affected set are written out literally in the test from the template and inputs, not computed by calling the compiler. At least 8 such cases covering each recipient role, a missing slot, a disputed block, an expired block, a hidden field, a multi-valued slot and the two demo corrections.
- I23. Release must re-validate at commit time inside the transaction. A draft revision cannot be released if, since it was compiled, any supporting block changed state, the policy changed, the template changed or an input expired. Implement by recomputing the fingerprint at release and rejecting with 409 when it differs from the stored one. Test all four causes.
- I24. Status wording must match recorded events exactly. Never display or report "delivered", "received" or "acknowledged" unless the corresponding timestamp exists in `deliveries`. "Available in worklist" is the only claim made at release. Do not describe updates as instant or real time anywhere: the page polls every 2 seconds and should say "refreshes every 2 seconds" where relevant. Check documents, interface text and evaluation output for this.

## Reusable compiler demonstrations

After the transfer workflow is complete and tested:

1. Complete the executable credential demonstration on the same core (now required, not optional, but still after transfer).
2. If time and capacity permit, add a minimal executable protocol example: `examples/protocol_demo.py` plus tests, case kind `protocol_query`, synthetic passages from two fictional hospitals stored as sources with document version and page as location, block revisions created with method `manual` or `rule` and reviewed by a fictional document owner, a compile for a given hospital context that returns only that hospital's current passage verbatim with provenance, and a revised or disputed document that makes exactly the dependent outputs stale. No generated clinical text of any kind.
3. One core only. If either example needs a core change, record it in DECISION_LOG.md.
4. If the protocol example is not built, say so explicitly in PROJECT_STATE.md, HANDOFF.md and your final report.

Neither example may delay or weaken the transfer workflow or the invariants.

## Extraction

Keep the provider-independent interface, the rule extractor and the recorded fixture extractor. Complete the live Anthropic integration and test it with mocked requests only. Make no paid calls. The live extractor must stay disabled unless both `ANTHROPIC_API_KEY` and `CONTINUUM_ALLOW_LIVE_AI=1` are set. The interface and receipts must label each candidate's origin as one of: "Live AI extraction", "Recorded extraction" or "Deterministic rules".

## Export

At the end, produce in the project root's parent or a `dist` directory ignored by Git:
- a source archive of the tracked files (`git archive` to a zip),
- a Git bundle of the full history,
- and confirm the repository contains `requirements.txt` with pinned versions, the synthetic fixtures, `run.sh` and README startup instructions that work on macOS from a clean checkout.

Verify the archive by extracting it to a temporary directory, creating a fresh virtual environment there, installing requirements and running the full test suite and the demo walkthrough from that copy. Report the result.

## Final report additions

Exact completed functionality, known limitations, test counts, evaluation results, remaining defects, whether the protocol example was built, and the archive and bundle paths.
