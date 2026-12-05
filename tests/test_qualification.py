"""Final qualification tests: I25 clinical review, administrative path isolation (B), task case check (G)."""
import copy
import json
import os

import pytest
from fastapi.testclient import TestClient

from continuum.app import domain
from continuum.app.extractors import FixtureExtractor, RuleExtractor
from continuum.app.main import create_app
from continuum.core import ops
from continuum.core.config import load_policy
from continuum.core.errors import Invalid, NotAuthorised, NotFound
from continuum.testing.helpers import (ack, block, capture, confirm_supported, draft, fresh, pkg_id, prepare_complete, release_all, released, version)

FIX = os.path.join(os.path.dirname(__file__), "..", "continuum", "app", "fixtures", "adversarial")


@pytest.fixture
def env(tmp_path):
    conn, cid = fresh(tmp_path)
    yield conn, cid
    conn.close()


def _ready(conn, cid):
    prepare_complete(conn, cid)
    release_all(conn, cid)
    for r in ("coordinator", "retrieval", "receiving"):
        ack(conn, cid, r)


# ---------- A: I25 ----------

def test_i25_policy_has_versioned_bulk_allowlist(env):
    conn, _ = env
    pol = load_policy(conn, "transfer_policy")
    assert pol["version"] == 2 and pol["doc"]["bulk_accept_allowlist"] == ["next_of_kin", "referrer_contact", "documents_sent"]
    doc = copy.deepcopy(pol["doc"])
    for bad in (["observation"], ["identity"], ["allergy"]):
        with pytest.raises(Invalid):
            ops.put_policy(conn, "transfer_policy", dict(doc, bulk_accept_allowlist=bad))


def test_i25_bulk_accept_leaves_every_clinical_and_identity_candidate(env):
    conn, cid = env
    capture(conn, cid)
    res = ops.accept_all_supported(conn, cid, "u_referrer", version(conn, cid))
    props = {conn.execute("SELECT property FROM block_revs WHERE rev_id = ?", (r,)).fetchone()["property"] for r in res["accepted"]}
    assert props == {"next_of_kin", "referrer_contact", "documents_sent"}
    left = conn.execute("SELECT property, state FROM block_revs WHERE case_id = ? AND property NOT IN ('next_of_kin','referrer_contact','documents_sent')", (cid,)).fetchall()
    assert left and all(r["state"] == "candidate" for r in left)
    assert "identity" in {r["property"] for r in left}
    assert {c["property"] for c in res["needs_individual_confirmation"]} >= {"identity", "observation", "medication_given", "allergy"}


def test_i25_review_accept_without_confirm_meaning_is_rejected(env):
    conn, cid = env
    capture(conn, cid)
    hr = block(conn, cid, "observation", "hr", state="candidate")
    with pytest.raises(Invalid):
        ops.review(conn, hr["rev_id"], "accept", "u_referrer", version(conn, cid))
    ops.review(conn, hr["rev_id"], "accept", "u_referrer", version(conn, cid), confirm_meaning=True)
    ev = conn.execute("SELECT detail_json FROM audit WHERE object_ref = ? AND action = 'block.reviewed'", (hr["rev_id"],)).fetchone()
    detail = json.loads(ev["detail_json"])
    assert detail["confirmed_meaning"] is True and "104" not in ev["detail_json"]


def test_i25_review_accept_without_confirm_meaning_is_422_over_http(tmp_path):
    app = create_app(str(tmp_path / "q.db"), demo=True)
    c = TestClient(app)
    c.post("/api/login", json={"user_id": "u_referrer"})
    cid = c.get("/api/cases").json()[0]["id"]
    text = c.get("/api/demo/summary-text").json()["text"]
    sid = c.post(f"/api/cases/{cid}/sources", json={"text": text}).json()["source_id"]
    c.post(f"/api/cases/{cid}/sources/{sid}/propose")
    blk = [b for b in c.get(f"/api/cases/{cid}/blocks").json() if b["property"] == "medication_given"][0]
    v = c.get(f"/api/cases/{cid}").json()["version"]
    r = c.post(f"/api/blocks/{blk['rev_id']}/review", json={"decision": "accept", "expected_version": v})
    assert r.status_code == 422 and r.json()["error"] == "invalid"
    r = c.post(f"/api/blocks/{blk['rev_id']}/review", json={"decision": "accept", "expected_version": v, "confirm_meaning": True})
    assert r.status_code == 200


@pytest.mark.parametrize("name", ["negation.txt", "historical.txt", "misassociation.txt", "contradiction.txt"])
def test_i25_bulk_accept_takes_none_of_the_misleading_candidates(env, name):
    conn, _ = env
    parts = [(u, r) for u, _n, _o, r in domain.USERS if r]
    cid = ops.create_case(conn, "transfer", "adversarial", "org_wattle", "u_referrer", "transfer_policy", parts, domain.PACKAGE_SPECS)
    with open(os.path.join(FIX, name), encoding="utf-8") as f:
        src = ops.ingest(conn, cid, f.read(), "u_referrer")
    res = ops.propose(conn, cid, src["source_id"], [FixtureExtractor(), RuleExtractor()], "u_referrer")
    misleading = [c for c in res["candidates"] if c["property"] in ("allergy", "observation", "medication_given", "weight")]
    assert misleading and all(c["passed"] for c in misleading)  # all pass the span check
    bulk = ops.accept_all_supported(conn, cid, "u_referrer", version(conn, cid))
    assert bulk["accepted"] == []
    assert {c["rev_id"] for c in misleading} <= {c["rev_id"] for c in bulk["needs_individual_confirmation"]}


def test_i25_contradiction_conflicts_once_both_confirmed_individually(env):
    conn, _ = env
    parts = [(u, r) for u, _n, _o, r in domain.USERS if r]
    cid = ops.create_case(conn, "transfer", "adversarial", "org_wattle", "u_referrer", "transfer_policy", parts, domain.PACKAGE_SPECS)
    with open(os.path.join(FIX, "contradiction.txt"), encoding="utf-8") as f:
        src = ops.ingest(conn, cid, f.read(), "u_referrer")
    ops.propose(conn, cid, src["source_id"], [FixtureExtractor()], "u_referrer")
    for r in conn.execute("SELECT rev_id FROM block_revs WHERE case_id = ? AND property = 'weight'", (cid,)).fetchall():
        ops.review(conn, r["rev_id"], "accept", "u_referrer", version(conn, cid), confirm_meaning=True)
    ex = json.loads(draft(conn, cid, "retrieval")["exceptions_json"])
    assert [e["property"] for e in ex if e["kind"] == "conflicting_values"] == ["weight"]


# ---------- B: administrative path cannot change clinical information ----------

def test_correction_never_changes_property_or_item(env, tmp_path):
    conn, cid = env
    _ready(conn, cid)
    med = block(conn, cid, "medication_given", "ondansetron")
    out = ops.correct(conn, med["rev_id"], "u_referrer", "ondansetron 8 mg IV at 09:25", "", version(conn, cid), True)
    new = conn.execute("SELECT property, item, supersedes_rev FROM block_revs WHERE rev_id = ?", (out["new_rev_id"],)).fetchone()
    assert (new["property"], new["item"], new["supersedes_rev"]) == ("medication_given", "ondansetron", med["rev_id"])
    import sqlite3
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("UPDATE block_revs SET property = 'next_of_kin' WHERE rev_id = ?", (out["new_rev_id"],))


def test_correction_body_cannot_redirect_property_over_http(tmp_path):
    app = create_app(str(tmp_path / "b.db"), demo=True)
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
    import demo_walkthrough
    demo_walkthrough.run(lambda: TestClient(app), out=lambda *_: None)
    c = TestClient(app)
    c.post("/api/login", json={"user_id": "u_referrer"})
    cid = c.get("/api/cases").json()[0]["id"]
    nok = [b for b in c.get(f"/api/cases/{cid}/blocks").json() if b["property"] == "next_of_kin" and b["state"] == "reviewed"][0]
    v = c.get(f"/api/cases/{cid}").json()["version"]
    r = c.post(f"/api/blocks/{nok['rev_id']}/correct", json={"value_text": "Sam Sample, partner, phone 0400 000 999", "expected_version": v,
                                                          "submit_reviewed": True, "property": "medication_given", "item": "ondansetron"})
    assert r.status_code == 200
    new = [b for b in c.get(f"/api/cases/{cid}/blocks").json() if b["rev_id"] == r.json()["new_rev_id"]][0]
    assert (new["property"], new["item"]) == ("next_of_kin", "")


def test_auto_release_waits_when_clinical_correction_pending_on_same_package(env):
    conn, cid = env
    _ready(conn, cid)
    old_recv = released(conn, cid, "receiving")
    ops.correct(conn, block(conn, cid, "medication_given", "ondansetron")["rev_id"], "u_referrer", "ondansetron 8 mg IV at 09:25", "", version(conn, cid), True)
    out = ops.correct(conn, block(conn, cid, "next_of_kin")["rev_id"], "u_referrer", "Sam Sample, partner, phone 0400 000 132", "", version(conn, cid), True)
    auto = set(out["blast"]["auto_released"])
    assert pkg_id(conn, cid, "receiving") not in auto and pkg_id(conn, cid, "coordinator") in auto
    recv = released(conn, cid, "receiving")
    assert recv["rev_id"] == old_recv["rev_id"] and recv["stale_reason"]
    meds = [f for f in json.loads(recv["content_json"])["fields"] if f["property"] == "medication_given"][0]["entries"]
    assert "ondansetron 4 mg IV at 09:25" in [e["value_text"] for e in meds]  # the administrative change did not carry the clinical one out
    d = draft(conn, cid, "receiving")
    changed = {x["property"] for x in json.loads(json.dumps([e for e in out["blast"]["affected"] if e["recipient_role"] == "receiving"][0]["diff"]))}
    assert changed == {"medication_given", "next_of_kin"} and d["state"] == "draft"


def test_auto_release_waits_when_clinical_dispute_pending(env):
    conn, cid = env
    _ready(conn, cid)
    ops.dispute(conn, block(conn, cid, "observation", "hr")["rev_id"], "u_receiving", "monitor reading differs")
    out = ops.correct(conn, block(conn, cid, "next_of_kin")["rev_id"], "u_referrer", "Sam Sample, partner, phone 0400 000 132", "", version(conn, cid), True)
    assert pkg_id(conn, cid, "receiving") not in out["blast"]["auto_released"]
    assert released(conn, cid, "receiving")["version_no"] == 1


def test_auto_release_never_fires_with_conflicting_clinical_input(env):
    conn, cid = env
    _ready(conn, cid)
    ops.add_manual(conn, cid, "observation", "hr", "110", "bpm", "u_referrer", version(conn, cid))  # conflicts with HR 104
    ex = json.loads(draft(conn, cid, "receiving")["exceptions_json"])
    assert any(e["kind"] == "conflicting_values" for e in ex)
    out = ops.correct(conn, block(conn, cid, "next_of_kin")["rev_id"], "u_referrer", "Sam Sample, partner, phone 0400 000 132", "", version(conn, cid), True)
    assert pkg_id(conn, cid, "receiving") not in out["blast"]["auto_released"]
    assert draft(conn, cid, "receiving") is not None


def test_user_without_permission_cannot_correct_allowlisted_field(env):
    conn, cid = env
    _ready(conn, cid)
    nok = block(conn, cid, "next_of_kin")
    for u in ("u_coord", "u_retrieval", "u_receiving", "u_outsider"):
        with pytest.raises(NotAuthorised):
            ops.correct(conn, nok["rev_id"], u, "Sam Sample, partner, phone 0400 000 999", "", version(conn, cid), True)
    pol = copy.deepcopy(load_policy(conn, "transfer_policy")["doc"])
    pol["actions"]["coordinator"] = pol["actions"]["coordinator"] + ["correct"]
    ops.put_policy(conn, "transfer_policy", pol)
    release_all(conn, cid)
    with pytest.raises(NotAuthorised):  # correct without review permission cannot submit as reviewed
        ops.correct(conn, nok["rev_id"], "u_coord", "Sam Sample, partner, phone 0400 000 999", "", version(conn, cid), True)
    out = ops.correct(conn, nok["rev_id"], "u_coord", "Sam Sample, partner, phone 0400 000 999", "", version(conn, cid), False)
    assert out["blast"]["auto_released"] == []  # old value disputed, new value only a candidate


# ---------- G: task references stay within their case ----------

def test_task_cannot_reference_package_from_another_case(env, tmp_path):
    conn, cid = env
    parts = [(u, r) for u, _n, _o, r in domain.USERS if r]
    other = ops.create_case(conn, "transfer", "Other synthetic", "org_wattle", "u_referrer", "transfer_policy", parts, domain.PACKAGE_SPECS)
    foreign = draft(conn, other, "coordinator")["rev_id"]
    with pytest.raises(NotFound):
        ops.assign_task(conn, cid, "Look at this", "u_referrer", owner_role="coordinator", package_rev_id=foreign)
    with pytest.raises(NotFound):
        ops.assign_task(conn, cid, "Look at this", "u_referrer", owner_role="coordinator", package_rev_id="pr_does_not_exist")
    own = draft(conn, cid, "coordinator")["rev_id"]
    assert ops.assign_task(conn, cid, "Own package", "u_referrer", owner_role="coordinator", package_rev_id=own)["task_id"]
    app = create_app(str(tmp_path / "t.db"), demo=True)
    c = TestClient(app)
    c.post("/api/login", json={"user_id": "u_referrer"})
    cid2 = c.get("/api/cases").json()[0]["id"]
    r = c.post(f"/api/cases/{cid2}/tasks", json={"title": "x", "owner_role": "coordinator", "package_rev_id": foreign})
    assert r.status_code == 404
