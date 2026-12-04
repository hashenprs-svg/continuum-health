## What and why

Closes #

## Checklist

- [ ] Synthetic data only, and no keys, tokens, databases or `.env` files
- [ ] `python -m pytest -q tests` passes locally
- [ ] `python scripts/demo_walkthrough.py` passes
- [ ] `python scripts/check_text.py` reports no findings
- [ ] No safety invariant is weakened, or the change is discussed in the linked issue with a test
- [ ] Status wording still matches recorded events
- [ ] Evidence regenerated with `python -m continuum.eval` in a separate commit, if measured results changed
- [ ] Screenshots attached for interface changes
