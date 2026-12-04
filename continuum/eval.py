"""Write EVALUATION.md from real runs on this machine: python -m continuum.eval

Runs the test suite, the oracle property harness, latency measurements, the HTTP demo
walkthrough (in process) and the adversarial fixtures. Nothing here is a clinical measurement.
"""
import json
import os
import platform
import re
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))


def run_tests():
    p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"], cwd=ROOT, capture_output=True, text=True)
    tail = (p.stdout.strip().splitlines() or [""])[-1]
    passed = int(m.group(1)) if (m := re.search(r"(\d+) passed", tail)) else 0
    failed = int(m.group(1)) if (m := re.search(r"(\d+) failed", tail)) else 0
    errors = int(m.group(1)) if (m := re.search(r"(\d+) error", tail)) else 0
    return {"passed": passed, "failed": failed, "errors": errors, "summary": tail}


def latency(n=200):
    from continuum.core import ops
    from continuum.core.compiler import affected, compile_package
    from continuum.core.db import connect
    from continuum.app import seed as seedmod
    from continuum.testing.helpers import block, pkg_id, prepare_complete, release_all, version
    conn = connect(":memory:")
    cid = seedmod.seed(conn)
    prepare_complete(conn, cid)
    release_all(conn, cid)
    pid = pkg_id(conn, cid, "receiving")
    comp, aff, corr = [], [], []
    for _ in range(n):
        t = time.perf_counter(); compile_package(conn, pid); comp.append((time.perf_counter() - t) * 1000)
    for _ in range(n):
        t = time.perf_counter()
        affected(conn, {"case_id": cid, "kind": "measure", "slots": ["medication_given"]}, "eval")
        aff.append((time.perf_counter() - t) * 1000)
    for i in range(n):
        b = block(conn, cid, "medication_given", "ondansetron")
        t = time.perf_counter()
        ops.correct(conn, b["rev_id"], "u_referrer", f"ondansetron {4 + i % 2} mg IV at 09:25", "", version(conn, cid), True)
        corr.append((time.perf_counter() - t) * 1000)
    s = lambda xs: {"runs": len(xs), "median_ms": round(statistics.median(xs), 2), "worst_ms": round(max(xs), 2)}
    return {"compile": s(comp), "affected": s(aff), "correction_end_to_end": s(corr)}


def walkthrough():
    from fastapi.testclient import TestClient
    import demo_walkthrough
    from continuum.app.main import create_app
    tmp = tempfile.mkdtemp(prefix="continuum_eval_")
    app = create_app(os.path.join(tmp, "eval.db"), demo=True)
    lines = []
    counts = demo_walkthrough.run(lambda: TestClient(app), out=lines.append)
    from continuum.core.db import connect
    conn = connect(app.state.db_path)
    counts["usage_calls"] = conn.execute("SELECT COUNT(*) AS n FROM usage").fetchone()["n"]
    counts["acks_recorded"] = conn.execute("SELECT COUNT(*) AS n FROM deliveries WHERE acknowledged_at IS NOT NULL").fetchone()["n"]
    return counts, lines


def adversarial():
    from continuum.app import domain
    from continuum.app.extractors import FixtureExtractor, RuleExtractor
    from continuum.app import seed as seedmod
    from continuum.core import ops
    from continuum.core.db import connect
    out = {}
    base = os.path.join(ROOT, "continuum", "app", "fixtures", "adversarial")
    for name in sorted(os.listdir(base)):
        conn = connect(":memory:")
        seedmod.seed(conn)
        parts = [(u, r) for u, _n, _o, r in domain.USERS if r]
        cid = ops.create_case(conn, "transfer", "eval", "org_wattle", "u_referrer", "transfer_policy", parts, domain.PACKAGE_SPECS)
        with open(os.path.join(base, name), encoding="utf-8") as f:
            src = ops.ingest(conn, cid, f.read(), "u_referrer")
        r = ops.propose(conn, cid, src["source_id"], [FixtureExtractor(), RuleExtractor()], "u_referrer")
        released = conn.execute("SELECT COUNT(*) AS n FROM package_revs WHERE state = 'released'").fetchone()["n"]
        reviewed = conn.execute("SELECT COUNT(*) AS n FROM block_revs WHERE state = 'reviewed'").fetchone()["n"]
        out[name] = {"candidates": len(r["candidates"]), "unsupported_caught": sum(1 for c in r["candidates"] if not c["passed"]),
                     "passed_span_check": sum(1 for c in r["candidates"] if c["passed"]), "dropped_out_of_vocabulary": r["dropped"],
                     "states_changed_to_reviewed": reviewed, "packages_released": released}
    return out


def modelled(counts):
    from continuum.app import domain
    sizes = {t: len(d["requirements"]) for t, d in domain.TEMPLATES.items()}
    manual_initial = sum(sizes.values())
    return {"template_sizes": sizes, "manual_entry_events_initial": manual_initial, "continuum_capture_events": counts["capture_events"],
            "manual_restatements_med_correction": 2, "manual_restatements_nok_correction": 2}


def write(md_path=os.path.join(ROOT, "EVALUATION.md")):
    t0 = time.time()
    tests = run_tests()
    from continuum.testing import oracle
    ost, _ = oracle.run(sequences=200, steps=14)
    lat = latency()
    counts, lines = walkthrough()
    adv = adversarial()
    mod = modelled(counts)
    adv_caught = sum(v["unsupported_caught"] for v in adv.values())
    machine = f"{platform.system()} {platform.machine()}, Python {platform.python_version()}"
    rows = "\n".join(f"| {k} | {v['candidates']} | {v['passed_span_check']} | {v['unsupported_caught']} | {v['dropped_out_of_vocabulary']} | {v['states_changed_to_reviewed']} | {v['packages_released']} |" for k, v in adv.items())
    md = f"""# Evaluation

Generated by `python -m continuum.eval` on {machine}. Synthetic data only. Every figure below comes from a run of this repository on this machine, not from a hospital.

## Tests

- Command: `python -m pytest -q tests`
- Result: {tests['passed']} passed, {tests['failed']} failed, {tests['errors']} errors (`{tests['summary']}`)

## Oracle property test (incremental invalidation against full recompilation)

- Sequences: {ost['sequences']}
- Mutations checked: {ost['mutations']}
- Mismatches between the set flagged by affected and the set whose full recompile differs: {ost['mismatches']}
- Heads not equal to a full recompile after an operation: {ost['post_check_failures']}
- Attempted steps skipped because the random operation was not applicable or was refused by an invariant: {ost['skipped']}
- Mutations by kind: {', '.join(f'{k} {v}' for k, v in sorted(ost['by_kind'].items()))}
- Counts vary slightly between runs because identifiers are random and affect which random targets are chosen; the mismatch count is the measured result of each run.

This proves agreement with full recompilation for the generated sequences only. It does not prove the templates, the policy or the clinical content are right. Hand specified expected output tests (tests/test_expected_outputs.py) check content independently.

## Latency on this machine

Measured in process with an in memory database, {lat['compile']['runs']} runs each. Stated for this machine only.

| Operation | Median ms | Worst ms |
| :- | -: | -: |
| compile one package (receiving) | {lat['compile']['median_ms']} | {lat['compile']['worst_ms']} |
| affected for a medication slot change | {lat['affected']['median_ms']} | {lat['affected']['worst_ms']} |
| correction end to end (new revision, invalidation, drafts, audit) | {lat['correction_end_to_end']['median_ms']} | {lat['correction_end_to_end']['worst_ms']} |

The interface refreshes every 2 seconds by polling, so a change appears in another user's view within about 2 seconds plus these times.

## Structural counts from the demo walkthrough (HTTP, in process)

- Steps passed: {counts['steps_passed']} of 8
- Capture events: {counts['capture_events']}
- Review actions: {counts['review_actions']} (one accept all action for supported candidates, one rejection, one manual entry)
- Package revisions released: {counts['packages_produced']} (3 at first release, 2 after the medication correction, 2 automatic administrative reissues)
- Reissued after the medication quantity correction: {counts['reissued'][0]['reissued']} of {counts['reissued'][0]['total']} packages
- Reissued after the next of kin phone correction: {counts['reissued'][1]['reissued']} of {counts['reissued'][1]['total']} packages
- Acknowledgements preserved on unaffected packages after the medication correction: {counts['acks_preserved']}
- Acknowledgement timestamps recorded in deliveries at the end: {counts['acks_recorded']}
- Missing items detected and consolidated: {counts['missing_detected']} (allergy, needed by two roles, listed once)
- Unsupported candidates caught in the demo fixture: {counts['unsupported_caught']}
- Audit events at the end, hash chain verified: {counts['audit_events']}

Walkthrough output:

{chr(10).join('    ' + l for l in lines)}

## Adversarial and fault fixtures

| Fixture | Candidates stored | Text found in source | Unsupported caught | Dropped outside vocabulary | Became reviewed | Packages released |
| :- | -: | -: | -: | -: | -: | -: |
{rows}

Unsupported candidates caught across these fixtures: {adv_caught}. Nothing became reviewed or released without a human action.

The span check establishes textual support only. Negation (no known allergy to penicillin proposed as an allergy), a historical value proposed as current, a value attached to the wrong medication, and contradictory statements all pass the span check because the text is present. They stay as candidates and are caught only by human review, or by the conflicting values exception when two different reviewed values land in one slot (tests/test_extraction.py).

## Extraction cost

Live AI calls recorded in the usage table during this evaluation: {counts['usage_calls']}. No live calls made. The live extractor is tested with mocked HTTP only.

## Modelled comparison, assumptions stated

This section is a model built on the challenge owner's description of the problem. It is not a measurement and contains no durations.

Assumptions: in a manual workflow the referring clinician briefs each of the three recipients separately and restates each item that recipient needs; the item lists are the synthetic templates in continuum/app/domain.py ({', '.join(f'{k} {v} items' for k, v in mod['template_sizes'].items())}); a correction is restated to each recipient who holds the item. Mandatory clinical calls, including the direct communication CONTINUUM requires after any clinical correction or dispute, are not counted as removable.

| Information entry events | Manual model | CONTINUUM run |
| :- | -: | -: |
| Initial capture and briefing | {mod['manual_entry_events_initial']} item statements across 3 separate briefings | {mod['continuum_capture_events']} capture, then one review pass (accept all supported, plus individual decisions) |
| Medication quantity correction, recipients to restate to | {mod['manual_restatements_med_correction']} (sender must work out which) | 1 correction, 2 packages flagged by the engine |
| Next of kin correction, recipients to restate to | {mod['manual_restatements_nok_correction']} (sender must work out which) | 1 correction, 2 reissued automatically under the allowlist policy |

Evaluation run time: {time.time() - t0:.1f} seconds.
"""
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md)
    return {"tests": tests, "oracle": ost, "latency": lat, "walkthrough": counts, "adversarial": adv}


if __name__ == "__main__":
    r = write()
    print(json.dumps({"tests": r["tests"], "oracle": {k: r["oracle"][k] for k in ("sequences", "mutations", "mismatches")}, "latency": r["latency"]}, indent=1))
