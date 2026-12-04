"""Secondary demonstration: credentialling through the same CONTINUUM Core (no interface).

Run from the project root: python examples/credential_demo.py
Synthetic doctor, two fictional hospitals with different requirement templates.
Shows: one set of reviewed evidence compiled into two packages, different missing lists, a review
scoped to hospital A that is not eligible at hospital B, and an insurance expiry by clock that
makes exactly the dependent package stale.
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from continuum.core import ops  # noqa: E402
from continuum.core.compiler import heads  # noqa: E402
from continuum.core.db import connect, init_schema  # noqa: E402

E = "evidence"
CLASSES = {"identity": E, "registration": E, "qualification": E, "indemnity_insurance": E, "references": E,
           "immunisation": E, "scope_of_practice_letter": E}


def req(p, required=True, multi=False):
    return {"property": p, "required": required, "multi": multi, "consequence": E, "accept_states": ["reviewed", "disputed"]}


TEMPLATE_A = {"label": "Synthetic credential template, Fictional Hospital A",
              "requirements": [req("identity"), req("registration"), req("qualification"), req("indemnity_insurance"),
                               req("references", multi=True), req("scope_of_practice_letter")]}
TEMPLATE_B = {"label": "Synthetic credential template, Fictional Hospital B",
              "requirements": [req("identity"), req("registration"), req("qualification"), req("references", multi=True), req("immunisation")]}
POLICY = {
    "label": "Synthetic credential policy", "property_class": CLASSES,
    "actions": {"officer": ["view_case", "view_blocks", "view_sources", "view_all_packages", "view_audit", "view_graph", "ingest",
                            "propose", "review", "add_manual", "release", "dispute", "correct", "assign_task"],
                "hospital_a": ["view_case", "open", "ack", "dispute"], "hospital_b": ["view_case", "open", "ack", "dispute"]},
    "visibility": {"officer": "*", "hospital_a": list(CLASSES), "hospital_b": list(CLASSES)},
    "ack_due_minutes": {}, "admin_auto_release": False, "auto_release_allowlist": [],
}


def build(conn):
    init_schema(conn, "2026-12-05T09:00:00Z")
    for oid, name in [("org_office", "Fictional Credentialling Office"), ("org_a", "Fictional Hospital A"), ("org_b", "Fictional Hospital B")]:
        conn.execute("INSERT INTO orgs(id, name) VALUES (?,?)", (oid, name))
    for uid, name, org in [("u_officer", "Demo credentialling officer", "org_office"), ("u_a", "Demo medical admin, Hospital A", "org_a"),
                           ("u_b", "Demo medical admin, Hospital B", "org_b")]:
        conn.execute("INSERT INTO users(id, name, org_id) VALUES (?,?,?)", (uid, name, org))
    ops.put_template(conn, "cred_hospital_a", TEMPLATE_A)
    ops.put_template(conn, "cred_hospital_b", TEMPLATE_B)
    ops.put_policy(conn, "credential_policy", POLICY)
    case = ops.create_case(conn, "credential_application", "Dr Rowan Example (synthetic applicant)", "org_office", "u_officer", "credential_policy",
                           [("u_officer", "officer"), ("u_a", "hospital_a"), ("u_b", "hospital_b")],
                           [{"recipient_role": "hospital_a", "template_name": "cred_hospital_a", "context_org_id": "org_a"},
                            {"recipient_role": "hospital_b", "template_name": "cred_hospital_b", "context_org_id": "org_b"}])
    v = lambda: conn.execute("SELECT version FROM cases WHERE id = ?", (case,)).fetchone()["version"]
    add = lambda prop, val, item="", **kw: ops.add_manual(conn, case, prop, item, val, "", "u_officer", v(), **kw)
    add("identity", "Dr Rowan Example", scope_org_id=ops.UNSCOPED)
    add("registration", "Synthetic registration MED0000000, general", scope_org_id=ops.UNSCOPED)
    add("qualification", "Synthetic MBBS, Fictional University", scope_org_id=ops.UNSCOPED)
    insurance = add("indemnity_insurance", "Synthetic indemnity policy IND-000, valid to 10:00", scope_org_id=ops.UNSCOPED,
                    expires_at="2026-12-05T10:00:00Z")
    add("references", "Reference from Dr Example Referee One", item="ref1", scope_org_id=ops.UNSCOPED)
    scoped = add("references", "Reference checked by Hospital A medical admin", item="ref2", scope_org_id="org_a")
    return case, insurance, scoped


def content(conn, case, role):
    import json
    pkg = conn.execute("SELECT id FROM packages WHERE case_id = ? AND recipient_role = ?", (case, role)).fetchone()["id"]
    return json.loads(heads(conn, case)[pkg]["content_json"]), pkg


def run(conn, out=print):
    case, insurance, scoped = build(conn)
    a, pa = content(conn, case, "hospital_a")
    b, pb = content(conn, case, "hospital_b")
    shared = sorted({e["rev_id"] for f in a["fields"] for e in f["entries"]} & {e["rev_id"] for f in b["fields"] for e in f["entries"]})
    report = {"case": case, "shared_reviewed_blocks": len(shared), "missing_a": a["missing"], "missing_b": b["missing"],
              "scoped_review_exception_b": [e for e in b["exceptions"] if e["kind"] == "review_out_of_scope"],
              "refs_a": sorted(e["item"] for f in a["fields"] if f["property"] == "references" for e in f["entries"]),
              "refs_b": sorted(e["item"] for f in b["fields"] if f["property"] == "references" for e in f["entries"])}
    for role in ("hospital_a", "hospital_b"):
        _c, pid = content(conn, case, role)
        d = heads(conn, case)[pid]
        ops.release(conn, case, [{"package_rev": d["rev_id"], "content_hash": d["content_hash"]}], "u_officer")
    tick = ops.tick(conn, advance_minutes=61)
    report["stale_after_expiry"] = sorted("hospital_a" if p == pa else "hospital_b" if p == pb else p for p in tick["affected"])
    a2, _ = content(conn, case, "hospital_a")
    report["missing_a_after_expiry"] = a2["missing"]
    out("CONTINUUM Core, credential example (synthetic)")
    out(f"  Same reviewed evidence in both packages: {report['shared_reviewed_blocks']} shared block revisions")
    out(f"  Missing at Hospital A: {', '.join(report['missing_a']) or 'none'}")
    out(f"  Missing at Hospital B: {', '.join(report['missing_b']) or 'none'}")
    out(f"  Reference reviewed with scope Hospital A: eligible at A (references {report['refs_a']}), not eligible at B (references {report['refs_b']}, "
        f"{len(report['scoped_review_exception_b'])} out of scope exception)")
    out(f"  Insurance expiry by simulated clock made stale: {', '.join(report['stale_after_expiry'])}; Hospital A now missing: {', '.join(report['missing_a_after_expiry'])}")
    out("  Core code changes needed: one, recorded in DECISION_LOG.md (unscoped review marker for add_manual).")
    return report


if __name__ == "__main__":
    c = connect(":memory:")
    run(c)
