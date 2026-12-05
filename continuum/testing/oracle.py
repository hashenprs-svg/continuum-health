"""Oracle property harness (directive section 6).

For every mutation it compares:
  A: the set of packages that affected() flagged, and
  B: the set whose stored head fingerprint differs from a full recompile, measured at
     the moment affected() starts (after the state change, before invalidation).
It also checks that after each operation every head equals its full recompile.

Reproducibility: the operations come from random.Random(seed + sequence), so a given seed must always
produce the same run. Identifiers are random (util.new_id) and the engine stores package drafts in
identifier order, so every query whose rows feed rng.choice is ordered by a key that does not depend on
identifiers (seq for block revisions, recipient role then version for package drafts). Without that
ordering the same seed released different drafts from run to run and the counts drifted by a few.
"""
import copy
import random

from continuum.app import domain
from continuum.app import seed as seedmod
from continuum.core import clock, compiler, ops
from continuum.core.config import load_policy, load_template
from continuum.core.db import connect
from continuum.core.errors import CoreError
from continuum.core.util import add_minutes

PROPS = [("weight", ""), ("allergy", ""), ("observation", "hr"), ("observation", "bp"), ("medication_given", "drug_a"),
         ("next_of_kin", ""), ("access", ""), ("identity", ""), ("history", ""), ("investigations", "")]
TEXT = ("Synthetic oracle note. weight 70 kg. allergy listed as latex. HR 90 bpm. BP 120/80 mmHg. drug_a 5 mg oral at 10:00. "
        "next of kin Alex Example 0491 570 158. access 20 gauge cannula. identity Oracle Person. history asthma. investigations FBC collected.")
SUPPORTED = {
    ("weight", ""): "70", ("allergy", ""): "latex", ("observation", "hr"): "90", ("observation", "bp"): "120/80",
    ("medication_given", "drug_a"): "drug_a 5 mg oral at 10:00", ("next_of_kin", ""): "Alex Example 0491 570 158",
    ("access", ""): "20 gauge cannula", ("identity", ""): "Oracle Person", ("history", ""): "asthma", ("investigations", ""): "FBC collected",
}


class OneShot:
    name = "oracle"
    method = "rule"
    label = "Deterministic rules"

    def __init__(self, cands):
        self.cands = cands

    def extract(self, text, **_):
        return self.cands


def _cand(rng, prop, item):
    value = SUPPORTED[(prop, item)]
    start = TEXT.index(value)
    if rng.random() < 0.3:  # unsupported: wrong number
        return {"property": prop, "item": item, "value_text": value + "9", "unit_text": "", "span_start": start, "span_end": start + len(value)}
    return {"property": prop, "item": item, "value_text": value, "unit_text": "", "span_start": start, "span_end": start + len(value)}


def run(sequences=200, steps=14, seed=20261205):
    stats = {"sequences": 0, "mutations": 0, "mismatches": 0, "post_check_failures": 0, "skipped": 0, "flagged_total": 0, "by_kind": {}}
    details = []
    for s in range(sequences):
        rng = random.Random(seed + s)
        conn = connect(":memory:")
        case_a = seedmod.seed(conn)
        parts = [(uid, role) for uid, _n, _o, role in domain.USERS if role]
        case_b = ops.create_case(conn, "transfer", "Second synthetic case", "org_wattle", "u_referrer", "transfer_policy", parts, domain.PACKAGE_SPECS)
        sources = {c: ops.ingest(conn, c, TEXT, "u_referrer")["source_id"] for c in (case_a, case_b)}
        stats["sequences"] += 1
        for _ in range(steps):
            observed = []
            compiler.AFFECTED_HOOKS[:] = [lambda c, now: observed.append(compiler.stale_heads(c, now))]
            kind = rng.choice(["add_candidate", "add_candidate", "review", "review", "reject", "dispute", "supersede", "expire",
                               "clock", "template", "policy", "release", "release", "manual"])
            case = rng.choice([case_a, case_b])
            try:
                res = _apply(conn, rng, kind, case, sources[case])
            except CoreError:
                stats["skipped"] += 1
                compiler.AFFECTED_HOOKS[:] = []
                continue
            compiler.AFFECTED_HOOKS[:] = []
            flagged = {a["package_id"] for a in res["affected"]} if res and "affected" in res else set()
            expected = observed[0] if observed else compiler.stale_heads(conn)
            stats["mutations"] += 1
            stats["by_kind"][kind] = stats["by_kind"].get(kind, 0) + 1
            stats["flagged_total"] += len(flagged)
            if flagged != expected:
                stats["mismatches"] += 1
                details.append({"sequence": s, "kind": kind, "flagged": sorted(flagged), "expected": sorted(expected)})
            if compiler.stale_heads(conn):
                stats["post_check_failures"] += 1
                details.append({"sequence": s, "kind": kind, "post_check": True})
        conn.close()
    compiler.AFFECTED_HOOKS[:] = []
    return stats, details


def _blast_of(conn, change_id):
    import json
    row = conn.execute("SELECT result_json FROM changes WHERE id = ?", (change_id,)).fetchone()
    return json.loads(row["result_json"])


def _version(conn, case):
    return conn.execute("SELECT version FROM cases WHERE id = ?", (case,)).fetchone()["version"]


def _apply(conn, rng, kind, case, source):
    if kind == "add_candidate":
        prop, item = rng.choice(PROPS)
        r = ops.propose(conn, case, source, [OneShot([_cand(rng, prop, item)])], "u_referrer")
        return _blast_of(conn, r["change_id"])
    if kind == "review":
        rows = conn.execute("SELECT rev_id FROM block_revs WHERE case_id = ? AND state = 'candidate' ORDER BY seq", (case,)).fetchall()
        if not rows:
            raise CoreError("none")
        r = ops.review(conn, rng.choice(rows)["rev_id"], "accept", "u_referrer", _version(conn, case), confirm_meaning=True)
        return _blast_of(conn, r["change_id"])
    if kind == "reject":
        rows = conn.execute("SELECT rev_id FROM block_revs WHERE case_id = ? AND state = 'candidate' ORDER BY seq", (case,)).fetchall()
        if not rows:
            raise CoreError("none")
        r = ops.review(conn, rng.choice(rows)["rev_id"], "reject", "u_referrer", _version(conn, case))
        return _blast_of(conn, r["change_id"])
    if kind == "dispute":
        rows = conn.execute("SELECT rev_id FROM block_revs WHERE case_id = ? AND state = 'reviewed' ORDER BY seq", (case,)).fetchall()
        if not rows:
            raise CoreError("none")
        return ops.dispute(conn, rng.choice(rows)["rev_id"], rng.choice(["u_coord", "u_retrieval", "u_receiving", "u_referrer"]), "oracle dispute")["blast"]
    if kind == "supersede":
        rows = conn.execute("SELECT rev_id FROM block_revs WHERE case_id = ? AND state IN ('reviewed','disputed') ORDER BY seq", (case,)).fetchall()
        if not rows:
            raise CoreError("none")
        return ops.correct(conn, rng.choice(rows)["rev_id"], "u_referrer", f"corrected {rng.randint(1, 99)}", expected_version=_version(conn, case),
                           submit_reviewed=rng.random() < 0.7)["blast"]
    if kind == "manual":
        prop, item = rng.choice(PROPS)
        return ops.add_manual(conn, case, prop, item, f"manual {rng.randint(1, 99)}", "", "u_referrer", _version(conn, case))["blast"]
    if kind == "expire":
        prop, item = rng.choice(PROPS)
        exp = add_minutes(clock.now(conn), rng.choice([5, 10, 30]))
        eff = add_minutes(clock.now(conn), 3) if rng.random() < 0.2 else None
        return ops.add_manual(conn, case, prop, item, f"expiring {rng.randint(1, 99)}", "", "u_referrer", _version(conn, case),
                              expires_at=exp, effective_at=eff)["blast"]
    if kind == "clock":
        r = ops.tick(conn, advance_minutes=rng.choice([1, 4, 7, 15]))
        return _blast_of(conn, r["change_id"])
    if kind == "template":
        name = rng.choice(list(domain.TEMPLATES))
        doc = copy.deepcopy(load_template(conn, name)["doc"])
        reqs = doc["requirements"]
        if rng.random() < 0.5:
            i = rng.randrange(len(reqs))
            reqs[i]["required"] = not reqs[i]["required"]
        else:
            props = [r["property"] for r in reqs]
            if "history" in props:
                doc["requirements"] = [r for r in reqs if r["property"] != "history"]
            else:
                reqs.append(domain._req("history", required=rng.random() < 0.5))
        return ops.put_template(conn, name, doc)["blast"]
    if kind == "policy":
        pol = copy.deepcopy(load_policy(conn, "transfer_policy")["doc"])
        role = rng.choice(["coordinator", "retrieval", "receiving"])
        prop = rng.choice([p for p, _ in PROPS])
        vis = set(pol["visibility"][role])
        vis.symmetric_difference_update({prop})
        pol["visibility"][role] = sorted(vis)
        return ops.put_policy(conn, "transfer_policy", pol)["blast"]
    if kind == "release":
        rows = conn.execute("SELECT pr.* FROM package_revs pr JOIN packages p ON p.id = pr.package_id WHERE p.case_id = ? AND pr.state = 'draft' "
                            "ORDER BY p.recipient_role, pr.version_no", (case,)).fetchall()
        if not rows:
            raise CoreError("none")
        r = rng.choice(rows)
        ops.release(conn, case, [{"package_rev": r["rev_id"], "content_hash": r["content_hash"]}], "u_referrer")
        return {"affected": []}
    raise ValueError(kind)


if __name__ == "__main__":
    import json
    import time
    t = time.time()
    st, det = run()
    print(json.dumps(st, indent=1), det[:5], f"{time.time() - t:.1f}s")
