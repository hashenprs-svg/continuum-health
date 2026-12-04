"""Isolated guest demonstration mode (GUEST_ACCESS_PLAN.md). All in process: no server, no network."""
import hashlib
import json
import os
import sys
import threading

import pytest
from fastapi.testclient import TestClient

from continuum.app import seed as seedmod
from continuum.app.main import create_app
from continuum.core.db import connect

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import demo_stage  # noqa: E402
import set_guest_url  # noqa: E402


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


@pytest.fixture
def judging(tmp_path):
    path = str(tmp_path / "judging" / "continuum.db")
    seedmod.reset(path)
    return path


def make(tmp_path, judging, **settings):
    s = {"dir": str(tmp_path / "guest"), "judging_db": judging}
    s.update(settings)
    return create_app(guest=True, guest_settings=s)


class Visitor:
    def __init__(self, app, ip=None, staged=False):
        self.app = app
        self.headers = {"cf-connecting-ip": ip} if ip else {}
        self.c = TestClient(app, headers=self.headers)
        st = self.c.get("/api/guest/status")
        assert st.status_code == 200 and st.json()["has_sandbox"] is False
        self.csrf = self.c.cookies.get("continuum_csrf")
        self.c.headers["X-CSRF-Token"] = self.csrf
        r = self.c.post("/api/guest/start", json={"staged": staged})
        assert r.status_code == 200, r.text
        self.start = r.json()
        self.token = self.c.cookies.get("continuum_guest")

    def client(self):
        c = TestClient(self.app, headers=dict(self.headers, **{"X-CSRF-Token": self.csrf}))
        c.cookies.set("continuum_csrf", self.csrf)
        c.cookies.set("continuum_guest", self.token)
        return c

    def login(self, user="u_referrer"):
        c = self.client()
        assert c.post("/api/login", json={"user_id": user}).status_code == 200
        return c

    def file(self):
        return self.app.state.guest_registry.lookup(self.token)["file"]


def test_primary_mode_unchanged(tmp_path):
    app = create_app(str(tmp_path / "p.db"), demo=True)
    c = TestClient(app)
    assert c.get("/api/guest/status").json() == {"guest_mode": False}
    assert c.post("/api/guest/start", json={}).status_code == 404
    c.post("/api/login", json={"user_id": "u_referrer"})
    r = c.get("/api/me")
    assert r.status_code == 200 and "Content-Security-Policy" not in r.headers and "continuum_csrf" not in c.cookies
    assert r.json()["intelligence"]["streaming"] is True
    cid = c.get("/api/cases").json()[0]["id"]
    assert c.post(f"/api/cases/{cid}/intelligence/ask/stream", json={"intent": "state"}).status_code == 200
    # the primary instance accepts but does not require the CSRF header; an Origin mismatch is refused in both modes
    assert c.post("/api/cases", json={"subject_label": "x"}, headers={"X-CSRF-Token": "anything"}).status_code == 200
    assert c.post("/api/cases", json={"subject_label": "x"}, headers={"Origin": "https://evil.example"}).status_code == 403
    assert c.post("/api/cases", json={"subject_label": "x"}, headers={"Origin": "http://testserver"}).status_code == 200


def test_startup_refuses_overlap_with_judging_database(tmp_path, judging):
    jdir = os.path.dirname(judging)
    for bad in (jdir, os.path.dirname(jdir), judging):
        with pytest.raises(RuntimeError, match="overlaps"):
            create_app(guest=True, guest_settings={"dir": bad, "judging_db": judging})
    app = make(tmp_path, judging)  # sibling directory is fine
    assert app.state.db_path is None


def test_status_start_end_and_lifetime(tmp_path, judging):
    app = make(tmp_path, judging, ttl_minutes=500)
    assert app.state.guest_config.ttl_minutes == 120  # hard maximum
    v = Visitor(app)
    assert v.start["has_sandbox"] and v.start["minutes_left"] >= 118 and "Synthetic data only" in v.start["notice"]
    assert len(v.token) == 64 and os.path.dirname(v.file()) == str(tmp_path / "guest")
    c = v.login()
    accts = c.get("/api/demo-accounts").json()
    assert all("simulated" in a["label"] for a in accts["accounts"])
    assert c.post("/api/guest/end").status_code == 200
    assert v.client().get("/api/me").json()["error"] == "guest_sandbox_required"


def test_unauthorised_access(tmp_path, judging):
    app = make(tmp_path, judging)
    anon = TestClient(app)
    assert anon.get("/api/cases").status_code == 401 and anon.get("/api/cases").json()["error"] == "guest_sandbox_required"
    for bad in ("0" * 64, "../../judging/continuum", "abc", "f" * 63 + "/", "%2e%2e%2fregistry"):
        c = TestClient(app)
        c.cookies.set("continuum_guest", bad)
        assert c.get("/api/me").status_code == 401
    v = Visitor(app)
    v.login()
    expired_file = v.file()
    app.state.guest_registry.expire_now(v.token)
    assert v.client().get("/api/me").status_code == 401
    v2 = Visitor(app)
    f = v2.file()
    v2.client().post("/api/guest/end")
    assert not os.path.exists(f) and v2.client().get("/api/me").status_code == 401
    # the sweep on sandbox creation (v2 above) removed the expired sandbox file and its registry row
    assert not os.path.exists(expired_file)
    assert app.state.guest_registry._conn().execute("SELECT 1 FROM sandboxes WHERE token = ?", (v.token,)).fetchone() is None


def test_cross_sandbox_isolation(tmp_path, judging):
    app = make(tmp_path, judging)
    a, b = Visitor(app, staged=True), Visitor(app, staged=True)
    ca, cb = a.login(), b.login()
    case_a, case_b = ca.get("/api/cases").json(), cb.get("/api/cases").json()
    assert len(case_a) == 1 and len(case_b) == 1
    ida, idb = case_a[0]["id"], case_b[0]["id"]
    assert ida != idb
    for path in (f"/api/cases/{idb}", f"/api/cases/{idb}/packages", f"/api/cases/{idb}/audit", f"/api/cases/{idb}/tasks",
                 f"/api/cases/{idb}/blocks", f"/api/cases/{idb}/sources"):
        assert ca.get(path).status_code == 404, path
    # release in A, then B cannot open A's package or receipt by id
    pk = ca.get(f"/api/cases/{ida}/packages").json()["packages"]
    items = [{"package_rev": p["draft"]["rev_id"], "content_hash": p["draft"]["content_hash"]} for p in pk
             if p.get("draft") and not p["draft"]["release_blockers"]]
    if items:
        ca.post(f"/api/cases/{ida}/release", json={"items": items, "idempotency_key": "k1"})
    revs = [r["rev_id"] for r in connect(a.file()).execute("SELECT rev_id FROM package_revs")]
    for rev in revs:
        assert cb.get(f"/api/packages/{rev}/receipt").status_code == 404
        assert cb.get(f"/api/packages/{rev}").status_code == 404
    assert all(t["case_id"] == idb for t in cb.get(f"/api/cases/{idb}/tasks").json())
    assert cb.get("/api/worklist").json()["packages"] == [] or all(p["case_id"] == idb for p in cb.get("/api/worklist").json()["packages"])
    # a session token from sandbox A is meaningless in sandbox B
    cross = b.client()
    cross.cookies.set("continuum_session", ca.cookies.get("continuum_session"))
    assert cross.get("/api/me").status_code == 401


def test_reset_isolation_and_judging_database_untouched(tmp_path, judging):
    before = sha(judging)
    app = make(tmp_path, judging)
    a, b = Visitor(app, staged=True), Visitor(app, staged=True)
    b_bytes = sha(b.file())
    ca = a.client()
    assert ca.post("/api/demo/reset").status_code == 200
    assert ca.post("/api/demo/reset", json={"case_id": "anything", "target": b.token}).status_code == 200
    assert sha(b.file()) == b_bytes
    a.client().post("/api/guest/end")
    assert sha(b.file()) == b_bytes and sha(judging) == before


def test_simultaneous_visitors_run_staged_demo(tmp_path, judging):
    app = make(tmp_path, judging, limits={"starts_per_address_per_10_minutes": 100, "starts_per_minute_overall": 100})
    results, errors = {}, []

    def visitor(i):
        try:
            v = Visitor(app, ip=f"198.51.100.{i}")
            r = demo_stage.run_beats(v.client, out=lambda *_: None)
            cid = v.login().get("/api/cases").json()[0]["id"]
            results[i] = (v.token, v.file(), cid, [b["beat"] for b in r["beats"] if b["passed"]])
        except Exception as e:  # noqa: BLE001
            errors.append(f"{i}: {type(e).__name__}: {e}")
    threads = [threading.Thread(target=visitor, args=(i,)) for i in range(12)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=240)
    assert errors == [] and len(results) == 12
    assert all(r[3] == [1, 2, 3, 4, 5, 6, 7] for r in results.values())
    assert len({r[1] for r in results.values()}) == 12 and len({r[2] for r in results.values()}) == 12
    reg = app.state.guest_registry
    assert reg.live_count() == 12 and all(reg.lookup(r[0])["file"] == r[1] for r in results.values())
    for token, f, cid, _ in results.values():
        conn = connect(f)
        assert [r["id"] for r in conn.execute("SELECT id FROM cases")] == [cid]
        conn.close()


def test_csrf_and_origin(tmp_path, judging):
    app = make(tmp_path, judging)
    c = TestClient(app)
    c.get("/api/guest/status")
    assert c.post("/api/guest/start", json={}).json()["error"] == "csrf"
    assert c.post("/api/guest/start", json={}, headers={"X-CSRF-Token": "wrong"}).status_code == 403
    v = Visitor(app)
    cl = v.client()
    del cl.headers["X-CSRF-Token"]
    assert cl.post("/api/login", json={"user_id": "u_referrer"}).json()["error"] == "csrf"
    assert v.client().post("/api/login", json={"user_id": "u_referrer"}, headers={"Origin": "https://evil.example"}).json()["error"] == "origin"
    ok = v.client().post("/api/login", json={"user_id": "u_referrer"},
                         headers={"Origin": "https://guest.example.com", "X-Forwarded-Host": "guest.example.com"})
    assert ok.status_code == 200


def test_rate_limits_return_429_with_retry_after(tmp_path, judging):
    app = make(tmp_path, judging, limits={"per_sandbox_per_minute": 5, "starts_per_address_per_10_minutes": 2})
    v = Visitor(app, ip="203.0.113.1")
    codes = [v.client().get("/api/guest/status").status_code for _ in range(6)]
    assert codes[-1] == 429
    r = v.client().get("/api/guest/status")
    assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1
    Visitor(app, ip="203.0.113.2")
    Visitor(app, ip="203.0.113.2")
    c = TestClient(app, headers={"cf-connecting-ip": "203.0.113.2"})
    c.get("/api/guest/status")
    r = c.post("/api/guest/start", json={}, headers={"X-CSRF-Token": c.cookies.get("continuum_csrf")})
    assert r.status_code == 429 and "Retry-After" in r.headers


def test_sandbox_cap(tmp_path, judging):
    app = make(tmp_path, judging, max_sandboxes=2)
    Visitor(app, ip="192.0.2.1")
    Visitor(app, ip="192.0.2.2")
    c = TestClient(app, headers={"cf-connecting-ip": "192.0.2.3"})
    c.get("/api/guest/status")
    r = c.post("/api/guest/start", json={}, headers={"X-CSRF-Token": c.cookies.get("continuum_csrf")})
    assert r.status_code == 503 and r.json()["error"] == "guest_capacity"


def test_disabled_routes_and_input_bounds(tmp_path, judging):
    app = make(tmp_path, judging, limits={"sources_per_sandbox": 2})
    v = Visitor(app)
    c = v.login()
    cid = c.get("/api/cases").json()[0]["id"]
    assert c.post("/api/cases", json={"subject_label": "x"}).status_code == 404
    assert c.post(f"/api/cases/{cid}/participants", json={"user_id": "u_outsider", "role": "coordinator", "present": True}).status_code == 404
    assert c.post("/api/demo/faults", json={"key": "retrieval"}).status_code == 404
    assert c.post(f"/api/cases/{cid}/intelligence/ask/stream", json={"intent": "state"}).status_code == 404
    assert c.post(f"/api/cases/{cid}/sources", json={"text": "x" * 6001}).status_code == 422
    assert c.post(f"/api/cases/{cid}/sources", json={"text": "Synthetic note one."}).status_code == 200
    assert c.post(f"/api/cases/{cid}/sources", json={"text": "Synthetic note two."}).status_code == 200
    r = c.post(f"/api/cases/{cid}/sources", json={"text": "Synthetic note three."})
    assert r.status_code == 429 and "reset the demo" in r.json()["detail"]
    big = c.post(f"/api/cases/{cid}/sources", content=b'{"text": "' + b"a" * 70000 + b'"}', headers={"content-type": "application/json"})
    assert big.status_code == 422 and big.json()["error"] == "too_large"


def test_security_headers(tmp_path, judging):
    app = make(tmp_path, judging)
    c = TestClient(app)
    for path in ("/", "/api/guest/status"):
        r = c.get(path)
        assert r.headers["Content-Security-Policy"].startswith("default-src 'self'") and "frame-ancestors 'none'" in r.headers["Content-Security-Policy"]
        assert r.headers["X-Content-Type-Options"] == "nosniff" and r.headers["Referrer-Policy"] == "no-referrer" and r.headers["X-Frame-Options"] == "DENY"
    assert c.get("/api/guest/status").headers["Cache-Control"] == "no-store"
    v = Visitor(app)
    secure = TestClient(app, headers={"X-Forwarded-Proto": "https", "X-CSRF-Token": v.csrf})
    secure.cookies.set("continuum_csrf", v.csrf)
    r = secure.post("/api/guest/start", json={})
    assert "secure" in r.headers["set-cookie"].lower() and "httponly" in r.headers["set-cookie"].lower()
    assert "samesite=strict" in r.headers["set-cookie"].lower()


def test_live_ai_off_for_guests_even_with_key(tmp_path, judging, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake-test-key-not-real")
    monkeypatch.setenv("CONTINUUM_ALLOW_LIVE_AI", "1")
    app = make(tmp_path, judging)
    v = Visitor(app, staged=True)
    c = v.login()
    st = c.get("/api/intelligence/status").json()
    assert st["live_enabled"] is False and st["assistant_mode"] == "Offline workflow assistance" and st["streaming"] is False
    assert st["extraction_mode"] == "Recorded extraction"
    cid = c.get("/api/cases").json()[0]["id"]
    a = c.post(f"/api/cases/{cid}/intelligence/ask", json={"intent": "missing"}).json()
    assert a["mode"] == "Offline workflow assistance" and a["usage"] is None
    sid = c.post(f"/api/cases/{cid}/sources", json={"text": "Synthetic. HR 80 bpm."}).json()["source_id"]
    r = c.post(f"/api/cases/{cid}/sources/{sid}/propose").json()
    assert r["origin_label"] == "Deterministic extraction" and r["degraded"] is None
    assert connect(v.file()).execute("SELECT COUNT(*) AS n FROM usage").fetchone()["n"] == 0


def test_staged_start_matches_demo_stage(tmp_path, judging):
    app = make(tmp_path, judging)
    v = Visitor(app, staged=True)
    c = v.login()
    cid = c.get("/api/cases").json()[0]["id"]
    pk = c.get(f"/api/cases/{cid}/packages").json()
    assert pk["consolidated_missing"] == [{"property": "allergy", "roles": ["receiving", "retrieval"]}]
    held = {(b["property"], b["item"]) for b in c.get(f"/api/cases/{cid}/blocks").json() if b["state"] == "candidate"}
    assert held == {("allergy", ""), ("observation", "hr")}


def test_set_guest_url(tmp_path):
    out = tmp_path / "guest_site_config.json"
    with pytest.raises(SystemExit):
        set_guest_url.write("http://insecure.example", path=str(out))
    with pytest.raises(SystemExit):
        set_guest_url.write("https://", path=str(out))
    set_guest_url.write("https://abc-def.trycloudflare.com", path=str(out))
    cfg = json.loads(out.read_text())
    assert cfg["guest_url"] == "https://abc-def.trycloudflare.com" and cfg["primary_instance_public"] is False
    assert cfg["application"] == "CONTINUUM Transfer" and "one time PIN" in cfg["access"]
    set_guest_url.write("clear", path=str(out))
    assert json.loads(out.read_text())["guest_url"] is None
