"""Drive the eight step CONTINUUM demo through the HTTP API and print each result.

Usage (from the project root):
  python scripts/demo_walkthrough.py                 runs in process against a fresh temporary database
  python scripts/demo_walkthrough.py URL             runs against a server started with ./run.sh, for example http://127.0.0.1:8000
The server must run in demo mode (CONTINUUM_DEMO=1, which run.sh sets). The walkthrough resets the demo data first.
Synthetic data only.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

ROLES = {"referrer": "u_referrer", "coordinator": "u_coord", "retrieval": "u_retrieval", "receiving": "u_receiving"}


class StepFailed(AssertionError):
    pass


def expect(cond, msg):
    if not cond:
        raise StepFailed(msg)


def run(make_client, out=print):
    """make_client() returns a fresh HTTP client with its own cookie jar. Returns structural counts."""
    counts = {"capture_events": 0, "review_actions": 0, "bulk_accepted": 0, "individual_confirmations": 0, "packages_produced": 0, "reissued": [], "acks_preserved": 0,
              "missing_detected": 0, "unsupported_caught": 0, "steps_passed": 0}
    anon = make_client()
    r = anon.post("/api/demo/reset")
    expect(r.status_code == 200, f"reset failed: {r.status_code} {r.text}")
    c = {}
    for role, uid in ROLES.items():
        c[role] = make_client()
        r = c[role].post("/api/login", json={"user_id": uid})
        expect(r.status_code == 200, f"login {uid} failed")
    ref = c["referrer"]

    def j(resp, ok=(200,)):
        expect(resp.status_code in ok, f"{resp.request.method} {resp.request.url.path} returned {resp.status_code}: {resp.text[:300]}")
        return resp.json()

    case_id = j(ref.get("/api/cases"))[0]["id"]
    ver = lambda: j(ref.get(f"/api/cases/{case_id}"))["version"]

    def pk(client=ref):
        return {p["recipient_role"]: p for p in j(client.get(f"/api/cases/{case_id}/packages"))["packages"]}

    # Step 1
    text = j(ref.get("/api/demo/summary-text"))["text"]
    src = j(ref.post(f"/api/cases/{case_id}/sources", json={"text": text}))
    counts["capture_events"] += 1
    prop = j(ref.post(f"/api/cases/{case_id}/sources/{src['source_id']}/propose"))
    unsupported = [x for x in prop["candidates"] if not x["passed"]]
    counts["unsupported_caught"] += len(unsupported)
    acc = j(ref.post(f"/api/cases/{case_id}/blocks/accept-supported", json={"expected_version": ver()}))
    counts["review_actions"] += 1
    counts["bulk_accepted"] = len(acc["accepted"])
    counts["individual_confirmations"] = 0
    for cand in acc["needs_individual_confirmation"]:
        if not cand["text_found_in_source"]:
            continue
        r = ref.post(f"/api/blocks/{cand['rev_id']}/review", json={"decision": "accept", "expected_version": ver()})
        expect(r.status_code == 422, "a clinical value must not be accepted without confirm_meaning")
        j(ref.post(f"/api/blocks/{cand['rev_id']}/review", json={"decision": "accept", "confirm_meaning": True, "expected_version": ver()}))
        counts["individual_confirmations"] += 1
        counts["review_actions"] += 1
    miss = j(ref.get(f"/api/cases/{case_id}/packages"))["consolidated_missing"]
    counts["missing_detected"] = len(miss)
    expect(miss == [{"property": "allergy", "roles": ["receiving", "retrieval"]}], f"unexpected missing list {miss}")
    out(f"1. Captured once. Extractor: {prop['origin']}. {len(prop['candidates'])} candidates: {counts['bulk_accepted']} low risk administrative "
        f"values bulk accepted, {counts['individual_confirmations']} clinical and identity values confirmed one by one, "
        f"{len(unsupported)} unsupported held back ({', '.join(x['property'] for x in unsupported)}). "
        f"Missing, listed once: allergy for retrieval and receiving.")
    counts["steps_passed"] += 1

    # Step 2
    before = {k: v["draft"]["rev_id"] for k, v in pk().items()}
    for u in unsupported:
        j(ref.post(f"/api/blocks/{u['rev_id']}/review", json={"decision": "reject", "expected_version": ver()}))
        counts["review_actions"] += 1
    j(ref.post(f"/api/cases/{case_id}/blocks", json={"property": "allergy", "value_text": "Penicillin, rash, reported by patient", "expected_version": ver()}))
    counts["review_actions"] += 1
    after = {k: v["draft"]["rev_id"] for k, v in pk().items()}
    changed = sorted(k for k in after if after[k] != before[k])
    expect(changed == ["receiving", "retrieval"], f"step 2 changed {changed}")
    expect(j(ref.get(f"/api/cases/{case_id}/packages"))["consolidated_missing"] == [], "missing list not empty after allergy")
    out("2. Allergy added manually. Retrieval and receiving drafts updated. Coordinator draft unchanged (same revision), it never asked for allergy.")
    counts["steps_passed"] += 1

    # Step 3
    p = pk()
    items = [{"package_rev": p[r]["draft"]["rev_id"], "content_hash": p[r]["draft"]["content_hash"]} for r in ("coordinator", "retrieval", "receiving")]
    rel = j(ref.post(f"/api/cases/{case_id}/release", json={"items": items, "idempotency_key": "demo-release-1"}))
    counts["packages_produced"] += len(rel["released"])
    for role in ("coordinator", "retrieval", "receiving"):
        wl = j(c[role].get("/api/worklist"))
        item = wl["packages"][0]
        j(c[role].post(f"/api/packages/{item['rev_id']}/open"))
        j(c[role].post(f"/api/packages/{item['rev_id']}/ack", json={"content_hash": item["content_hash"], "idempotency_key": f"ack-{item['rev_id']}"}))
    states = {r: v["released"]["deliveries"][0]["label"] for r, v in pk().items()}
    expect(set(states.values()) == {"Acknowledged"}, f"step 3 states {states}")
    out(f"3. One release action covered 3 packages ({rel['status_text']}). Each recipient opened and acknowledged version 1.")
    counts["steps_passed"] += 1

    # Step 4
    blocks = j(ref.get(f"/api/cases/{case_id}/blocks"))
    med = [b for b in blocks if b["property"] == "medication_given" and b["item"] == "ondansetron" and b["state"] == "reviewed"][0]
    corr = j(ref.post(f"/api/blocks/{med['rev_id']}/correct", json={"value_text": "ondansetron 8 mg IV at 09:25", "expected_version": ver(), "submit_reviewed": True}))
    blast = j(ref.get(f"/api/cases/{case_id}/blast", params={"change": corr["change_id"]}))
    aff = sorted(a["recipient_role"] for a in blast["affected"])
    una = [u["recipient_role"] for u in blast["unaffected"]]
    expect(aff == ["receiving", "retrieval"] and una == ["coordinator"], f"step 4 affected {aff} unaffected {una}")
    expect(corr["direct_contact"]["notice"] == "Direct communication required. Use the existing escalation process.", "missing direct contact notice")
    coord = pk()["coordinator"]["released"]
    expect(not coord["stale"] and coord["version_no"] == 1 and coord["deliveries"][0]["acknowledged_at"], "coordinator should be unchanged and acknowledged")
    wl = j(c["retrieval"].get("/api/worklist"))["packages"][0]
    expect(wl["stale"] and "Direct communication required" in wl["stale_notice"], "retrieval worklist should show the stale warning")
    graph = j(ref.get(f"/api/cases/{case_id}/graph", params={"change": corr["change_id"]}))
    expect({g["recipient_role"]: g["label"] for g in graph["packages"]}["coordinator"] == "unchanged, acknowledgement preserved", "graph label")
    counts["reissued"].append({"change": "medication quantity", "reissued": len(aff), "total": 3})
    counts["acks_preserved"] += 1
    out(f"4. Ondansetron quantity corrected. Stale: {', '.join(aff)} (warning and direct communication notice shown). "
        f"Unchanged, acknowledgement preserved: coordinator v1. Direct contact task created for the referrer.")
    counts["steps_passed"] += 1

    # Step 5
    p = pk()
    items = [{"package_rev": p[r]["draft"]["rev_id"], "content_hash": p[r]["draft"]["content_hash"]} for r in ("retrieval", "receiving")]
    rel2 = j(ref.post(f"/api/cases/{case_id}/release", json={"items": items, "idempotency_key": "demo-release-2"}))
    counts["packages_produced"] += len(rel2["released"])
    item = j(c["receiving"].get("/api/worklist"))["packages"][0]
    expect(item["version_no"] == 2 and [d["property"] for d in item["diff"]] == ["medication_given"], "receiving should see v2 with a medication diff")
    j(c["receiving"].post(f"/api/packages/{item['rev_id']}/ack", json={"content_hash": item["content_hash"], "idempotency_key": "ack-recv-v2"}))
    out("5. Version 2 of retrieval and receiving released together. Receiving acknowledged version 2. Retrieval has not acknowledged.")
    counts["steps_passed"] += 1

    # Step 6
    tick = j(ref.post("/api/demo/clock/advance", json={"minutes": 20}))
    over_ref = [o["recipient_role"] for o in j(ref.get("/api/worklist"))["overdue"]]
    over_coord = [o["recipient_role"] for o in j(c["coordinator"].get("/api/worklist"))["overdue"]]
    tasks = [t for t in j(c["coordinator"].get("/api/worklist"))["tasks"] if t["kind"] == "ack_overdue_followup"]
    expect(over_ref == ["retrieval"] and over_coord == ["retrieval"] and len(tasks) == 1, f"step 6 overdue {over_ref} {over_coord} tasks {len(tasks)}")
    out(f"6. Clock advanced 20 minutes to {tick['now']}. Retrieval acknowledgement overdue on referrer and coordinator dashboards. "
        f"Administrative follow up task created for the coordinator by rule {tasks[0]['origin']} (not accepted, nothing reassigned).")
    counts["steps_passed"] += 1

    # Step 7
    blocks = j(ref.get(f"/api/cases/{case_id}/blocks"))
    nok = [b for b in blocks if b["property"] == "next_of_kin" and b["state"] == "reviewed"][0]
    corr2 = j(ref.post(f"/api/blocks/{nok['rev_id']}/correct", json={"value_text": "Sam Sample, partner, phone 0400 000 132", "expected_version": ver(), "submit_reviewed": True}))
    blast2 = j(ref.get(f"/api/cases/{case_id}/blast", params={"change": corr2["change_id"]}))
    aff2 = sorted(a["recipient_role"] for a in blast2["affected"])
    actors = sorted({a["auto_released"]["actor"] for a in blast2["affected"] if a.get("auto_released")})
    expect(aff2 == ["coordinator", "receiving"] and actors == ["policy:transfer_policy:2"], f"step 7 {aff2} {actors}")
    expect(corr2["direct_contact"] is None, "administrative correction should not create a clinical direct contact task")
    p = pk()
    counts["packages_produced"] += 2
    counts["reissued"].append({"change": "next of kin phone", "reissued": len(aff2), "total": 3})
    out(f"7. Next of kin phone corrected. Reissued automatically: {', '.join(aff2)}, actor {actors[0]} (allowlisted administrative field). "
        f"Retrieval untouched at v{p['retrieval']['released']['version_no']}.")
    counts["steps_passed"] += 1

    # Step 8
    rc = j(ref.get(f"/api/packages/{p['receiving']['released']['rev_id']}/receipt"))
    av = j(ref.get(f"/api/cases/{case_id}/audit/verify"))
    case = j(ref.get(f"/api/cases/{case_id}"))
    expect(av["ok"] and "does not certify" in rc["footer"], "receipt or audit check failed")
    expect(case["attestations"]["clinical_acceptance"]["label"].startswith("Not recorded in CONTINUUM"), "attestation label")
    out(f"8. Receipt for receiving v{rc['version_no']}: {len(rc['blocks'])} blocks with lineage, release by {rc['release']['actor']}. "
        f"Audit chain verified over {av['checked']} events. Clinical acceptance: {case['attestations']['clinical_acceptance']['label']}")
    counts["steps_passed"] += 1
    counts["audit_events"] = av["checked"]
    return counts


def main():
    if len(sys.argv) > 1:
        import httpx
        base = sys.argv[1].rstrip("/")
        make = lambda: httpx.Client(base_url=base, timeout=30)
    else:
        from fastapi.testclient import TestClient
        from continuum.app.main import create_app
        tmp = tempfile.mkdtemp(prefix="continuum_walk_")
        application = create_app(os.path.join(tmp, "walk.db"), demo=True)
        make = lambda: TestClient(application)
    try:
        counts = run(make)
    except StepFailed as e:
        print(f"WALKTHROUGH FAILED: {e}")
        sys.exit(1)
    print(f"Walkthrough complete: {counts['steps_passed']} of 8 steps passed.")


if __name__ == "__main__":
    main()
