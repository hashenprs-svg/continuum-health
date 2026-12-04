# Harness

How to work on this repository.

1. Read PROJECT_STATE.md first. It names the last completed stage and the next executable action.
2. Source of truth: OPUS_EXECUTION_DIRECTIVE.md, amended by EXECUTION_ADDENDUM_002.md (the addendum wins where they differ).
3. Run `python -m pytest -q tests` before and after every change. Never claim a result without running it.
4. Commit at the end of each stage with a message naming the stage. Update PROJECT_STATE.md every stage.
5. Record reversible engineering choices as one line in DECISION_LOG.md.
6. Founder rule: no em dash character and no two hyphens in a row in documents or interface text. Check with `python scripts/check_text.py`.
7. Synthetic data only. Bind to 127.0.0.1 only. No real model calls in tests.
