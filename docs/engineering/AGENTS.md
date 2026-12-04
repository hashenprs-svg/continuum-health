# Agents

- Implementation authority: the engineer or model executing OPUS_EXECUTION_DIRECTIVE.md. Decides reversible choices, records them in DECISION_LOG.md.
- Coordinator: issues addenda (EXECUTION_ADDENDUM_002.md). Addenda win over the directive.
- Founder: owns the pitch and the product. Final say on scope.
- Rules for any agent: read PROJECT_STATE.md first, keep tests green, commit per stage, never use real patient data, never call a live model in tests, never weaken an invariant in SECURITY_INVARIANTS.md to make a test pass.
