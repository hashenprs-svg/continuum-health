# Business evidence

Facts the pitch may quote. Each comes from a file and command in this repository, run on the build machine with synthetic data. No durations from real hospitals. No claim that calls are eliminated: CONTINUUM requires direct communication after every clinical correction or dispute.

| Fact | Source file | Command |
| :- | :- | :- |
| The scripted eight step demo passes end to end over the HTTP API | scripts/demo_walkthrough.py | `python scripts/demo_walkthrough.py` |
| Clinical values are never accepted in bulk: in the walkthrough 3 administrative values were bulk accepted and 20 clinical and identity values were confirmed one by one | evidence.json, measured.structural_counts | `python -m continuum.eval` |
| The 90 second judged demo path passes all 7 beats on real operations | evidence.json, measured.staged_demo | `python scripts/demo_stage.py` |
| Measured and modelled figures, with the source of each, in one machine readable file | evidence.json | `python -m continuum.eval` |
| After the medication correction, 2 of 3 packages were reissued and the third kept its acknowledgement | EVALUATION.md, structural counts | `python -m continuum.eval` |
| After the next of kin correction, 2 of 3 packages were reissued automatically under a named policy | EVALUATION.md | `python -m continuum.eval` |
| One capture produced three recipient specific packages; a missing allergy needed by two teams was listed once | EVALUATION.md | `python -m continuum.eval` |
| Incremental invalidation agreed with full recompilation in every checked mutation of the oracle run (exact counts in the file) | TEST_RESULTS.md, EVALUATION.md | `python -m pytest -q tests/test_oracle_property.py` |
| The support check caught the deliberately unsupported candidates in the fixtures; it does not catch negation or misattribution, which stay for human review | EVALUATION.md, adversarial table | `python -m continuum.eval` |
| Median time for a correction including invalidation was a few milliseconds on the build machine (exact figures in the file, this machine only) | EVALUATION.md, latency table | `python -m continuum.eval` |
| The same core runs a credentialling example and a protocol example | examples/credential_demo.py, examples/protocol_demo.py | `python examples/credential_demo.py` |
| No live model calls were made; the test suite needs no API key | EVALUATION.md, extraction cost | `python -m continuum.eval` |
| In a modelled manual workflow, initial briefing restates 41 item statements across 3 briefings; this is a model on the challenge owner's description, not a measurement | EVALUATION.md, modelled comparison | `python -m continuum.eval` |
