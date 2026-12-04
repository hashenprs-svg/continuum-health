"""Shared test helpers (synthetic data only)."""
import hashlib

from continuum.app import seed as seedmod
from continuum.app.extractors import FixtureExtractor, RuleExtractor
from continuum.core import ops
from continuum.core.db import connect


def fresh(tmp_path):
    conn = connect(str(tmp_path / "t.db"))
    case_id = seedmod.seed(conn)
    return conn, case_id


def version(conn, case_id):
    return conn.execute("SELECT version FROM cases WHERE id = ?", (case_id,)).fetchone()["version"]


def capture(conn, case_id, text=None):
    text = text or seedmod.summary_text()
    src = ops.ingest(conn, case_id, text, "u_referrer")
    res = ops.propose(conn, case_id, src["source_id"], [FixtureExtractor(), RuleExtractor()], "u_referrer")
    return src, res


def block(conn, case_id, prop, item="", state="reviewed"):
    return conn.execute("SELECT * FROM block_revs WHERE case_id = ? AND property = ? AND item = ? AND state = ? ORDER BY seq DESC LIMIT 1",
                        (case_id, prop, item, state)).fetchone()


def pkg_id(conn, case_id, role):
    return conn.execute("SELECT id FROM packages WHERE case_id = ? AND recipient_role = ?", (case_id, role)).fetchone()["id"]


def head(conn, case_id, role):
    from continuum.core.compiler import heads
    return heads(conn, case_id)[pkg_id(conn, case_id, role)]


def draft(conn, case_id, role):
    return conn.execute("SELECT * FROM package_revs WHERE package_id = ? AND state = 'draft'", (pkg_id(conn, case_id, role),)).fetchone()


def released(conn, case_id, role):
    return conn.execute("SELECT * FROM package_revs WHERE package_id = ? AND state = 'released'", (pkg_id(conn, case_id, role),)).fetchone()


def confirm_supported(conn, case_id, skip=()):
    """I25: bulk accept the allowlisted administrative candidates, then confirm every other supported
    candidate individually with confirm_meaning, except rev ids or (property, item) pairs in skip."""
    bulk = ops.accept_all_supported(conn, case_id, "u_referrer", version(conn, case_id))
    confirmed = []
    for c in bulk["needs_individual_confirmation"]:
        if not c["text_found_in_source"] or c["rev_id"] in skip or (c["property"], c["item"]) in skip:
            continue
        ops.review(conn, c["rev_id"], "accept", "u_referrer", version(conn, case_id), confirm_meaning=True)
        confirmed.append(c["rev_id"])
    return {"bulk": bulk["accepted"], "confirmed": confirmed}


def prepare_complete(conn, case_id):
    """Steps 1 and 2 of the demo: capture, confirm supported values, reject the unsupported allergy, add allergy manually."""
    capture(conn, case_id)
    confirm_supported(conn, case_id)
    bad = conn.execute("SELECT rev_id FROM block_revs WHERE case_id = ? AND property = 'allergy' AND state = 'candidate'", (case_id,)).fetchone()
    if bad:
        ops.review(conn, bad["rev_id"], "reject", "u_referrer", version(conn, case_id))
    ops.add_manual(conn, case_id, "allergy", "", "Penicillin, rash, reported by patient", "", "u_referrer", version(conn, case_id))


def release_all(conn, case_id, roles=("coordinator", "retrieval", "receiving"), key=None):
    items = []
    for r in roles:
        d = draft(conn, case_id, r)
        items.append({"package_rev": d["rev_id"], "content_hash": d["content_hash"]})
    return ops.release(conn, case_id, items, "u_referrer", idem_key=key)


USER_FOR = {"coordinator": "u_coord", "retrieval": "u_retrieval", "receiving": "u_receiving"}


def ack(conn, case_id, role):
    r = released(conn, case_id, role)
    ops.open_package(conn, r["rev_id"], USER_FOR[role])
    return ops.acknowledge(conn, r["rev_id"], r["content_hash"], USER_FOR[role], idem_key=f"ack-{r['rev_id']}")


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()
