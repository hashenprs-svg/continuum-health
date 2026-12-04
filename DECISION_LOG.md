# Decision log

One line per reversible engineering choice. Format: stage, decision, reason.

- S0: run.sh uses the system python3 (overridable through the PYTHON environment variable) and a local .venv folder. Reason: portable to macOS.
- S0: database path defaults to data/continuum.db relative to the project, overridable through CONTINUUM_DB. Reason: portability.
- S0: run.sh searches python3.13, python3.12, python3.11 (PATH, /opt/homebrew/bin, $HOME/.homebrew/bin, /usr/local/bin), then python3 if it is 3.11 or later, then uv with Python 3.12, else prints a one line brew install message. Reason: the founder's Mac ships Python 3.9.6.
- S0: requirements.txt pins the versions verified in the build workspace. Reason: addendum 002 export rule.
- S1: cases carry a policy_name column and packages carry an optional context_org_id column (not in directive section 5). Reason: policy per case kind, and review scope per package context for the credential demo.
- S1: extra tables disputes (free text reasons kept out of the audit log), changes (stored blast radius per change), releases (idempotency and release records), faults (simulated delivery failure), usage, seqgen. Reason: I17, I16, section 14.
- S1: a draft that is replaced by a newer draft is marked superseded, never edited. Draft version number is last released version plus one, so replaced drafts share a number.
- S1: if a recompile leaves the fingerprint unchanged but moves the next time boundary, the head's valid_until and clock dependency are refreshed in place. Reason: the oracle found missed expiries for blocks that become effective later. Content columns stay immutable.
- S1: conflicting_values is raised only when reviewed values in one slot differ. Release is also blocked by a clinical conflict (stricter than I5).
- S1: a recipient cannot acknowledge a released revision that is flagged stale (409). Reason: I7 spirit, the content is under reassessment.
- S1: administrative auto release happens only for evidence changes (slot changes), never for template or policy changes, and only when every changed property is on the policy allowlist (I21).
- S1: a policy change alters the policy hash in every fingerprint, so every package on that policy is flagged stale even if its visible content is unchanged. This follows directive section 6 literally.
- S1: a correction submitted without reviewer permission creates a candidate and marks the old reviewed value disputed, so the warning travels at once (D7).
