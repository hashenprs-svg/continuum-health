# Assumptions

Open:
- Role responsibilities (referrer, coordinator, retrieval, receiving) are unvalidated with Dr Anu G.
- Requirement templates are synthetic examples informed by ISBAR style structured handover. Not clinically validated.
- Acknowledgement due times (coordinator 10, retrieval 15, receiving 30 minutes) are invented for the demo.
- Real integration with hospital worklists, Adult Retrieval Victoria processes and approved communication channels is future work.
- The Anthropic model name (default claude-haiku-5-5, overridable with CONTINUUM_MODEL) and the team's credit balance are unverified. Token prices used for the usage footer are assumptions (CONTINUUM_PRICE_IN_PER_MTOK default 1.0 and CONTINUUM_PRICE_OUT_PER_MTOK default 5.0 US dollars per million tokens).
- Textual support (the span check) does not detect negation, historical versus current values, values attached to the wrong property or medication, or contradictions. These need human review; the conflicting values exception catches two different reviewed values in one slot.
- Administrative auto release allowlist (next of kin, referrer contact, documents sent) is a demo policy choice, not a clinical governance decision.
- Login sessions expire by the computer's clock; workflow time (expiry, overdue) uses the simulated clock.

Resolved:
- The founder's Mac default `python3` is Apple's Python 3.9.6. A Python 3.11 or later interpreter must be installed (for example `brew install python@3.12`); run.sh finds it or uses uv, and otherwise says exactly what to install.
