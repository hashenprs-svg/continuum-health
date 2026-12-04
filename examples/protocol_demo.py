"""Minimal protocol example on the same CONTINUUM Core (no interface, no generated text).

Run from the project root: python examples/protocol_demo.py
Two fictional hospitals each hold a synthetic protocol passage. Each page is stored as an immutable
source whose first line records document, version and page. A fictional document owner reviews the
passage block (method rule, span checked). A compile for one hospital context returns only that
hospital's current passage verbatim with provenance. A revised document or a dispute makes exactly
the dependent output stale.
"""
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from continuum.core import ops  # noqa: E402
from continuum.core.compiler import heads  # noqa: E402
from continuum.core.db import connect, init_schema  # noqa: E402

CLASSES = {"passage_hospital_a": "document", "passage_hospital_b": "document"}
POLICY = {"label": "Synthetic protocol policy", "property_class": CLASSES,
          "actions": {"owner": ["view_case", "view_blocks", "view_sources", "view_all_packages", "view_audit", "view_graph", "ingest", "propose",
                                "review", "release", "dispute", "correct"],
                      "reader_a": ["view_case", "open", "ack", "dispute"], "reader_b": ["view_case", "open", "ack", "dispute"]},
          "visibility": {"owner": "*", "reader_a": ["passage_hospital_a"], "reader_b": ["passage_hospital_b"]},
          "ack_due_minutes": {}, "admin_auto_release": False, "auto_release_allowlist": []}
PAGES = {
    "a_v3": ("Document: Fictional Hospital A synthetic escalation protocol | Version: 3 | Page: 12",
             "Synthetic passage A. Contact the on call registrar through switchboard extension 4000."),
    "a_v4": ("Document: Fictional Hospital A synthetic escalation protocol | Version: 4 | Page: 12",
             "Synthetic passage A. Contact the on call registrar through switchboard extension 4100."),
    "b_v7": ("Document: Fictional Hospital B synthetic escalation protocol | Version: 7 | Page: 3",
             "Synthetic passage B. Page the duty consultant through the operator."),
}


class PassageRule:
    """Deterministic rule: the passage is everything after the location header line."""
    name, method, label = "protocol_rule", "rule", "Deterministic rules"

    def __init__(self, prop):
        self.prop = prop

    def extract(self, text, **_):
        start = text.index("\n") + 1
        return [{"property": self.prop, "item": "", "value_text": text[start:], "unit_text": "", "span_start": start, "span_end": len(text)}]


def page(conn, case, key, prop):
    header, body = PAGES[key]
    src = ops.ingest(conn, case, header + "\n" + body, "u_owner", kind="protocol_page")
    res = ops.propose(conn, case, src["source_id"], [PassageRule(prop)], "u_owner")
    return src["source_id"], res["candidates"][0]["rev_id"]


def build(conn):
    init_schema(conn, "2026-12-05T09:00:00Z")
    for oid, name in [("org_docs", "Fictional Document Office"), ("org_a", "Fictional Hospital A"), ("org_b", "Fictional Hospital B")]:
        conn.execute("INSERT INTO orgs(id, name) VALUES (?,?)", (oid, name))
    for uid, org in [("u_owner", "org_docs"), ("u_ra", "org_a"), ("u_rb", "org_b")]:
        conn.execute("INSERT INTO users(id, name, org_id) VALUES (?,?,?)", (uid, f"Demo {uid}", org))
    for name, prop in (("protocol_a", "passage_hospital_a"), ("protocol_b", "passage_hospital_b")):
        ops.put_template(conn, name, {"requirements": [{"property": prop, "required": True, "multi": False, "consequence": "document"}]})
    ops.put_policy(conn, "protocol_policy", POLICY)
    case = ops.create_case(conn, "protocol_query", "Synthetic escalation protocol lookup", "org_docs", "u_owner", "protocol_policy",
                           [("u_owner", "owner"), ("u_ra", "reader_a"), ("u_rb", "reader_b")],
                           [{"recipient_role": "reader_a", "template_name": "protocol_a"}, {"recipient_role": "reader_b", "template_name": "protocol_b"}])
    v = lambda: conn.execute("SELECT version FROM cases WHERE id = ?", (case,)).fetchone()["version"]
    _sa, ra = page(conn, case, "a_v3", "passage_hospital_a")
    _sb, rb = page(conn, case, "b_v7", "passage_hospital_b")
    ops.review(conn, ra, "accept", "u_owner", v(), confirm_meaning=True)
    ops.review(conn, rb, "accept", "u_owner", v(), confirm_meaning=True)
    return case, ra, rb, v


def output(conn, case, role):
    pid = conn.execute("SELECT id FROM packages WHERE case_id = ? AND recipient_role = ?", (case, role)).fetchone()["id"]
    h = heads(conn, case)[pid]
    c = json.loads(h["content_json"])
    receipt = json.loads(h["receipt_json"])
    blk = receipt["blocks"][0] if receipt["blocks"] else None
    src = conn.execute("SELECT content FROM sources WHERE id = ?", (blk["source_id"],)).fetchone()["content"] if blk else ""
    return {"package_id": pid, "rev": h, "passages": [e["value_text"] for f in c["fields"] for e in f["entries"]],
            "provenance": src.split("\n", 1)[0] if blk else None, "quoted_span": blk["quoted_span"] if blk else None}


def run(conn, out=print):
    case, ra, rb, v = build(conn)
    a, b = output(conn, case, "reader_a"), output(conn, case, "reader_b")
    for o in (a, b):
        ops.release(conn, case, [{"package_rev": o["rev"]["rev_id"], "content_hash": o["rev"]["content_hash"]}], "u_owner")
    report = {"a_passages": a["passages"], "a_provenance": a["provenance"], "b_passages": b["passages"], "b_provenance": b["provenance"],
              "verbatim": a["passages"] == [a["quoted_span"]]}
    # Revised document for Hospital A: version 4 replaces version 3 through the same correction path.
    header, body = PAGES["a_v4"]
    src = ops.ingest(conn, case, header + "\n" + body, "u_owner", kind="protocol_page")
    text = header + "\n" + body
    res = ops.correct(conn, ra, "u_owner", body, "", v(), True, src["source_id"], len(header) + 1, len(text))
    report["stale_after_revision"] = sorted(x["recipient_role"] for x in res["blast"]["affected"])
    report["a_after_revision"] = output(conn, case, "reader_a")["provenance"]
    res = ops.dispute(conn, rb, "u_rb", "Synthetic dispute: operator process changed")
    report["stale_after_dispute"] = sorted(x["recipient_role"] for x in res["blast"]["affected"])
    out("CONTINUUM Core, protocol example (synthetic, no generated text)")
    out(f"  Hospital A context returns: {report['a_passages']} from '{report['a_provenance']}'")
    out(f"  Hospital B context returns: {report['b_passages']} from '{report['b_provenance']}'")
    out(f"  Revised Hospital A document made stale: {report['stale_after_revision']}; draft now cites '{report['a_after_revision']}'")
    out(f"  Dispute on Hospital B passage made stale: {report['stale_after_dispute']}")
    return report


if __name__ == "__main__":
    run(connect(":memory:"))
