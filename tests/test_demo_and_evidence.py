"""Staged judged demo over HTTP, demo acknowledge control, live AI readiness check (mocked), evidence file keys."""
import json
import os
import sys

import httpx
from fastapi.testclient import TestClient

from continuum.app.main import create_app
from continuum.core.db import connect

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import check_live_ai  # noqa: E402
import demo_stage  # noqa: E402


def test_staged_judged_demo_beats_over_http(tmp_path):
    app = create_app(str(tmp_path / "stage.db"), demo=True)
    r = demo_stage.run_beats(lambda: TestClient(app), out=lambda *_: None)
    s = r["staged"]
    assert s["held_as_candidate"] == ["allergy", "observation/hr"]
    assert s["bulk_accepted"] == 3 and s["individually_confirmed"] == 19
    assert s["consolidated_missing"] == [{"property": "allergy", "roles": ["receiving", "retrieval"]}]
    assert [b["beat"] for b in r["beats"] if b["passed"]] == [1, 2, 3, 4, 5, 6, 7]
    conn = connect(app.state.db_path)
    rows = conn.execute("SELECT actor, detail_json FROM audit WHERE action = 'delivery.acknowledged'").fetchall()
    assert {r["actor"] for r in rows} == {"u_coord", "u_retrieval", "u_receiving"}
    assert all(json.loads(r["detail_json"]).get("via") == "demo_control" for r in rows)


def test_demo_recipients_ack_refuses_non_participants_and_non_demo(tmp_path):
    app = create_app(str(tmp_path / "a.db"), demo=True)
    c = TestClient(app)
    c.post("/api/login", json={"user_id": "u_outsider"})
    assert c.post("/api/demo/recipients-ack", json={}).status_code == 403
    off = create_app(str(tmp_path / "b.db"), demo=False)
    c2 = TestClient(off)
    c2.post("/api/login", json={"user_id": "u_referrer"})
    assert c2.post("/api/demo/recipients-ack", json={}).status_code == 404


def test_check_live_ai_without_key_sends_nothing():
    called = []
    res = check_live_ai.check(env={}, transport=httpx.MockTransport(lambda r: called.append(r) or httpx.Response(200)))
    assert res["status"] == "no_key" and called == []


def test_check_live_ai_uses_models_list_only_and_never_prints_key():
    key = "sk-test-SECRET-123456"
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json={"data": [{"id": "claude-haiku-5-5"}, {"id": "other"}], "has_more": False})
    res = check_live_ai.check(env={"ANTHROPIC_API_KEY": key, "CONTINUUM_MODEL": "claude-haiku-5-5"}, transport=httpx.MockTransport(handler))
    assert res["status"] == "ok" and res["listed"] is True
    assert len(seen) == 1 and seen[0].method == "GET" and seen[0].url.path == "/v1/models"
    text = "\n".join(res["lines"])
    assert "SECRET" not in text and key[:6] not in text and "No paid request was made" in text
    res = check_live_ai.check(env={"ANTHROPIC_API_KEY": key, "CONTINUUM_MODEL": "missing-model"}, transport=httpx.MockTransport(handler))
    assert res["listed"] is False and "NOT listed" in "\n".join(res["lines"])
    res = check_live_ai.check(env={"ANTHROPIC_API_KEY": key}, transport=httpx.MockTransport(lambda r: httpx.Response(401)))
    assert res["status"] == "http_error" and key not in "\n".join(res["lines"])


def test_evidence_file_has_expected_keys():
    path = os.path.join(ROOT, "evidence.json")
    assert os.path.exists(path), "run python -m continuum.eval"
    with open(path, encoding="utf-8") as f:
        ev = json.load(f)
    assert {"generated_at", "commit", "measured", "modelled", "implemented", "deferred", "known_limitations", "claims_not_made"} <= set(ev)
    m = ev["measured"]
    assert {"tests", "oracle", "walkthrough", "staged_demo", "benchmark", "structural_counts"} <= set(m)
    assert {"passed", "failed", "source"} <= set(m["tests"])
    assert {"sequences", "mutations", "mismatches", "source"} <= set(m["oracle"])
    assert {"steps_passed", "steps", "source"} <= set(m["walkthrough"])
    assert {"beats", "source"} <= set(m["staged_demo"])
    assert {"methodology", "machine", "operations", "source"} <= set(m["benchmark"])
    for op in m["benchmark"]["operations"].values():
        assert {"runs", "median_ms", "worst_ms"} <= set(op)
    sc = m["structural_counts"]
    for k in ("capture_events", "individual_confirmations", "bulk_accepted", "packages_released", "reissued", "acknowledgements_preserved",
              "missing_detected", "unsupported_caught", "source"):
        assert k in sc, k
    assert ev["modelled"]["is_measurement"] is False and "assumptions" in ev["modelled"]
    assert "measured" not in ev["modelled"] and "modelled" not in ev["measured"]
