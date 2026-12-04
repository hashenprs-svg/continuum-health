# Security and safety invariants

Short restatement. Full wording: directive section 4 (I1 to I18) and EXECUTION_ADDENDUM_002.md (I19 to I24). Each line names the enforcing code and at least one test.

- I1. Extraction creates `candidate` only; reviewer permission required. `ops.propose`, `ops.review`. Test: test_candidates_start_as_candidate_and_need_reviewer.
- I2. Support check: offsets, quote, value verbatim in span, numbers and units literal. `support.check`. Tests: test_unsupported_extraction_cannot_be_accepted_and_is_flagged, test_fault_fixture_unsupported_candidates_caught.
- I3. Verbatim values, no conversion. Test: test_verbatim_values_no_normalisation.
- I4. Immutable revisions, sources, audit (SQLite triggers). Test: test_immutability_of_revisions_and_sources.
- I5. Release needs reviewed clinical blocks, no dispute, matching hash. `ops._releasable`. Tests: test_disputed_source_flags_stale_without_approval_and_blocks_release, test_unauthorised_release.
- I6. Approval never carries forward. Test: test_approval_never_carries_forward.
- I7. Acknowledgement bound by hash to the current revision, 409 otherwise. Tests: test_stale_acknowledgement_rejected, test_stale_ack_returns_409_over_http.
- I8, I9, I10. Seven separate facts, explicit attestation by the receiving role only, unaccepted tasks stay with the assigner. Test: test_clinical_responsibility_boundaries.
- I11. Session, then participation on the case, then the policy table. Tests: test_cross_institution_access_denied, test_cross_role_access_denied, test_wrong_case_association_source_and_release_rejected.
- I12. Recipients receive only fields their role may see. Test: test_expected_hidden_field.
- I13. Stale or disputed values stay visible with a warning. Test: test_expected_disputed_block.
- I14. Clinical correction or dispute shows the direct communication notice and creates a task the system never completes. Test: test_clinical_responsibility_boundaries.
- I15. Unaffected packages untouched. Test: test_unrelated_outputs_untouched_same_revision_hash_and_acknowledgements.
- I16. Expected version and idempotency keys. Tests: test_concurrent_edits_stale_expected_version, test_duplicate_events_idempotent_release_and_acknowledge.
- I17. Audit holds identifiers and actions only. Test: test_audit_holds_identifiers_not_clinical_text.
- I18. Source text is delimited data, model reply parsed against a strict schema. Tests: test_embedded_malicious_instructions_change_nothing, test_model_prompt_delimits_source_as_data.
- I19. Span check is textual support only; the interface label is "Text found in source". Tests: test_i19_negation_passes_span_check_and_stays_candidate, test_i19_historical_versus_current_caught_only_by_conflict, test_i19_value_on_wrong_medication_passes_span_check, test_i19_contradictory_statements_conflict_when_both_reviewed.
- I20. Revocation overrides historical visibility, checked at read time on every route. Tests: test_permission_revocation_participant_removed_denies_historical_reads, test_permission_revocation_policy_hides_field_on_every_route, test_permission_revocation_through_policy_change.
- I21. Auto release only for properties on the policy's explicit versioned allowlist; identity, age, sex, weight, location, destination and clinical properties never. Tests: test_auto_release_only_for_allowlisted_admin_fields, test_auto_release_waits_for_admin_field_not_on_allowlist, test_policy_rejects_non_admin_or_protected_allowlist.
- I22. Hand specified expected outputs in addition to the oracle. File: tests/test_expected_outputs.py (10 cases).
- I23. Release recomputes the fingerprint inside the transaction and rejects with 409 on change. Tests: test_release_revalidation_block_state_changed, test_release_revalidation_policy_changed, test_release_revalidation_template_changed, test_release_revalidation_input_expired.
- I25. Text found in source is never enough to accept a clinically consequential value in bulk. The policy carries an explicit versioned `bulk_accept_allowlist` (version 2: next_of_kin, referrer_contact, documents_sent); validate_policy rejects any entry that is not administrative or is on never_auto_release. Bulk accept takes only allowlisted, supported candidates and returns the rest as needs_individual_confirmation. Accepting any other property needs `confirm_meaning` true (else 422) and the audit records `confirmed_meaning: true` with no clinical text. `ops.accept_all_supported`, `ops.review`, `config.validate_policy`. Tests: tests/test_qualification.py (test_i25_*).
- I11 addition (Q1 item G). A task may reference only a package revision of its own case, otherwise NotFound (404). Test: test_task_cannot_reference_package_from_another_case.
- Administrative path isolation (Q1 item B): tests test_correction_never_changes_property_or_item, test_correction_body_cannot_redirect_property_over_http, test_auto_release_waits_when_clinical_correction_pending_on_same_package, test_auto_release_waits_when_clinical_dispute_pending, test_auto_release_never_fires_with_conflicting_clinical_input, test_user_without_permission_cannot_correct_allowlisted_field.
- I24. Status wording follows recorded timestamps only; "Available in worklist" is the only claim at release; updates are described as refreshing every 2 seconds. Enforced in `views.delivery_status` and `views._graph_label`; checked by `scripts/check_text.py` for forbidden wording.

## Release 3 additions

- I26. The model never changes state. Extraction output becomes `candidate` rows only after schema validation and the support check. The assistant routes write nothing except a usage row and an audit event with identifiers.
- I27. Authorisation happens before any model context is built. The context is the same permission filtered data the caller's screens use. Hidden fields, other cases and other visitors never enter it. Tests: tests/test_intelligence.py.
- I28. Mode labels show the mode actually used. A recorded or deterministic result is never labelled live.
- I29. Spending cannot exceed the cap: checked before each request against the persisted usage table, across restarts.
- I30. Guest visitors are isolated by database file. The guest process never opens the judging database and refuses to start if the paths overlap. Guest mode has CSRF, origin checks, rate limits, a bounded lifetime and no administrative route. Tests: tests/test_guest.py.
- I31. API keys exist only in the server environment or the macOS Keychain, never in source, Git, the browser, logs or archives.
