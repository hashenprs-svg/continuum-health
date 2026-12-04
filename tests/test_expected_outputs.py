"""I22: independently specified expected outputs. Every expected value below is written out by
hand from the synthetic templates in continuum/app/domain.py and the summary fixture. Nothing
here calls the compiler to produce an expectation.
"""
import copy
import json

import pytest

from continuum.core import ops
from continuum.core.config import load_policy
from continuum.testing.helpers import (ack, block, capture, draft, fresh, head, pkg_id, prepare_complete, release_all, released, version)

COORD = {
    "identity": [("", "Jordan Sample", "")],
    "age": [("", "54", "years")],
    "sex": [("", "male", "")],
    "location": [("", "Wattle Creek Bush Nursing Hospital, emergency bay 2", "")],
    "destination": [("", "Yarra Bend University Hospital", "")],
    "reason_for_transfer": [("", "needs surgical review not available locally", "")],
    "referrer_contact": [("", "Dr Mira Castellan, 03 5550 0142", "")],
    "next_of_kin": [("", "Sam Sample, partner, phone 0491 570 006", "")],
    "infection_precautions": [],
    "documents_sent": [("", "referral letter and observation chart", "")],
}
OBS = [("bp", "128/82", "mmHg"), ("gcs", "15", ""), ("hr", "104", "bpm"), ("rr", "20", "per minute"),
       ("spo2", "96% on room air", ""), ("temp", "38.1", "C")]
MEDS = [("ondansetron", "ondansetron 4 mg IV at 09:25", ""), ("paracetamol", "paracetamol 1 g oral at 09:20", "")]
ALLERGY = [("", "Penicillin, rash, reported by patient", "")]
RETRIEVAL = {
    "identity": COORD["identity"], "age": COORD["age"], "sex": COORD["sex"], "weight": [("", "82", "kg")],
    "location": COORD["location"], "destination": COORD["destination"], "reason_for_transfer": COORD["reason_for_transfer"],
    "clinician_impression": [("", "right lower quadrant pain, possible appendicitis", "")],
    "observation": OBS, "medication_given": MEDS, "allergy": ALLERGY,
    "access": [("", "18 gauge cannula left antecubital fossa", "")], "infection_precautions": [],
    "referrer_contact": COORD["referrer_contact"],
}
RECEIVING = {
    "identity": COORD["identity"], "age": COORD["age"], "sex": COORD["sex"], "weight": [("", "82", "kg")],
    "reason_for_transfer": COORD["reason_for_transfer"], "clinician_impression": RETRIEVAL["clinician_impression"],
    "history": [("", "hypertension, on regular medication", "")], "observation": OBS, "medication_given": MEDS,
    "allergy": ALLERGY, "access": RETRIEVAL["access"],
    "investigations": [("", "FBC and UEC collected, bedside ultrasound inconclusive", "")],
    "pending_results": [("", "CRP and lipase pending", "")], "infection_precautions": [],
    "next_of_kin": COORD["next_of_kin"], "referrer_contact": COORD["referrer_contact"], "documents_sent": COORD["documents_sent"],
}


def project(rev):
    c = json.loads(rev["content_json"])
    return {f["property"]: sorted((e["item"], e["value_text"], e["unit_text"]) for e in f["entries"]) for f in c["fields"]}


def exc(rev):
    return sorted((e["kind"], e["property"], e["item"]) for e in json.loads(rev["exceptions_json"]))


@pytest.fixture
def env(tmp_path):
    conn, cid = fresh(tmp_path)
    yield conn, cid
    conn.close()


def test_expected_coordinator_package(env):
    conn, cid = env
    prepare_complete(conn, cid)
    d = draft(conn, cid, "coordinator")
    assert project(d) == COORD
    assert json.loads(d["missing_json"]) == [] and exc(d) == []
    assert list(project(d)) == ["identity", "age", "sex", "location", "destination", "reason_for_transfer", "referrer_contact",
                                "next_of_kin", "infection_precautions", "documents_sent"]


def test_expected_retrieval_package(env):
    conn, cid = env
    prepare_complete(conn, cid)
    d = draft(conn, cid, "retrieval")
    assert project(d) == RETRIEVAL and json.loads(d["missing_json"]) == [] and exc(d) == []


def test_expected_receiving_package(env):
    conn, cid = env
    prepare_complete(conn, cid)
    d = draft(conn, cid, "receiving")
    assert project(d) == RECEIVING and json.loads(d["missing_json"]) == [] and exc(d) == []


def test_expected_missing_slot_and_unsupported_candidate(env):
    conn, cid = env
    capture(conn, cid)
    ops.accept_all_supported(conn, cid, "u_referrer", version(conn, cid))
    assert json.loads(draft(conn, cid, "coordinator")["missing_json"]) == []
    for role in ("retrieval", "receiving"):
        d = draft(conn, cid, role)
        assert json.loads(d["missing_json"]) == ["allergy"]
        assert exc(d) == [("unsupported_candidate", "allergy", "")]
        assert project(d)["allergy"] == []


def test_expected_disputed_block(env):
    conn, cid = env
    prepare_complete(conn, cid)
    release_all(conn, cid)
    out = ops.dispute(conn, block(conn, cid, "observation", "hr")["rev_id"], "u_receiving", "monitor reading differs")
    assert sorted(a["recipient_role"] for a in out["blast"]["affected"]) == ["receiving", "retrieval"]
    for role in ("retrieval", "receiving"):
        d = draft(conn, cid, role)
        assert exc(d) == [("disputed_input", "observation", "hr")]
        assert project(d)["observation"] == OBS  # last known value remains visible
    assert released(conn, cid, "coordinator")["stale_reason"] is None


def test_expected_expired_block(env):
    conn, cid = env
    prepare_complete(conn, cid)
    ops.add_manual(conn, cid, "infection_precautions", "", "Standard precautions", "", "u_referrer", version(conn, cid), expires_at="2026-12-05T09:30:00Z")
    for role in ("coordinator", "retrieval", "receiving"):
        assert project(draft(conn, cid, role))["infection_precautions"] == [("", "Standard precautions", "")]
    release_all(conn, cid)
    res = ops.tick(conn, advance_minutes=30)
    assert sorted(res["affected"]) == sorted(pkg_id(conn, cid, r) for r in ("coordinator", "retrieval", "receiving"))
    for role in ("coordinator", "retrieval", "receiving"):
        d = draft(conn, cid, role)
        assert project(d)["infection_precautions"] == []
        assert exc(d) == [("expired_input", "infection_precautions", "")]


def test_expected_hidden_field(env):
    conn, cid = env
    prepare_complete(conn, cid)
    pol = copy.deepcopy(load_policy(conn, "transfer_policy")["doc"])
    pol["visibility"]["retrieval"] = [p for p in pol["visibility"]["retrieval"] if p != "weight"]
    ops.put_policy(conn, "transfer_policy", pol)
    d = draft(conn, cid, "retrieval")
    expected = dict(RETRIEVAL)
    del expected["weight"]
    assert project(d) == expected
    assert json.loads(d["content_json"])["withheld_by_policy"] == ["weight"]
    assert "weight" in project(draft(conn, cid, "receiving"))


def test_expected_multi_valued_slot(env):
    conn, cid = env
    prepare_complete(conn, cid)
    coord = head(conn, cid, "coordinator")["rev_id"]
    res = ops.add_manual(conn, cid, "medication_given", "metoclopramide", "metoclopramide 10 mg IV at 09:50", "", "u_referrer", version(conn, cid))
    assert sorted(a["recipient_role"] for a in res["blast"]["affected"]) == ["receiving", "retrieval"]
    assert project(draft(conn, cid, "retrieval"))["medication_given"] == [
        ("metoclopramide", "metoclopramide 10 mg IV at 09:50", ""), ("ondansetron", "ondansetron 4 mg IV at 09:25", ""),
        ("paracetamol", "paracetamol 1 g oral at 09:20", "")]
    assert head(conn, cid, "coordinator")["rev_id"] == coord


def test_expected_demo_correction_medication(env):
    conn, cid = env
    prepare_complete(conn, cid)
    release_all(conn, cid)
    for r in ("coordinator", "retrieval", "receiving"):
        ack(conn, cid, r)
    out = ops.correct(conn, block(conn, cid, "medication_given", "ondansetron")["rev_id"], "u_referrer",
                      "ondansetron 8 mg IV at 09:25", "", version(conn, cid), True)
    b = out["blast"]
    assert sorted(a["recipient_role"] for a in b["affected"]) == ["receiving", "retrieval"]
    assert [u["recipient_role"] for u in b["unaffected"]] == ["coordinator"]
    for a in b["affected"]:
        assert [d["property"] for d in a["diff"]] == ["medication_given"]
        assert (a["stale_version"], a["new_version"]) == (1, 2)
        assert [d["acknowledged_at"] is not None for d in a["deliveries"]] == [True]
    assert project(draft(conn, cid, "retrieval"))["medication_given"] == [
        ("ondansetron", "ondansetron 8 mg IV at 09:25", ""), ("paracetamol", "paracetamol 1 g oral at 09:20", "")]
    assert b["auto_released"] == []


def test_expected_demo_correction_next_of_kin(env):
    conn, cid = env
    prepare_complete(conn, cid)
    release_all(conn, cid)
    out = ops.correct(conn, block(conn, cid, "next_of_kin")["rev_id"], "u_referrer",
                      "Sam Sample, partner, phone 0491 570 156", "", version(conn, cid), True)
    b = out["blast"]
    assert sorted(a["recipient_role"] for a in b["affected"]) == ["coordinator", "receiving"]
    assert [u["recipient_role"] for u in b["unaffected"]] == ["retrieval"]
    assert sorted(b["auto_released"]) == sorted([pkg_id(conn, cid, "coordinator"), pkg_id(conn, cid, "receiving")])
    for role in ("coordinator", "receiving"):
        r = released(conn, cid, role)
        assert (r["version_no"], r["released_by"]) == (2, "policy:transfer_policy:1")
        assert project(r)["next_of_kin"] == [("", "Sam Sample, partner, phone 0491 570 156", "")]
    assert released(conn, cid, "retrieval")["version_no"] == 1
