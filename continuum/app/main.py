"""CONTINUUM Transfer HTTP application (directive section 10).

Every route: session check, then participant role on the specific case, then the policy table
(I11). All of that lives in continuum.core; routes only translate HTTP to core calls.
NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY.
"""
import os
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from continuum.core import ops, views
from continuum.core.db import connect, default_db_path, init_schema
from continuum.core.errors import CoreError, Invalid, NotAuthorised, NotFound

from . import assistant, domain, guest as guestmod, seed
from .extractors import default_chain, live_ai_enabled
from .provider import Provider

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
COOKIE = "continuum_session"
BANNER = "NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY."


class Unauthenticated(CoreError):
    status = 401
    code = "unauthenticated"


class GuestSandboxRequired(CoreError):
    status = 401
    code = "guest_sandbox_required"


class GuestLimit(CoreError):
    status = 429
    code = "guest_limit"


GUEST_COOKIE = "continuum_guest"
CSRF_COOKIE = "continuum_csrf"
GUEST_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
    "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY",
}


# ---------- request bodies ----------

class LoginIn(BaseModel):
    user_id: str


class CaseIn(BaseModel):
    subject_label: str = Field(min_length=1, max_length=200)
    participants: list[dict] = []


class SourceIn(BaseModel):
    text: str
    kind: str = "dictation"


class ReviewIn(BaseModel):
    decision: str
    expected_version: int
    value_text: str | None = None
    unit_text: str = ""
    confirm_meaning: bool = False


class AcceptAllIn(BaseModel):
    expected_version: int


class ManualIn(BaseModel):
    property: str
    item: str = ""
    value_text: str
    unit_text: str = ""
    expected_version: int
    expires_at: str | None = None


class DisputeIn(BaseModel):
    reason: str
    expected_version: int | None = None


class CorrectIn(BaseModel):
    value_text: str
    unit_text: str = ""
    expected_version: int
    submit_reviewed: bool = False
    source_id: str | None = None
    span_start: int | None = None
    span_end: int | None = None


class ReleaseItem(BaseModel):
    package_rev: str
    content_hash: str


class ReleaseIn(BaseModel):
    items: list[ReleaseItem]
    idempotency_key: str | None = None
    expected_version: int | None = None


class AckIn(BaseModel):
    content_hash: str
    idempotency_key: str | None = None


class TaskIn(BaseModel):
    title: str
    owner_role: str | None = None
    owner_user_id: str | None = None
    package_rev_id: str | None = None


class AttestIn(BaseModel):
    kind: str
    note: str | None = None


class AdvanceIn(BaseModel):
    minutes: float = Field(gt=0, le=24 * 60)


class FaultIn(BaseModel):
    kind: str = "delivery"
    key: str
    on: bool = True


class RecipientsAckIn(BaseModel):
    case_id: str | None = None
    skip: list[str] = []


class RedeliverIn(BaseModel):
    user_id: str


class FocusIn(BaseModel):
    type: str
    id: str


class AskIn(BaseModel):
    intent: str | None = None
    question: str | None = Field(default=None, max_length=500)
    focus: FocusIn | None = None


class GuestStartIn(BaseModel):
    staged: bool = False


class ParticipantIn(BaseModel):
    user_id: str
    role: str
    present: bool


def create_app(db_path: str | None = None, demo: bool | None = None, guest: bool | None = None, guest_settings: dict | None = None) -> FastAPI:
    app = FastAPI(title="CONTINUUM Transfer (synthetic prototype)", docs_url=None, redoc_url=None)
    guest_mode = (os.environ.get("CONTINUUM_GUEST") == "1") if guest is None else guest
    path = None if guest_mode else (db_path or default_db_path())
    demo_mode = True if guest_mode else ((os.environ.get("CONTINUUM_DEMO") == "1") if demo is None else demo)
    app.state.db_path = path
    app.state.guest_mode = guest_mode

    if guest_mode:
        # The guest process never opens the judging database (GUEST_ACCESS_PLAN.md).
        gcfg = guestmod.GuestConfig(**(guest_settings or {}))
        gcfg.check_isolation()
        registry = guestmod.Registry(gcfg)
        registry.sweep()
        limiter = guestmod.RateLimiter()
        app.state.guest_config, app.state.guest_registry, app.state.guest_limiter = gcfg, registry, limiter
    else:
        gcfg = registry = limiter = None
        boot = connect(path)
        try:
            if boot.execute("SELECT name FROM sqlite_master WHERE name = 'cases'").fetchone() is None:
                seed.seed(boot)
            else:
                init_schema(boot)
        finally:
            boot.close()

    def sandbox_row(request: Request):
        row = registry.lookup(request.cookies.get(GUEST_COOKIE))
        if row is None:
            raise GuestSandboxRequired("start a guest sandbox first, or start again if it expired")
        return row

    def get_conn(request: Request):
        if guest_mode:
            row = sandbox_row(request)
            request.state.sandbox = row
            conn = connect(row["file"])  # path from the registry row, never from the cookie
        else:
            conn = connect(path)
        try:
            yield conn
        finally:
            conn.close()

    def secure_cookie(request: Request) -> bool:
        return bool(guest_mode and (gcfg.secure_always or request.headers.get("x-forwarded-proto", "").lower() == "https"))

    def client_address(request: Request) -> str:
        if guest_mode and request.headers.get("cf-connecting-ip"):
            return request.headers["cf-connecting-ip"][:64]
        return request.client.host if request.client else "unknown"

    def guest_error(status, code, detail, retry_after=None):
        r = JSONResponse({"error": code, "detail": detail}, status_code=status)
        if retry_after is not None:
            r.headers["Retry-After"] = str(retry_after)
        return r

    @app.middleware("http")
    async def guards(request: Request, call_next):
        is_api = request.url.path.startswith("/api/")
        unsafe = request.method not in ("GET", "HEAD", "OPTIONS")
        if unsafe and is_api:
            origin = request.headers.get("origin")
            if origin:
                from urllib.parse import urlsplit
                host = (request.headers.get("x-forwarded-host") if guest_mode else None) or request.headers.get("host", "")
                if urlsplit(origin).netloc.lower() != host.split(",")[0].strip().lower():
                    return guest_error(403, "origin", "request origin does not match this site")
        if guest_mode and is_api:
            try:
                size = int(request.headers.get("content-length") or 0)
            except ValueError:
                size = gcfg.limits["body_bytes"] + 1
            if size > gcfg.limits["body_bytes"]:
                return guest_error(422, "too_large", f"request body is larger than {gcfg.limits['body_bytes']} bytes")
            if unsafe:
                c, h = request.cookies.get(CSRF_COOKIE), request.headers.get("x-csrf-token")
                if not c or not h or not secrets.compare_digest(c, h):
                    return guest_error(403, "csrf", "missing or mismatched CSRF token; reload the page")
            addr = client_address(request)
            wait = limiter.check(("addr", addr), gcfg.limits["per_address_per_minute"], 60)
            tok = request.cookies.get(GUEST_COOKIE)
            if wait is None and tok and guestmod.TOKEN_RE.match(tok):
                wait = limiter.check(("sandbox", tok), gcfg.limits["per_sandbox_per_minute"], 60)
            if wait is None and request.url.path == "/api/guest/start" and unsafe:
                wait = limiter.check(("start", addr), gcfg.limits["starts_per_address_per_10_minutes"], 600) or \
                    limiter.check(("start", "*"), gcfg.limits["starts_per_minute_overall"], 60)
            if wait is not None:
                return guest_error(429, "rate_limited", "too many requests; wait and try again", retry_after=wait)
        response = await call_next(request)
        if guest_mode:
            for k, v in GUEST_HEADERS.items():
                response.headers[k] = v
            if is_api:
                response.headers["Cache-Control"] = "no-store"
        return response

    def guest_status_body(row):
        body = {"guest_mode": True, "has_sandbox": row is not None, "expires_at": row["expires_at"] if row else None,
                "minutes_left": guestmod.minutes_left(row) if row else None, "limits": dict(gcfg.limits, ttl_minutes=gcfg.ttl_minutes,
                                                                                            max_sandboxes=gcfg.max_sandboxes),
                "notice": guestmod.NOTICE, "staged_start_available": True, "live_ai": False}
        return body

    def with_csrf(request: Request, resp):
        if guest_mode and not request.cookies.get(CSRF_COOKIE):
            resp.set_cookie(CSRF_COOKIE, secrets.token_urlsafe(32), httponly=False, samesite="strict", secure=secure_cookie(request), path="/")
        return resp

    @app.get("/api/guest/status")
    def guest_status(request: Request):
        if not guest_mode:
            return {"guest_mode": False}
        return with_csrf(request, JSONResponse(guest_status_body(registry.lookup(request.cookies.get(GUEST_COOKIE)))))

    @app.post("/api/guest/start")
    def guest_start(request: Request, body: GuestStartIn | None = None):
        if not guest_mode:
            raise NotFound("guest mode is off")
        old = request.cookies.get(GUEST_COOKIE)
        if old:
            registry.end(old)  # one sandbox per browser: starting again replaces it
        made = registry.create()
        if made is None:
            return guest_error(503, "guest_capacity", "All guest sandboxes are in use. Please try again later.")
        token, row = made
        if body and body.staged:
            conn = connect(row["file"])
            try:
                guestmod.stage(conn)
            finally:
                conn.close()
        resp = JSONResponse(guest_status_body(row))
        resp.set_cookie(GUEST_COOKIE, token, httponly=True, samesite="strict", secure=secure_cookie(request),
                        max_age=guestmod.seconds_left(row), path="/")
        resp.delete_cookie(COOKIE, path="/")
        return with_csrf(request, resp)

    @app.post("/api/guest/end")
    def guest_end(request: Request):
        if not guest_mode:
            raise NotFound("guest mode is off")
        registry.end(request.cookies.get(GUEST_COOKIE))
        resp = JSONResponse({"guest_mode": True, "has_sandbox": False})
        resp.delete_cookie(GUEST_COOKIE, path="/")
        resp.delete_cookie(COOKIE, path="/")
        return resp

    def guest_forbidden(what):
        if guest_mode:
            raise NotFound(f"{what} is not available in guest mode")

    def guest_bounds(conn, kind, text=None):
        if not guest_mode:
            return
        lim = gcfg.limits
        if kind == "source":
            if text is not None and len(text) > lim["source_chars"]:
                raise Invalid(f"source text is limited to {lim['source_chars']} characters in guest mode")
            if conn.execute("SELECT COUNT(*) AS n FROM sources").fetchone()["n"] >= lim["sources_per_sandbox"]:
                raise GuestLimit(f"this sandbox holds at most {lim['sources_per_sandbox']} sources; reset the demo to continue")
        if conn.execute("SELECT COUNT(*) AS n FROM block_revs").fetchone()["n"] >= lim["block_revisions_per_sandbox"]:
            raise GuestLimit(f"this sandbox holds at most {lim['block_revisions_per_sandbox']} information revisions; reset the demo to continue")

    def current_user(request: Request, conn=Depends(get_conn)) -> str:
        token = request.cookies.get(COOKIE)
        if not token:
            raise Unauthenticated("sign in required")
        row = conn.execute("SELECT * FROM sessions WHERE token = ?", (token,)).fetchone()
        if row is None or row["expires_at"] < datetime.now(timezone.utc).isoformat():
            raise Unauthenticated("session expired")
        return row["user_id"]

    @app.exception_handler(CoreError)
    async def core_error(_req, exc: CoreError):
        return JSONResponse({"error": exc.code, "detail": exc.detail}, status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_req, exc: RequestValidationError):
        return JSONResponse({"error": "invalid", "detail": [e.get("msg") for e in exc.errors()]}, status_code=422)

    # ---------- session ----------

    @app.get("/api/demo-accounts")
    def demo_accounts(conn=Depends(get_conn)):
        roles = {u: r for u, _n, _o, r in domain.USERS}
        rows = conn.execute("SELECT u.id, u.name, o.name AS org FROM users u JOIN orgs o ON o.id = u.org_id ORDER BY u.id").fetchall()
        if guest_mode:
            return {"label": "Simulated demo accounts in your private sandbox. Synthetic identities, simulated clinical roles. No passwords.",
                    "banner": BANNER, "guest_mode": True,
                    "accounts": [dict(r) | {"demo_role": roles.get(r["id"]), "simulated": True,
                                            "label": f"{r['name']} (simulated {roles.get(r['id']) or 'outside'} account)"} for r in rows]}
        return {"label": "Demo accounts with synthetic identities. No passwords: prototype only.", "banner": BANNER,
                "accounts": [dict(r) | {"demo_role": roles.get(r["id"])} for r in rows]}

    @app.post("/api/login")
    def login(body: LoginIn, request: Request, conn=Depends(get_conn)):
        u = conn.execute("SELECT * FROM users WHERE id = ?", (body.user_id,)).fetchone()
        if u is None:
            raise NotFound("demo account")
        token = secrets.token_urlsafe(32)
        now = datetime.now(timezone.utc)
        life = 12 * 3600
        if guest_mode:
            life = min(life, guestmod.seconds_left(request.state.sandbox))  # the session ends with the sandbox
        conn.execute("INSERT INTO sessions(token, user_id, created_at, expires_at) VALUES (?,?,?,?)",
                     (token, u["id"], now.isoformat(), (now + timedelta(seconds=life)).isoformat()))
        resp = JSONResponse({"user_id": u["id"], "name": u["name"]})
        resp.set_cookie(COOKIE, token, httponly=True, samesite="strict", max_age=life, path="/", secure=secure_cookie(request))
        return resp

    @app.post("/api/logout")
    def logout(request: Request, conn=Depends(get_conn)):
        token = request.cookies.get(COOKIE)
        if token:
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
        resp = JSONResponse({"ok": True})
        resp.delete_cookie(COOKIE, path="/")
        return resp

    @app.get("/api/me")
    def me(user=Depends(current_user), conn=Depends(get_conn)):
        u = conn.execute("SELECT u.id, u.name, o.name AS org, u.org_id FROM users u JOIN orgs o ON o.id = u.org_id WHERE u.id = ?", (user,)).fetchone()
        return dict(u) | {"demo_mode": demo_mode, "live_ai": live_ai_enabled(), "banner": BANNER, "usage": views.usage_total(conn),
                          "intelligence": intelligence_status(conn)}

    # ---------- CONTINUUM Intelligence ----------

    # Guests never reach the provider with a key: live Claude is impossible in guest mode.
    app.state.provider_factory = (lambda: Provider(env={})) if guest_mode else Provider

    def intelligence_status(conn):
        st = app.state.provider_factory().status(conn)
        out = {k: st[k] for k in ("extraction_mode", "assistant_mode", "live_enabled", "model", "model_source", "budget", "last_error",
                                  "extraction_fallback")}
        out["streaming"] = not guest_mode  # Quick Tunnels do not carry server sent events
        return out

    @app.get("/api/intelligence/status")
    def intel_status(user=Depends(current_user), conn=Depends(get_conn)):
        return intelligence_status(conn)

    @app.get("/api/cases/{case_id}/intelligence/suggestions")
    def intel_suggestions(case_id: str, user=Depends(current_user), conn=Depends(get_conn)):
        return assistant.suggestions(conn, case_id, user)

    @app.post("/api/cases/{case_id}/intelligence/ask")
    def intel_ask(case_id: str, body: AskIn, user=Depends(current_user), conn=Depends(get_conn)):
        focus = body.focus.model_dump() if body.focus else None
        return assistant.ask(conn, case_id, user, body.intent, body.question, focus, provider=app.state.provider_factory())

    def intel_ask_stream(case_id: str, body: AskIn, user=Depends(current_user)):
        import json as _json
        sconn = connect(path)
        focus = body.focus.model_dump() if body.focus else None
        gen = assistant.ask_stream(sconn, case_id, user, body.intent, body.question, focus, provider=app.state.provider_factory())
        try:
            first = next(gen)  # authorisation, validation and screening happen here, so errors return as JSON
        except BaseException:
            sconn.close()
            raise

        def events():
            try:
                for ev, data in [first, *[]]:
                    yield f"event: {ev}\ndata: {_json.dumps(data, ensure_ascii=False)}\n\n"
                for ev, data in gen:
                    yield f"event: {ev}\ndata: {_json.dumps(data, ensure_ascii=False)}\n\n"
            finally:
                sconn.close()
        return StreamingResponse(events(), media_type="text/event-stream", headers={"cache-control": "no-store"})

    if not guest_mode:  # the stream route does not exist in guest mode (404)
        app.post("/api/cases/{case_id}/intelligence/ask/stream")(intel_ask_stream)

    # ---------- cases ----------

    @app.get("/api/cases")
    def cases(user=Depends(current_user), conn=Depends(get_conn)):
        out = []
        for r in conn.execute("SELECT DISTINCT c.* FROM cases c JOIN participants p ON p.case_id = c.id WHERE p.user_id = ? ORDER BY c.created_at", (user,)):
            if ops.can(conn, r["id"], user, "view_case"):
                out.append({"id": r["id"], "kind": r["kind"], "subject_label": r["subject_label"], "version": r["version"],
                            "my_roles": ops.roles_of(conn, r["id"], user)})
        return out

    @app.post("/api/cases")
    def create_case(body: CaseIn, user=Depends(current_user), conn=Depends(get_conn)):
        guest_forbidden("creating cases")
        u = conn.execute("SELECT org_id FROM users WHERE id = ?", (user,)).fetchone()
        parts = [(user, "referrer")] + [(p["user_id"], p["role"]) for p in body.participants if p.get("role") in domain.ROLES and p.get("user_id") != user]
        cid = ops.create_case(conn, "transfer", body.subject_label, u["org_id"], user, "transfer_policy", parts, domain.PACKAGE_SPECS)
        return {"id": cid}

    @app.get("/api/cases/{case_id}")
    def case(case_id: str, user=Depends(current_user), conn=Depends(get_conn)):
        return views.case_view(conn, case_id, user)

    @app.post("/api/cases/{case_id}/participants")
    def participants(case_id: str, body: ParticipantIn, user=Depends(current_user), conn=Depends(get_conn)):
        guest_forbidden("changing participants")
        ops.set_participation(conn, case_id, body.user_id, body.role, body.present, user)
        return {"ok": True}

    @app.post("/api/cases/{case_id}/sources")
    def add_source(case_id: str, body: SourceIn, user=Depends(current_user), conn=Depends(get_conn)):
        guest_bounds(conn, "source", body.text)
        return ops.ingest(conn, case_id, body.text, user, body.kind)

    @app.get("/api/cases/{case_id}/sources")
    def list_sources(case_id: str, user=Depends(current_user), conn=Depends(get_conn)):
        return views.list_sources(conn, case_id, user)

    @app.get("/api/sources/{source_id}")
    def get_source(source_id: str, user=Depends(current_user), conn=Depends(get_conn)):
        return views.get_source(conn, source_id, user)

    @app.post("/api/cases/{case_id}/sources/{source_id}/propose")
    def propose(case_id: str, source_id: str, user=Depends(current_user), conn=Depends(get_conn)):
        guest_bounds(conn, "blocks")
        return ops.propose(conn, case_id, source_id, app.state.extractor_chain(), user)

    app.state.extractor_chain = lambda: default_chain(record_usage=ops.record_usage, provider=app.state.provider_factory())

    @app.get("/api/cases/{case_id}/blocks")
    def blocks(case_id: str, user=Depends(current_user), conn=Depends(get_conn)):
        return views.list_blocks(conn, case_id, user)

    @app.post("/api/cases/{case_id}/blocks")
    def manual(case_id: str, body: ManualIn, user=Depends(current_user), conn=Depends(get_conn)):
        guest_bounds(conn, "blocks")
        r = ops.add_manual(conn, case_id, body.property, body.item, body.value_text, body.unit_text, user, body.expected_version, expires_at=body.expires_at)
        return {"rev_id": r["rev_id"], "change_id": r["change_id"]}

    @app.post("/api/cases/{case_id}/blocks/accept-supported")
    def accept_supported(case_id: str, body: AcceptAllIn, user=Depends(current_user), conn=Depends(get_conn)):
        return ops.accept_all_supported(conn, case_id, user, body.expected_version)

    @app.post("/api/blocks/{rev_id}/review")
    def review(rev_id: str, body: ReviewIn, user=Depends(current_user), conn=Depends(get_conn)):
        return ops.review(conn, rev_id, body.decision, user, body.expected_version, body.value_text, body.unit_text,
                          confirm_meaning=body.confirm_meaning)

    @app.post("/api/blocks/{rev_id}/dispute")
    def dispute(rev_id: str, body: DisputeIn, user=Depends(current_user), conn=Depends(get_conn)):
        r = ops.dispute(conn, rev_id, user, body.reason, body.expected_version)
        return {"dispute_id": r["dispute_id"], "change_id": r["change_id"], "direct_contact": r["direct_contact"]}

    @app.post("/api/blocks/{rev_id}/correct")
    def correct(rev_id: str, body: CorrectIn, user=Depends(current_user), conn=Depends(get_conn)):
        guest_bounds(conn, "blocks")
        r = ops.correct(conn, rev_id, user, body.value_text, body.unit_text, body.expected_version, body.submit_reviewed,
                        body.source_id, body.span_start, body.span_end)
        return {"new_rev_id": r["new_rev_id"], "change_id": r["change_id"], "direct_contact": r["direct_contact"]}

    # ---------- packages ----------

    @app.get("/api/cases/{case_id}/packages")
    def packages(case_id: str, user=Depends(current_user), conn=Depends(get_conn)):
        return {"packages": views.list_packages(conn, case_id, user), "consolidated_missing": consolidated_missing(conn, case_id, user)}

    @app.post("/api/cases/{case_id}/compile")
    def compile_route(case_id: str, user=Depends(current_user), conn=Depends(get_conn)):
        """Drafts are kept current by the engine. This reports the current drafts and confirms they match a fresh compile."""
        ops.authorise(conn, case_id, user, "release")
        from continuum.core.compiler import compile_package, heads
        out = []
        for pid, h in heads(conn, case_id).items():
            out.append({"package_id": pid, "head_rev": h["rev_id"], "state": h["state"],
                        "fresh": compile_package(conn, pid).fingerprint == h["fingerprint"]})
        return {"packages": out}

    @app.post("/api/cases/{case_id}/release")
    def release(case_id: str, body: ReleaseIn, user=Depends(current_user), conn=Depends(get_conn)):
        return ops.release(conn, case_id, [i.model_dump() for i in body.items], user, body.idempotency_key, body.expected_version)

    @app.get("/api/worklist")
    def worklist(user=Depends(current_user), conn=Depends(get_conn)):
        return views.worklist(conn, user)

    @app.post("/api/packages/{rev_id}/open")
    def open_pkg(rev_id: str, user=Depends(current_user), conn=Depends(get_conn)):
        return ops.open_package(conn, rev_id, user)

    @app.post("/api/packages/{rev_id}/ack")
    def ack(rev_id: str, body: AckIn, user=Depends(current_user), conn=Depends(get_conn)):
        return ops.acknowledge(conn, rev_id, body.content_hash, user, body.idempotency_key)

    @app.post("/api/packages/{rev_id}/redeliver")
    def redeliver(rev_id: str, body: RedeliverIn, user=Depends(current_user), conn=Depends(get_conn)):
        return ops.redeliver(conn, rev_id, body.user_id, user)

    @app.get("/api/packages/{rev_id}")
    def package(rev_id: str, user=Depends(current_user), conn=Depends(get_conn)):
        return views.package_view(conn, rev_id, user)

    @app.get("/api/packages/{rev_id}/receipt")
    def receipt(rev_id: str, user=Depends(current_user), conn=Depends(get_conn)):
        return views.receipt(conn, rev_id, user)

    @app.get("/api/packages/{rev_id}/diff")
    def diff(rev_id: str, user=Depends(current_user), conn=Depends(get_conn)):
        return views.package_diff(conn, rev_id, user)

    @app.get("/api/cases/{case_id}/blast")
    def blast(case_id: str, change: str, user=Depends(current_user), conn=Depends(get_conn)):
        return views.blast(conn, case_id, user, change)

    @app.get("/api/cases/{case_id}/graph")
    def graph(case_id: str, change: str | None = None, user=Depends(current_user), conn=Depends(get_conn)):
        return views.graph(conn, case_id, user, change)

    @app.get("/api/cases/{case_id}/changes")
    def changes(case_id: str, user=Depends(current_user), conn=Depends(get_conn)):
        ops.authorise(conn, case_id, user, "view_graph")
        return [dict(r) for r in conn.execute("SELECT id, kind, ref, actor, at FROM changes WHERE case_id = ? AND kind IN ('correction','dispute','manual') ORDER BY rowid DESC", (case_id,))]

    # ---------- tasks and attestations ----------

    @app.get("/api/cases/{case_id}/tasks")
    def tasks(case_id: str, user=Depends(current_user), conn=Depends(get_conn)):
        return views.tasks_view(conn, case_id, user)

    @app.post("/api/cases/{case_id}/tasks")
    def new_task(case_id: str, body: TaskIn, user=Depends(current_user), conn=Depends(get_conn)):
        return ops.assign_task(conn, case_id, body.title, user, body.owner_role, body.owner_user_id, package_rev_id=body.package_rev_id)

    @app.post("/api/tasks/{task_id}/{action}")
    def task_action(task_id: str, action: str, user=Depends(current_user), conn=Depends(get_conn)):
        fn = {"accept": ops.accept_task, "decline": ops.decline_task, "complete": ops.complete_task}.get(action)
        if fn is None:
            raise NotFound("task action")
        return fn(conn, task_id, user)

    @app.post("/api/cases/{case_id}/attest")
    def attest(case_id: str, body: AttestIn, user=Depends(current_user), conn=Depends(get_conn)):
        return ops.attest(conn, case_id, body.kind, user, body.note)

    @app.get("/api/cases/{case_id}/audit")
    def audit_route(case_id: str, user=Depends(current_user), conn=Depends(get_conn)):
        return views.audit_view(conn, case_id, user)

    @app.get("/api/cases/{case_id}/audit/verify")
    def audit_verify(case_id: str, user=Depends(current_user), conn=Depends(get_conn)):
        return views.audit_verify(conn, case_id, user)

    # ---------- demo mode ----------

    def require_participant(conn, user):
        """Demo controls are limited to users who take part in at least one case."""
        if not conn.execute("SELECT 1 FROM participants WHERE user_id = ? LIMIT 1", (user,)).fetchone():
            raise NotAuthorised("demo controls need a case participant")

    def require_demo():
        if not demo_mode:
            raise NotFound("demo mode is off")

    @app.post("/api/demo/reset")
    def demo_reset(_=Depends(require_demo), conn=Depends(get_conn)):
        cid = seed.reset_in_place(conn)
        return {"case_id": cid}

    @app.post("/api/demo/clock/advance")
    def demo_advance(body: AdvanceIn, _=Depends(require_demo), user=Depends(current_user), conn=Depends(get_conn)):
        require_participant(conn, user)
        return ops.tick(conn, actor=f"demo:{user}", advance_minutes=body.minutes)

    @app.post("/api/demo/faults")
    def demo_fault(body: FaultIn, _=Depends(require_demo), user=Depends(current_user), conn=Depends(get_conn)):
        guest_forbidden("fault injection")
        require_participant(conn, user)
        ops.set_fault(conn, body.kind, body.key, body.on)
        return {"ok": True}

    @app.post("/api/demo/recipients-ack")
    def demo_recipients_ack(body: RecipientsAckIn | None = None, _=Depends(require_demo), user=Depends(current_user), conn=Depends(get_conn)):
        """Demo control: performs the real open and acknowledge operations as each recipient user for the
        current released revision of their package. Audit actor is the recipient, detail via demo_control."""
        body = body or RecipientsAckIn()
        require_participant(conn, user)
        case_id = body.case_id or conn.execute(
            "SELECT case_id FROM participants WHERE user_id = ? ORDER BY case_id LIMIT 1", (user,)).fetchone()["case_id"]
        if not ops.roles_of(conn, case_id, user):
            raise NotAuthorised("demo controls need a participant on this case")
        from continuum.core.compiler import released_rev
        done, skipped = [], []
        for pkg in conn.execute("SELECT * FROM packages WHERE case_id = ? ORDER BY recipient_role", (case_id,)).fetchall():
            role = pkg["recipient_role"]
            rel = released_rev(conn, pkg["id"])
            if rel is None:
                skipped.append({"role": role, "reason": "not released"})
                continue
            if role in body.skip:
                skipped.append({"role": role, "reason": "skipped on request"})
                continue
            for d in conn.execute("SELECT * FROM deliveries WHERE package_rev_id = ?", (rel["rev_id"],)).fetchall():
                if d["acknowledged_at"]:
                    skipped.append({"role": role, "user_id": d["user_id"], "reason": "already acknowledged"})
                    continue
                if not d["available_at"] or rel["stale_reason"]:
                    skipped.append({"role": role, "user_id": d["user_id"], "reason": "stale or not available"})
                    continue
                ops.open_package(conn, rel["rev_id"], d["user_id"], via="demo_control")
                r = ops.acknowledge(conn, rel["rev_id"], rel["content_hash"], d["user_id"], idem_key=f"demo-{rel['rev_id']}-{d['user_id']}", via="demo_control")
                done.append({"role": role, "user_id": d["user_id"], "rev_id": rel["rev_id"], "version_no": rel["version_no"], "acknowledged_at": r["acknowledged_at"]})
        return {"acknowledged": done, "skipped": skipped, "note": "Real open and acknowledge operations recorded as each recipient, marked via demo_control."}

    @app.get("/api/demo/summary-text")
    def demo_summary(_=Depends(require_demo), user=Depends(current_user)):
        return {"text": seed.summary_text(), "label": "Synthetic dictated summary for the demo"}

    # ---------- static page ----------

    @app.get("/")
    def index():
        return FileResponse(os.path.join(STATIC, "index.html"))

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


def consolidated_missing(conn, case_id, user):
    """Union of missing slots across the case's current drafts and releases, each listed once with the roles that need it."""
    out = {}
    for p in views.list_packages(conn, case_id, user):
        cur = p.get("draft") or p.get("released")
        if not cur:
            continue
        for m in cur["missing"]:
            out.setdefault(m, set()).add(p["recipient_role"])
    return [{"property": k, "roles": sorted(v)} for k, v in sorted(out.items())]


app = create_app()
