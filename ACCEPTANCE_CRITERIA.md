# Acceptance criteria

1. `./run.sh` starts the app on 127.0.0.1:8000 from a clean checkout with Python 3.11 or later.
2. `scripts/demo_walkthrough.py` passes all eight steps of directive section 12 over HTTP with no network.
3. `python -m pytest -q tests` passes with zero failures.
4. Oracle property test: at least 200 sequences, zero mismatches, counts recorded in TEST_RESULTS.md.
5. Every invariant in SECURITY_INVARIANTS.md has a named test.
6. Every screen shows "NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY."
7. Zero em dash characters in created text files (scripts/check_text.py).
8. Source archive and Git bundle produced and verified from a clean extract.
