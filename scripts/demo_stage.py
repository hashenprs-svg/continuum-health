"""Pre stage the 90 second judged demo through the real HTTP API, then optionally run its live beats.

Usage (from the project root):
  python scripts/demo_stage.py URL            stage a server started with ./run.sh, for example http://127.0.0.1:8000
  python scripts/demo_stage.py URL beats      stage, then perform the seven live beats as a rehearsal
  python scripts/demo_stage.py                stage and run the beats in process against a temporary database

Staging resets the demo, captures the synthetic summary as the referrer, proposes candidates,
confirms every supported clinical and identity candidate individually except heart rate,
bulk accepts the allowlisted administrative ones, and leaves the unsupported allergy candidate held.
Every state shown afterwards is produced by real operations. Synthetic data only.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

USERS = {"referrer": "u_referrer", "coordinator": "u_coord", "retrieval": "u_retrieval", "receiving": "u_receiving"}


class BeatFailed(AssertionError):
    pass


def _check(cond, msg):
    if not cond:
        raise BeatFailed(msg)


def _j(resp):
    _check(resp.status_code == 200, f"{resp.request.method} {resp.request.url.path} returned {resp.status_code}: {resp.text[:300]}")
    return resp.json()


def stage(make_client, out=print):
    anon = make_client()
    _j(anon.post("/api/demo/reset"))
    ref = make_client()
    _j(ref.post("/api/login", json={"user_id": USERS["referrer"]}))
    cid = _j(ref.get("/api/cases"))[0]["id"]
    ver = lambda: _j(ref.get(f"/api/cases/{cid}"))["version"]
    text = _j(ref.get("/api/demo/summary-text"))["text"]
    sid = _j(ref.post(f"/api/cases/{cid}/sources", json={"text": text}))["source_id"]
    prop = _j(ref.post(f"/api/cases/{cid}/sources/{sid}/propose"))
    bulk = _j(ref.post(f"/api/cases/{cid}/blocks/accept-supported", json={"expected_version": ver()}))
    confirmed, held = 0, []
    for c in bulk["needs_individual_confirmation"]:
        if not c["text_found_in_source"] or (c["property"], c["item"]) == ("observation", "hr"):
            held.append(f"{c['property']}{'/' + c['item'] if c['item'] else ''}")
            continue
        _j(ref.post(f"/api/blocks/{c['rev_id']}/review", json={"decision": "accept", "confirm_meaning": True, "expected_version": ver()}))
        confirmed += 1
    pk = _j(ref.get(f"/api/cases/{cid}/packages"))
    state = {"case_id": cid, "extractor": prop["origin"], "candidates": len(prop["candidates"]), "bulk_accepted": len(bulk["accepted"]),
             "individually_confirmed": confirmed, "held_as_candidate": sorted(held), "consolidated_missing": pk["consolidated_missing"]}
    out(f"Staged case {cid}. Extractor: {state['extractor']}. {state['candidates']} candidates: {state['bulk_accepted']} administrative values bulk accepted, "
        f"{confirmed} clinical and identity values confirmed one by one. Held as candidate: {', '.join(state['held_as_candidate'])}. "
        f"Missing: {', '.join(m['property'] + ' for ' + ' and '.join(m['roles']) for m in state['consolidated_missing']) or 'none'}.")
    return state, ref


def run_beats(make_client, out=print):
    """Stage, then perform the seven live beats exactly as the runbook describes. Returns per beat results."""
    state, ref = stage(make_client, out)
    cid = state["case_id"]
    ver = lambda: _j(ref.get(f"/api/cases/{cid}"))["version"]
    blocks = lambda: _j(ref.get(f"/api/cases/{cid}/blocks"))
    pk = lambda: {p["recipient_role"]: p for p in _j(ref.get(f"/api/cases/{cid}/packages"))["packages"]}
    beats = []

    def done(n, text, ok=True):
        beats.append({"beat": n, "result": text, "passed": ok})
        out(f"Beat {n}: {text}")

    hr = [b for b in blocks() if b["property"] == "observation" and b["item"] == "hr" and b["state"] == "candidate"]
    _check(len(hr) == 1 and hr[0]["checks"]["passed"], "heart rate should be held as a supported candidate")
    _j(ref.post(f"/api/blocks/{hr[0]['rev_id']}/review", json={"decision": "accept", "confirm_meaning": True, "expected_version": ver()}))
    _check([b["state"] for b in blocks() if b["rev_id"] == hr[0]["rev_id"]] == ["reviewed"], "heart rate not reviewed")
    done(1, "Source beside candidates. Heart rate confirmed individually (confirm_meaning).")

    miss = _j(ref.get(f"/api/cases/{cid}/packages"))["consolidated_missing"]
    _check(miss == [{"property": "allergy", "roles": ["receiving", "retrieval"]}], f"missing list {miss}")
    bad = [b for b in blocks() if b["property"] == "allergy" and b["state"] == "candidate"][0]
    _check(not bad["checks"]["passed"], "allergy candidate should be unsupported")
    _j(ref.post(f"/api/blocks/{bad['rev_id']}/review", json={"decision": "replace", "value_text": "Penicillin, rash, reported by patient", "expected_version": ver()}))
    _check(_j(ref.get(f"/api/cases/{cid}/packages"))["consolidated_missing"] == [], "allergy still missing")
    done(2, "Allergy missing, listed once for retrieval and receiving. Unsupported candidate replaced by a manual value.")

    p = pk()
    items = [{"package_rev": p[r]["draft"]["rev_id"], "content_hash": p[r]["draft"]["content_hash"]} for r in ("coordinator", "retrieval", "receiving")]
    rel = _j(ref.post(f"/api/cases/{cid}/release", json={"items": items, "idempotency_key": "stage-release-1"}))
    _check(len(rel["released"]) == 3, "three packages should be released")
    done(3, "Three packages, one release action. Status: Available in worklist.")

    acks = _j(ref.post("/api/demo/recipients-ack", json={"case_id": cid}))
    _check(sorted(a["role"] for a in acks["acknowledged"]) == ["coordinator", "receiving", "retrieval"], f"acks {acks}")
    _check(all(v["released"]["deliveries"][0]["acknowledged_at"] for v in pk().values()), "acknowledgements not recorded")
    done(4, "Demo control: each recipient opened and acknowledged version 1 (recorded as the recipient, via demo_control).")

    med = [b for b in blocks() if b["property"] == "medication_given" and b["item"] == "ondansetron" and b["state"] == "reviewed"][0]
    corr = _j(ref.post(f"/api/blocks/{med['rev_id']}/correct", json={"value_text": "ondansetron 8 mg IV at 09:25", "expected_version": ver(), "submit_reviewed": True}))
    _check(corr["direct_contact"]["notice"] == "Direct communication required. Use the existing escalation process.", "notice")
    done(5, "Ondansetron quantity corrected to 8 mg. Direct communication notice shown.")

    g = _j(ref.get(f"/api/cases/{cid}/graph", params={"change": corr["change_id"]}))
    labels = {x["recipient_role"]: x["label"] for x in g["packages"]}
    _check(labels == {"coordinator": "unchanged, acknowledgement preserved", "retrieval": "affected, under reassessment",
                      "receiving": "affected, under reassessment"}, f"labels {labels}")
    done(6, "Blast radius: retrieval and receiving stale, coordinator unchanged with acknowledgement preserved.")

    p = pk()
    items = [{"package_rev": p[r]["draft"]["rev_id"], "content_hash": p[r]["draft"]["content_hash"]} for r in ("retrieval", "receiving")]
    _j(ref.post(f"/api/cases/{cid}/release", json={"items": items, "idempotency_key": "stage-release-2"}))
    acks = _j(ref.post("/api/demo/recipients-ack", json={"case_id": cid, "skip": ["retrieval"]}))
    _check([a["role"] for a in acks["acknowledged"]] == ["receiving"], f"acks {acks}")
    p = pk()
    _check(p["retrieval"]["released"]["version_no"] == 2 and p["retrieval"]["released"]["deliveries"][0]["acknowledged_at"] is None, "retrieval outstanding")
    _j(ref.post("/api/demo/clock/advance", json={"minutes": 20}))
    over = [o["recipient_role"] for o in _j(ref.get("/api/worklist"))["overdue"]]
    _check(over == ["retrieval"], f"overdue {over}")
    done(7, "Version 2 released to the two affected teams. Receiving acknowledged; retrieval outstanding, overdue after the clock advance.")
    return {"staged": state, "beats": beats}


def _maker(argv):
    if len(argv) > 1 and argv[1].startswith("http"):
        import httpx
        base = argv[1].rstrip("/")
        return lambda: httpx.Client(base_url=base, timeout=30)
    from fastapi.testclient import TestClient
    from continuum.app.main import create_app
    app = create_app(os.path.join(tempfile.mkdtemp(prefix="continuum_stage_"), "stage.db"), demo=True)
    return lambda: TestClient(app)


def main():
    make = _maker(sys.argv)
    try:
        if len(sys.argv) > 2 and sys.argv[2] == "beats" or len(sys.argv) == 1:
            r = run_beats(make)
            print(f"Rehearsal complete: {sum(b['passed'] for b in r['beats'])} of 7 beats passed.")
        else:
            stage(make)
            where = sys.argv[1] if len(sys.argv) > 1 else "the app"
            print(f"Staged. Open {where} and sign in as the referrer.")
    except BeatFailed as e:
        print(f"STAGING FAILED: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
