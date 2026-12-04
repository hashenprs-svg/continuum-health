"""HTTP tests: sessions, authorisation, error format, I20 read time revocation, and the full walkthrough."""
import copy
import os
import sys

import pytest
from fastapi.testclient import TestClient

from continuum.app.main import create_app

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "scripts")))
import demo_walkthrough  # noqa: E402


@pytest.fixture
def app(tmp_path):
    return create_app(str(tmp_path / "api.db"), demo=True)


def login(app, uid):
    c = TestClient(app)
    assert c.post("/api/login", json={"user_id": uid}).status_code == 200
    return c


def walk(app):
    return demo_walkthrough.run(lambda: TestClient(app), out=lambda *_: None)


def test_full_demo_walkthrough_over_http(app):
    counts = walk(app)
    assert counts["steps_passed"] == 8
    assert counts["reissued"] == [{"change": "medication quantity", "reissued": 2, "total": 3}, {"change": "next of kin phone", "reissued": 2, "total": 3}]
    assert counts["unsupported_caught"] == 1 and counts["missing_detected"] == 1


def test_session_required_and_cookie_flags(app):
    c = TestClient(app)
    r = c.get("/api/cases")
    assert r.status_code == 401 and r.json()["error"] == "unauthenticated"
    r = c.post("/api/login", json={"user_id": "u_referrer"})
    sc = r.headers["set-cookie"].lower()
    assert "httponly" in sc and "samesite=strict" in sc
    assert c.get("/api/me").json()["banner"] == "NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY."
    c.post("/api/logout")
    assert c.get("/api/me").status_code == 401


def test_error_format_and_statuses(app):
    ref = login(app, "u_referrer")
    cid = ref.get("/api/cases").json()[0]["id"]
    r = ref.post(f"/api/cases/{cid}/sources", json={"text": "   "})
    assert r.status_code == 422 and set(r.json()) == {"error", "detail"}
    assert ref.get("/api/packages/pr_missing").status_code == 404
    out = login(app, "u_outsider")
    assert out.get(f"/api/cases/{cid}").status_code == 403
    assert out.get("/api/cases").json() == []
    coord = login(app, "u_coord")
    assert coord.post(f"/api/cases/{cid}/release", json={"items": [{"package_rev": "x", "content_hash": "y"}]}).status_code in (403, 404)
    assert coord.get(f"/api/cases/{cid}/blocks").status_code == 403
    assert coord.get(f"/api/cases/{cid}/sources").status_code == 403


def test_demo_routes_off_without_demo_mode(tmp_path):
    a = create_app(str(tmp_path / "nodemo.db"), demo=False)
    c = TestClient(a)
    assert c.post("/api/demo/reset").status_code == 404


def test_stale_ack_returns_409_over_http(app):
    walk(app)
    ret = login(app, "u_retrieval")
    item = ret.get("/api/worklist").json()["packages"][0]
    ref = login(app, "u_referrer")
    cid = ref.get("/api/cases").json()[0]["id"]
    rv = ref.get(f"/api/cases/{cid}").json()["version"]
    blocks = ref.get(f"/api/cases/{cid}/blocks").json()
    hr = [b for b in blocks if b["property"] == "observation" and b["item"] == "hr" and b["state"] == "reviewed"][0]
    assert ref.post(f"/api/blocks/{hr['rev_id']}/dispute", json={"reason": "check", "expected_version": rv - 1}).status_code == 409
    assert ret.post(f"/api/blocks/{hr['rev_id']}/dispute", json={"reason": "monitor differs"}).status_code == 200
    r = ret.post(f"/api/packages/{item['rev_id']}/ack", json={"content_hash": item["content_hash"]})
    assert r.status_code == 409


def _ids(app):
    ref = login(app, "u_referrer")
    cid = ref.get("/api/cases").json()[0]["id"]
    p = {x["recipient_role"]: x for x in ref.get(f"/api/cases/{cid}/packages").json()["packages"]}
    changes = ref.get(f"/api/cases/{cid}/changes").json()
    src = ref.get(f"/api/cases/{cid}/sources").json()[0]["id"]
    return ref, cid, p, changes[0]["id"], src


def test_permission_revocation_participant_removed_denies_historical_reads(app):
    walk(app)
    ref, cid, p, change, src = _ids(app)
    ret = login(app, "u_retrieval")
    coord = login(app, "u_coord")
    ret_rev = p["retrieval"]["released"]["rev_id"]
    old = p["retrieval"]["released"]["prev_rev"]
    # Before revocation the recipient can read current material.
    assert ret.get(f"/api/packages/{ret_rev}").status_code == 200
    assert coord.get(f"/api/cases/{cid}/audit").status_code == 200
    assert ref.post(f"/api/cases/{cid}/participants", json={"user_id": "u_retrieval", "role": "retrieval", "present": False}).status_code == 200
    assert ref.post(f"/api/cases/{cid}/participants", json={"user_id": "u_coord", "role": "coordinator", "present": False}).status_code == 200
    for path in (f"/api/packages/{ret_rev}", f"/api/packages/{ret_rev}/receipt", f"/api/packages/{ret_rev}/diff", f"/api/cases/{cid}",
                 f"/api/cases/{cid}/tasks", f"/api/sources/{src}"):
        assert ret.get(path).status_code == 403, path
    # Historical superseded revision chain is also denied.
    rows = [r for r in ref.get(f"/api/cases/{cid}/audit").json() if r["action"] == "package.release"]
    for r in rows:
        assert ret.get(f"/api/packages/{r['object_ref']}").status_code == 403
    assert ret.get("/api/worklist").json()["packages"] == []
    for path in (f"/api/cases/{cid}/audit", f"/api/cases/{cid}/audit/verify", f"/api/cases/{cid}/graph", f"/api/cases/{cid}/blast?change={change}"):
        assert coord.get(path).status_code == 403, path
    assert old is not None


def test_permission_revocation_policy_hides_field_on_every_route(app):
    walk(app)
    ref, cid, p, change, src = _ids(app)
    # Hide clinician_impression from receiving and remove view_sources and view_graph from the referrer through a policy change.
    from continuum.core import ops
    from continuum.core.config import load_policy
    from continuum.core.db import connect
    conn = connect(app.state.db_path)
    pol = copy.deepcopy(load_policy(conn, "transfer_policy")["doc"])
    pol["visibility"]["receiving"] = [x for x in pol["visibility"]["receiving"] if x != "clinician_impression"]
    pol["actions"]["referrer"] = [a for a in pol["actions"]["referrer"] if a not in ("view_sources", "view_graph")]
    pol["actions"]["coordinator"] = [a for a in pol["actions"]["coordinator"] if a not in ("view_audit", "view_graph")]
    ops.put_policy(conn, "transfer_policy", pol)
    conn.close()
    rec = login(app, "u_receiving")
    revs = [r["object_ref"] for r in ref.get(f"/api/cases/{cid}/audit").json() if r["action"] == "package.release"]
    seen = 0
    for rev in revs:
        r = rec.get(f"/api/packages/{rev}")
        if r.status_code != 200:
            continue
        seen += 1
        assert "clinician_impression" not in [f["property"] for f in r.json()["content"]["fields"]]
        rc = rec.get(f"/api/packages/{rev}/receipt").json()
        assert "clinician_impression" not in [b["property"] for b in rc["blocks"]]
        assert all("appendicitis" not in (b["quoted_span"] or "") for b in rc["blocks"])
        df = rec.get(f"/api/packages/{rev}/diff").json()
        assert "clinician_impression" not in [d["property"] for d in df["diff"]]
    assert seen >= 3  # v1, v2 and v3 of the receiving package, including superseded ones
    assert ref.get(f"/api/sources/{src}").status_code == 403
    assert ref.get(f"/api/cases/{cid}/graph").status_code == 403
    assert ref.get(f"/api/cases/{cid}/blast?change={change}").status_code == 403
    coord = login(app, "u_coord")
    assert coord.get(f"/api/cases/{cid}/audit").status_code == 403


def test_idempotent_release_over_http(app):
    ref, cid, p, *_ = (lambda a: (a[0], a[1], a[2]))(_ids_pre(app))
    items = [{"package_rev": p["coordinator"]["draft"]["rev_id"], "content_hash": p["coordinator"]["draft"]["content_hash"]}]
    a = ref.post(f"/api/cases/{cid}/release", json={"items": items, "idempotency_key": "k"}).json()
    b = ref.post(f"/api/cases/{cid}/release", json={"items": items, "idempotency_key": "k"}).json()
    assert a["release_id"] == b["release_id"] and b["replayed"]
    assert ref.post(f"/api/cases/{cid}/release", json={"items": items, "idempotency_key": "k2"}).status_code == 409


def _ids_pre(app):
    ref = login(app, "u_referrer")
    cid = ref.get("/api/cases").json()[0]["id"]
    p = {x["recipient_role"]: x for x in ref.get(f"/api/cases/{cid}/packages").json()["packages"]}
    return ref, cid, p


def test_static_page_served_with_banner(app):
    r = TestClient(app).get("/")
    assert r.status_code == 200 and "NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY." in r.text


def test_audit_detail_withheld_for_properties_the_viewer_cannot_see(app):
    """I12 and I20: the coordinator may read the audit trail but not medication or allergy detail."""
    walk(app)
    coord = login(app, "u_coord")
    cid = coord.get("/api/cases").json()[0]["id"]
    r = coord.get(f"/api/cases/{cid}/audit")
    assert r.status_code == 200
    text = r.text.lower()
    assert "ondansetron" not in text and "paracetamol" not in text and "allerg" not in text
    assert any(e["detail"] == {"restricted": True} for e in r.json())
    ref = login(app, "u_referrer")
    assert "ondansetron" in ref.get(f"/api/cases/{cid}/audit").text.lower()
    assert ref.get(f"/api/cases/{cid}/audit/verify").json()


def test_demo_controls_refuse_users_outside_every_case(app):
    out = login(app, "u_outsider")
    assert out.post("/api/demo/clock/advance", json={"minutes": 5}).status_code == 403
    assert out.post("/api/demo/faults", json={"kind": "delivery", "key": "x", "on": True}).status_code == 403


def test_task_titles_do_not_name_properties_hidden_from_the_viewer(app):
    """I12: a direct contact task names the changed property; the coordinator cannot see medications."""
    walk(app)
    coord = login(app, "u_coord")
    cid = coord.get("/api/cases").json()[0]["id"]
    for path in (f"/api/cases/{cid}/tasks", "/api/worklist"):
        r = coord.get(path)
        assert r.status_code == 200 and "medication_given" not in r.text
    ref = login(app, "u_referrer")
    assert "medication_given" in ref.get(f"/api/cases/{cid}/tasks").text
