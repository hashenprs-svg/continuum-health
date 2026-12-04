"""Core tests named after the items in directive section 14 and the invariants I1 to I24."""
import copy
import json
import sqlite3

import pytest

from continuum.app import domain
from continuum.core import audit, compiler, ops, views
from continuum.core.config import load_policy, load_template
from continuum.core.errors import Conflict, Invalid, NotAuthorised, NotFound
from continuum.testing.helpers import (ack, block, capture, draft, fresh, head, pkg_id, prepare_complete, release_all, released, version)


@pytest.fixture
def env(tmp_path):
    conn, case_id = fresh(tmp_path)
    yield conn, case_id
    conn.close()


def _content(rev):
    return json.loads(rev["content_json"])


def _ready(conn, case_id):
    prepare_complete(conn, case_id)
    release_all(conn, case_id)
    for r in ("coordinator", "retrieval", "receiving"):
        ack(conn, case_id, r)


def test_missing_evidence_allergy_listed_once_for_two_roles(env):
    conn, cid = env
    capture(conn, cid)
    ops.accept_all_supported(conn, cid, "u_referrer", version(conn, cid))
    miss = {r: json.loads(draft(conn, cid, r)["missing_json"]) for r in ("coordinator", "retrieval", "receiving")}
    assert miss == {"coordinator": [], "retrieval": ["allergy"], "receiving": ["allergy"]}


def test_unsupported_extraction_cannot_be_accepted_and_is_flagged(env):
    conn, cid = env
    capture(conn, cid)
    bad = block(conn, cid, "allergy", state="candidate")
    assert json.loads(bad["checks_json"])["passed"] is False
    with pytest.raises(Invalid):
        ops.review(conn, bad["rev_id"], "accept", "u_referrer", version(conn, cid))
    ex = json.loads(draft(conn, cid, "retrieval")["exceptions_json"])
    assert {"kind": "unsupported_candidate", "property": "allergy", "item": "", "rev_id": bad["rev_id"]} in ex
    # Manual replacement is recorded with method manual and the clinician's identity.
    r = ops.review(conn, bad["rev_id"], "replace", "u_referrer", version(conn, cid), manual_value="Penicillin, rash")
    new = conn.execute("SELECT * FROM block_revs WHERE rev_id = ?", (r["new_rev_id"],)).fetchone()
    assert (new["method"], new["state"], new["reviewed_by"], new["supersedes_rev"]) == ("manual", "reviewed", "u_referrer", bad["rev_id"])


def test_candidates_start_as_candidate_and_need_reviewer(env):
    conn, cid = env
    _, res = capture(conn, cid)
    states = {conn.execute("SELECT state FROM block_revs WHERE rev_id = ?", (c["rev_id"],)).fetchone()["state"] for c in res["candidates"]}
    assert states == {"candidate"}
    with pytest.raises(NotAuthorised):
        ops.review(conn, res["candidates"][0]["rev_id"], "accept", "u_coord", version(conn, cid))


def test_wrong_case_association_source_and_release_rejected(env):
    conn, cid = env
    parts = [(u, r) for u, _n, _o, r in domain.USERS if r]
    other = ops.create_case(conn, "transfer", "Other synthetic", "org_wattle", "u_referrer", "transfer_policy", parts, domain.PACKAGE_SPECS)
    src = ops.ingest(conn, other, "Synthetic other note. HR 70 bpm.", "u_referrer")
    from continuum.app.extractors import RuleExtractor
    with pytest.raises(NotFound):
        ops.propose(conn, cid, src["source_id"], [RuleExtractor()], "u_referrer")
    d = draft(conn, other, "coordinator")
    with pytest.raises(NotFound):
        ops.release(conn, cid, [{"package_rev": d["rev_id"], "content_hash": d["content_hash"]}], "u_referrer")


def test_cross_institution_access_denied(env):
    conn, cid = env
    with pytest.raises(NotAuthorised):
        views.case_view(conn, cid, "u_outsider")
    with pytest.raises(NotAuthorised):
        ops.ingest(conn, cid, "text", "u_outsider")
    with pytest.raises(NotAuthorised):
        views.audit_view(conn, cid, "u_outsider")


def test_cross_role_access_denied(env):
    conn, cid = env
    prepare_complete(conn, cid)
    release_all(conn, cid)
    coord_rev = released(conn, cid, "coordinator")
    with pytest.raises(NotAuthorised):
        views.package_view(conn, coord_rev["rev_id"], "u_retrieval")
    with pytest.raises(NotAuthorised):
        ops.acknowledge(conn, coord_rev["rev_id"], coord_rev["content_hash"], "u_retrieval")
    with pytest.raises(NotAuthorised):
        views.list_blocks(conn, cid, "u_receiving")
    with pytest.raises(NotAuthorised):
        views.package_view(conn, draft(conn, cid, "coordinator")["rev_id"] if draft(conn, cid, "coordinator") else coord_rev["rev_id"], "u_outsider")


def test_expired_evidence_makes_dependent_packages_stale(env):
    conn, cid = env
    _ready(conn, cid)
    ops.add_manual(conn, cid, "infection_precautions", "", "Standard precautions", "", "u_referrer", version(conn, cid),
                   expires_at="2026-12-05T09:30:00Z")
    release_all(conn, cid)
    res = ops.tick(conn, advance_minutes=31)
    assert set(res["affected"]) == {pkg_id(conn, cid, r) for r in ("coordinator", "retrieval", "receiving")}
    ex = json.loads(draft(conn, cid, "receiving")["exceptions_json"])
    assert any(e["kind"] == "expired_input" and e["property"] == "infection_precautions" for e in ex)


def test_disputed_source_flags_stale_without_approval_and_blocks_release(env):
    conn, cid = env
    _ready(conn, cid)
    rev = block(conn, cid, "observation", "hr")
    out = ops.dispute(conn, rev["rev_id"], "u_retrieval", "HR on monitor differs")
    assert {a["recipient_role"] for a in out["blast"]["affected"]} == {"retrieval", "receiving"}
    assert out["direct_contact"]["notice"] == ops.DIRECT_CONTACT_NOTICE
    assert released(conn, cid, "retrieval")["stale_reason"].startswith("Disputed: observation")
    d = draft(conn, cid, "retrieval")
    entry = [f for f in _content(d)["fields"] if f["property"] == "observation"][0]["entries"]
    assert any(e["state"] == "disputed" and e["warning"] for e in entry)  # last known value stays visible (I13)
    with pytest.raises(Conflict):
        ops.release(conn, cid, [{"package_rev": d["rev_id"], "content_hash": d["content_hash"]}], "u_referrer")
    task = conn.execute("SELECT * FROM tasks WHERE id = ?", (out["direct_contact"]["task_id"],)).fetchone()
    assert task["owner_user_id"] == "u_retrieval" and task["completed_at"] is None


def test_changed_requirements_only_affect_packages_using_template(env):
    conn, cid = env
    _ready(conn, cid)
    doc = copy.deepcopy(load_template(conn, "transfer_coordinator")["doc"])
    doc["requirements"].append(domain._req("weight"))
    res = ops.put_template(conn, "transfer_coordinator", doc)
    assert [a["recipient_role"] for a in res["blast"]["affected"]] == ["coordinator"]


def test_newly_available_evidence_affects_incomplete_output_only(env):
    conn, cid = env
    capture(conn, cid)
    ops.accept_all_supported(conn, cid, "u_referrer", version(conn, cid))
    coord_before = head(conn, cid, "coordinator")["rev_id"]
    res = ops.add_manual(conn, cid, "allergy", "", "Penicillin, rash", "", "u_referrer", version(conn, cid))
    assert {a["recipient_role"] for a in res["blast"]["affected"]} == {"retrieval", "receiving"}
    assert head(conn, cid, "coordinator")["rev_id"] == coord_before
    assert json.loads(draft(conn, cid, "retrieval")["missing_json"]) == []


def test_source_version_change_correction_cites_new_source(env):
    conn, cid = env
    _ready(conn, cid)
    text2 = "Synthetic update: repeat weight 80 kg on bed scale."
    src = ops.ingest(conn, cid, text2, "u_referrer")
    w = block(conn, cid, "weight")
    s = text2.index("weight 80 kg")
    with pytest.raises(Invalid):
        ops.correct(conn, w["rev_id"], "u_referrer", "81", "kg", version(conn, cid), True, src["source_id"], s, s + 12)
    out = ops.correct(conn, w["rev_id"], "u_referrer", "80", "kg", version(conn, cid), True, src["source_id"], s, s + 12)
    assert {a["recipient_role"] for a in out["blast"]["affected"]} == {"retrieval", "receiving"}
    new = conn.execute("SELECT * FROM block_revs WHERE rev_id = ?", (out["new_rev_id"],)).fetchone()
    assert new["source_id"] == src["source_id"] and new["supersedes_rev"] == w["rev_id"]


def test_permission_revocation_through_policy_change(env):
    conn, cid = env
    _ready(conn, cid)
    pol = copy.deepcopy(load_policy(conn, "transfer_policy")["doc"])
    pol["visibility"]["receiving"] = [p for p in pol["visibility"]["receiving"] if p != "next_of_kin"]
    ops.put_policy(conn, "transfer_policy", pol)
    rev = released(conn, cid, "receiving")  # historical v1, now stale
    assert rev["stale_reason"] and rev["version_no"] == 1
    view = views.package_view(conn, rev["rev_id"], "u_receiving")
    assert "next_of_kin" not in [f["property"] for f in view["content"]["fields"]]
    assert "next_of_kin" in view["content"]["redacted_now"]
    d = draft(conn, cid, "receiving")
    assert "next_of_kin" in _content(d)["withheld_by_policy"]


def test_duplicate_events_idempotent_release_and_acknowledge(env):
    conn, cid = env
    prepare_complete(conn, cid)
    a = release_all(conn, cid, key="rel-1")
    b = ops.release(conn, cid, [{"package_rev": "ignored", "content_hash": "x"}], "u_referrer", idem_key="rel-1")
    assert b["release_id"] == a["release_id"] and b["replayed"]
    assert conn.execute("SELECT COUNT(*) AS n FROM releases").fetchone()["n"] == 1
    r = released(conn, cid, "retrieval")
    x = ops.acknowledge(conn, r["rev_id"], r["content_hash"], "u_retrieval", idem_key="k1")
    y = ops.acknowledge(conn, r["rev_id"], r["content_hash"], "u_retrieval", idem_key="k1")
    assert x["acknowledged_at"] == y["acknowledged_at"] and y["replayed"]
    assert conn.execute("SELECT COUNT(*) AS n FROM audit WHERE action = 'delivery.acknowledged'").fetchone()["n"] == 1


def test_concurrent_edits_stale_expected_version(env):
    conn, cid = env
    capture(conn, cid)
    v = version(conn, cid)
    c1, c2 = [r["rev_id"] for r in conn.execute("SELECT rev_id FROM block_revs WHERE case_id = ? AND state = 'candidate' LIMIT 2", (cid,))]
    ops.review(conn, c1, "accept", "u_referrer", v)
    with pytest.raises(Conflict):
        ops.review(conn, c2, "accept", "u_referrer", v)


def test_stale_acknowledgement_rejected(env):
    conn, cid = env
    prepare_complete(conn, cid)
    release_all(conn, cid)
    v1 = released(conn, cid, "retrieval")
    med = block(conn, cid, "medication_given", "ondansetron")
    ops.correct(conn, med["rev_id"], "u_referrer", "ondansetron 8 mg IV at 09:25", "", version(conn, cid), True)
    with pytest.raises(Conflict):
        ops.acknowledge(conn, v1["rev_id"], v1["content_hash"], "u_retrieval")  # stale
    release_all(conn, cid, roles=("retrieval",))
    with pytest.raises(Conflict):
        ops.acknowledge(conn, v1["rev_id"], v1["content_hash"], "u_retrieval")  # superseded
    v2 = released(conn, cid, "retrieval")
    with pytest.raises(Conflict):
        ops.acknowledge(conn, v2["rev_id"], v1["content_hash"], "u_retrieval")  # wrong hash
    d = conn.execute("SELECT acknowledged_at FROM deliveries WHERE package_rev_id = ? AND user_id = 'u_retrieval'", (v2["rev_id"],)).fetchone()
    assert d["acknowledged_at"] is None


def test_unauthorised_release(env):
    conn, cid = env
    prepare_complete(conn, cid)
    d = draft(conn, cid, "coordinator")
    with pytest.raises(NotAuthorised):
        ops.release(conn, cid, [{"package_rev": d["rev_id"], "content_hash": d["content_hash"]}], "u_coord")
    with pytest.raises(Conflict):
        ops.release(conn, cid, [{"package_rev": d["rev_id"], "content_hash": "0" * 64}], "u_referrer")


def test_simulated_delivery_failure_shown_explicitly(env):
    conn, cid = env
    prepare_complete(conn, cid)
    ops.set_fault(conn, "delivery", "retrieval")
    release_all(conn, cid)
    r = released(conn, cid, "retrieval")
    pk = views.list_packages(conn, cid, "u_referrer")
    ret = [p for p in pk if p["recipient_role"] == "retrieval"][0]
    assert ret["released"]["deliveries"][0]["label"] == "Delivery failed: not available in worklist"
    assert views.worklist(conn, "u_retrieval")["packages"] == []
    with pytest.raises(Conflict):
        ops.acknowledge(conn, r["rev_id"], r["content_hash"], "u_retrieval")
    ops.set_fault(conn, "delivery", "retrieval", on=False)
    ops.redeliver(conn, r["rev_id"], "u_retrieval", "u_referrer")
    assert views.worklist(conn, "u_retrieval")["packages"][0]["delivery"]["label"] == "Available in worklist, not opened"


def test_unacknowledged_correction_and_overdue_escalation(env):
    conn, cid = env
    _ready(conn, cid)
    med = block(conn, cid, "medication_given", "ondansetron")
    ops.correct(conn, med["rev_id"], "u_referrer", "ondansetron 8 mg IV at 09:25", "", version(conn, cid), True)
    release_all(conn, cid, roles=("retrieval", "receiving"))
    ack(conn, cid, "receiving")
    res = ops.tick(conn, advance_minutes=20)
    assert len(res["followup_tasks"]) == 1
    t = conn.execute("SELECT * FROM tasks WHERE id = ?", (res["followup_tasks"][0],)).fetchone()
    assert (t["owner_role"], t["owner_user_id"], t["origin"], t["accepted_at"]) == ("coordinator", None, "ack_overdue_followup_v1", None)
    assert t["assigned_by"] == "policy:transfer_policy:1"
    for u in ("u_referrer", "u_coord"):
        assert [o["recipient_role"] for o in views.worklist(conn, u)["overdue"]] == ["retrieval"]
    assert ops.tick(conn, advance_minutes=5)["followup_tasks"] == []  # no duplicates


def test_unrelated_outputs_untouched_same_revision_hash_and_acknowledgements(env):
    conn, cid = env
    _ready(conn, cid)
    before = released(conn, cid, "coordinator")
    acks_before = [dict(r) for r in conn.execute("SELECT * FROM deliveries WHERE package_rev_id = ?", (before["rev_id"],))]
    med = block(conn, cid, "medication_given", "ondansetron")
    out = ops.correct(conn, med["rev_id"], "u_referrer", "ondansetron 8 mg IV at 09:25", "", version(conn, cid), True)
    after = released(conn, cid, "coordinator")
    assert (after["rev_id"], after["content_hash"], after["stale_reason"]) == (before["rev_id"], before["content_hash"], None)
    assert [dict(r) for r in conn.execute("SELECT * FROM deliveries WHERE package_rev_id = ?", (after["rev_id"],))] == acks_before
    assert draft(conn, cid, "coordinator") is None
    assert [u["recipient_role"] for u in out["blast"]["unaffected"]] == ["coordinator"]


def test_clinical_responsibility_boundaries(env):
    conn, cid = env
    _ready(conn, cid)
    att = views.attestation_status(conn, cid)
    assert att["clinical_acceptance"]["label"] == ops.NOT_RECORDED and att["transfer_of_care"]["label"] == ops.NOT_RECORDED
    # Acknowledgement does not imply acceptance or transfer of care (I8).
    assert conn.execute("SELECT COUNT(*) AS n FROM attestations").fetchone()["n"] == 0
    for u in ("u_referrer", "u_coord", "u_retrieval"):
        with pytest.raises(NotAuthorised):
            ops.attest(conn, cid, "clinical_acceptance", u)
    ops.attest(conn, cid, "clinical_acceptance", "u_receiving", "synthetic attestation")
    att = views.attestation_status(conn, cid)
    assert att["clinical_acceptance"]["recorded"] and not att["transfer_of_care"]["recorded"]
    # I10: an unaccepted task stays with the assigner; declining returns it to the assigner.
    t = ops.assign_task(conn, cid, "Confirm bed number", "u_referrer", owner_role="receiving")
    row = views.tasks_view(conn, cid, "u_referrer")
    assert [x["status"] for x in row if x["id"] == t["task_id"]] == ["Not accepted. Remains with u_referrer"]
    with pytest.raises(Conflict):
        ops.complete_task(conn, t["task_id"], "u_receiving")
    ops.decline_task(conn, t["task_id"], "u_receiving")
    row = views.tasks_view(conn, cid, "u_referrer")
    assert [x["status"] for x in row if x["id"] == t["task_id"]] == ["Declined. Remains with u_referrer"]
    # Direct contact task is never completed by the system (I14).
    med = block(conn, cid, "medication_given", "ondansetron")
    out = ops.correct(conn, med["rev_id"], "u_referrer", "ondansetron 8 mg IV at 09:25", "", version(conn, cid), True)
    ops.tick(conn, advance_minutes=60)
    assert conn.execute("SELECT completed_at FROM tasks WHERE id = ?", (out["direct_contact"]["task_id"],)).fetchone()["completed_at"] is None


def test_audit_chain_tamper_detection(env):
    conn, cid = env
    prepare_complete(conn, cid)
    assert audit.verify(conn)["ok"]
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("UPDATE audit SET actor = 'mallory' WHERE id = 3")
    conn.execute("DROP TRIGGER t_audit_noupd")  # simulate an attacker with file access
    conn.execute("UPDATE audit SET actor = 'mallory' WHERE id = 3")
    v = audit.verify(conn)
    assert v["ok"] is False and v["broken_at"] == 3


def test_audit_holds_identifiers_not_clinical_text(env):
    conn, cid = env
    prepare_complete(conn, cid)
    blob = " ".join(r["detail_json"] for r in conn.execute("SELECT detail_json FROM audit"))
    for phrase in ("appendicitis", "ondansetron 4 mg", "Penicillin", "0491 570 006", "Jordan Sample"):
        assert phrase not in blob


def test_immutability_of_revisions_and_sources(env):
    conn, cid = env
    prepare_complete(conn, cid)
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("UPDATE block_revs SET value_text = 'x'")
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("UPDATE sources SET content = 'x'")
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("UPDATE package_revs SET content_json = '{}'")


def test_verbatim_values_no_normalisation(env):
    conn, cid = env
    capture(conn, cid)
    t = block(conn, cid, "observation", "temp", state="candidate")
    assert (t["value_text"], t["unit_text"]) == ("38.1", "C")


def test_approval_never_carries_forward(env):
    conn, cid = env
    prepare_complete(conn, cid)
    release_all(conn, cid)
    med = block(conn, cid, "medication_given", "ondansetron")
    ops.correct(conn, med["rev_id"], "u_referrer", "ondansetron 8 mg IV at 09:25", "", version(conn, cid), True)
    d = draft(conn, cid, "retrieval")
    assert d["state"] == "draft" and d["released_by"] is None


# ---------- I21: explicit allowlist for administrative auto release ----------

def test_auto_release_only_for_allowlisted_admin_fields(env):
    conn, cid = env
    _ready(conn, cid)
    nok = block(conn, cid, "next_of_kin")
    out = ops.correct(conn, nok["rev_id"], "u_referrer", "Sam Sample, partner, phone 0491 570 156", "", version(conn, cid), True)
    rel = {a["recipient_role"]: a.get("auto_released") for a in out["blast"]["affected"]}
    assert set(rel) == {"coordinator", "receiving"}
    for r in rel.values():
        assert r["actor"] == "policy:transfer_policy:1" and r["policy"]["sha256"]
    assert out["direct_contact"] is None
    # identity is tagged administrative but not allowlisted: it must wait.
    ident = block(conn, cid, "identity")
    out = ops.correct(conn, ident["rev_id"], "u_referrer", "Jordan Sample-Smith", "", version(conn, cid), True)
    assert all(not a.get("auto_released") for a in out["blast"]["affected"])
    assert draft(conn, cid, "coordinator") is not None


def test_auto_release_waits_for_admin_field_not_on_allowlist(env):
    conn, cid = env
    pol = copy.deepcopy(load_policy(conn, "transfer_policy")["doc"])
    pol["auto_release_allowlist"] = ["referrer_contact", "documents_sent"]
    ops.put_policy(conn, "transfer_policy", pol)
    _ready(conn, cid)
    nok = block(conn, cid, "next_of_kin")
    out = ops.correct(conn, nok["rev_id"], "u_referrer", "Sam Sample, partner, phone 0491 570 156", "", version(conn, cid), True)
    assert out["blast"]["auto_released"] == []
    assert draft(conn, cid, "coordinator") is not None


def test_policy_rejects_non_admin_or_protected_allowlist(env):
    conn, cid = env
    pol = copy.deepcopy(load_policy(conn, "transfer_policy")["doc"])
    for bad in (["allergy"], ["identity"], ["weight"]):
        with pytest.raises(Invalid):
            ops.put_policy(conn, "transfer_policy", dict(pol, auto_release_allowlist=bad))


# ---------- I23: release revalidates the fingerprint at commit ----------

def _stale_draft_after(conn, cid, mutate):
    prepare_complete(conn, cid)
    d = draft(conn, cid, "receiving")
    compiler.AFFECTED_HOOKS[:] = []
    mutate()
    return d


def _raw_release(conn, cid, d):
    with pytest.raises(Conflict) as e:
        ops.release(conn, cid, [{"package_rev": d["rev_id"], "content_hash": d["content_hash"]}], "u_referrer")
    return str(e.value.detail)


def test_release_revalidation_block_state_changed(env):
    conn, cid = env
    prepare_complete(conn, cid)
    d = draft(conn, cid, "receiving")
    # Change a supporting block state behind the compiler's back (simulates a race).
    rev = block(conn, cid, "access")
    conn.execute("UPDATE block_revs SET state = 'disputed' WHERE rev_id = ?", (rev["rev_id"],))
    assert "changed since this draft was compiled" in _raw_release(conn, cid, d)


def test_release_revalidation_policy_changed(env):
    conn, cid = env
    prepare_complete(conn, cid)
    d = draft(conn, cid, "receiving")
    pol = load_policy(conn, "transfer_policy")["doc"]
    conn.execute("INSERT INTO policies(id, version, json, sha256) VALUES ('transfer_policy', 99, ?, 'changed')", (json.dumps(pol),))
    assert "changed since this draft was compiled" in _raw_release(conn, cid, d)


def test_release_revalidation_template_changed(env):
    conn, cid = env
    prepare_complete(conn, cid)
    d = draft(conn, cid, "receiving")
    t = load_template(conn, "transfer_receiving")["doc"]
    conn.execute("INSERT INTO templates(id, name, version, json, sha256) VALUES ('transfer_receiving@99', 'transfer_receiving', 99, ?, 'changed')", (json.dumps(t),))
    assert "changed since this draft was compiled" in _raw_release(conn, cid, d)


def test_release_revalidation_input_expired(env):
    conn, cid = env
    prepare_complete(conn, cid)
    ops.add_manual(conn, cid, "infection_precautions", "", "Standard precautions", "", "u_referrer", version(conn, cid), expires_at="2026-12-05T09:10:00Z")
    d = draft(conn, cid, "receiving")
    from continuum.core import clock
    with conn:
        pass
    clock.set_now(conn, "2026-12-05T09:11:00Z")  # time passes without a tick
    assert "changed since this draft was compiled" in _raw_release(conn, cid, d)
