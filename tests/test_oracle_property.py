"""Oracle property test (directive section 6): affected() agrees with full recompilation."""
import json
import os

from continuum.testing import oracle


def test_oracle_property_incremental_equals_full_recompile():
    stats, details = oracle.run(sequences=200, steps=14)
    os.makedirs("data", exist_ok=True)
    with open(os.path.join("data", "oracle_last_run.json"), "w") as f:
        json.dump(stats, f, indent=1)
    print("ORACLE", json.dumps(stats))
    assert stats["sequences"] >= 200
    assert stats["mutations"] >= 1000
    assert stats["mismatches"] == 0, details[:5]
    assert stats["post_check_failures"] == 0, details[:5]
    for kind in ("add_candidate", "review", "reject", "dispute", "supersede", "expire", "clock", "template", "policy"):
        assert stats["by_kind"].get(kind, 0) > 0, kind
    # Reproducibility: identifiers are random on every run, so a second run with the same seed must give exactly
    # the same counts. A difference means a random choice in the harness depends on identifier order again.
    again, _ = oracle.run(sequences=200, steps=14)
    assert again == stats, "oracle counts differ between two runs with the same seed"
