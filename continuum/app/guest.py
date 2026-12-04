"""Isolated guest demonstration mode (GUEST_ACCESS_PLAN.md). Active only with CONTINUUM_GUEST=1.

Each visitor gets a private sandbox: one SQLite file created from the synthetic seed, found through
a small registry database. The sandbox file path always comes from the registry row, never from the
cookie value, and tokens must match a strict hex pattern before any lookup. The guest process never
opens the judging database: startup refuses any guest directory that overlaps its path.
NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY.
"""
import os
import re
import secrets
import sqlite3
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

from continuum.core.db import connect, default_db_path

from . import seed as seedmod

TOKEN_RE = re.compile(r"^[0-9a-f]{64}$")
NOTICE = "Synthetic data only. Do not enter real patient information. Simulated clinical roles."
TTL_MAX = 120


def _int_env(env, name, default, lo=0, hi=None):
    try:
        v = int(env.get(name, default))
    except (TypeError, ValueError):
        v = default
    v = max(lo, v)
    return min(v, hi) if hi is not None else v


class GuestConfig:
    def __init__(self, env=None, **over):
        env = os.environ if env is None else env
        self.dir = os.path.abspath(over.pop("dir", None) or env.get("CONTINUUM_GUEST_DIR") or os.path.join("data", "guest"))
        self.ttl_minutes = min(over.pop("ttl_minutes", None) or _int_env(env, "CONTINUUM_GUEST_TTL_MINUTES", 45, 1, TTL_MAX), TTL_MAX)
        self.max_sandboxes = over.pop("max_sandboxes", None) or _int_env(env, "CONTINUUM_GUEST_MAX", 40, 1)
        self.secure_always = env.get("CONTINUUM_GUEST_SECURE") == "1"
        self.judging_db = os.path.abspath(over.pop("judging_db", None) or env.get("CONTINUUM_DB") or default_db_path())
        self.limits = {"per_sandbox_per_minute": 240, "per_address_per_minute": 600, "starts_per_address_per_10_minutes": 6,
                       "starts_per_minute_overall": 30, "body_bytes": 65536, "source_chars": 6000, "sources_per_sandbox": 20,
                       "block_revisions_per_sandbox": 300}
        self.limits.update(over.pop("limits", {}))
        if over:
            raise TypeError(f"unknown guest settings: {sorted(over)}")

    def check_isolation(self):
        """Refuse to run when the guest directory equals, contains or lies inside the judging database path."""
        g = os.path.realpath(self.dir)
        j = os.path.realpath(self.judging_db)
        if g == j or j.startswith(g + os.sep) or g.startswith(j + os.sep):
            raise RuntimeError("guest directory overlaps the judging database path; refusing to start guest mode")


class RateLimiter:
    """In memory sliding windows. check returns None when allowed, else seconds to wait."""

    def __init__(self):
        self.hits = defaultdict(deque)
        self.lock = threading.Lock()

    def check(self, key, limit, window_s):
        now = time.monotonic()
        with self.lock:
            q = self.hits[key]
            while q and q[0] <= now - window_s:
                q.popleft()
            if len(q) >= limit:
                return max(1, int(q[0] + window_s - now) + 1)
            q.append(now)
            return None


def _now():
    return datetime.now(timezone.utc)


def _iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


class Registry:
    def __init__(self, cfg: GuestConfig):
        self.cfg = cfg
        os.makedirs(cfg.dir, exist_ok=True)
        self.path = os.path.join(cfg.dir, "registry.db")
        self.lock = threading.Lock()
        c = self._conn()
        try:
            c.execute("CREATE TABLE IF NOT EXISTS sandboxes(token TEXT PRIMARY KEY, file TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL, expires_at TEXT NOT NULL)")
        finally:
            c.close()

    def _conn(self):
        c = sqlite3.connect(self.path, isolation_level=None, timeout=10, check_same_thread=False)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA busy_timeout = 10000")
        return c

    def _remove_file(self, f):
        for suffix in ("", "-wal", "-shm", "-journal"):
            try:
                os.remove(f + suffix)
            except FileNotFoundError:
                pass

    def sweep(self):
        now = _iso(_now())
        with self.lock:
            c = self._conn()
            try:
                rows = c.execute("SELECT token, file FROM sandboxes WHERE expires_at <= ?", (now,)).fetchall()
                for r in rows:
                    self._remove_file(r["file"])
                    c.execute("DELETE FROM sandboxes WHERE token = ?", (r["token"],))
            finally:
                c.close()
        return len(rows)

    def live_count(self):
        c = self._conn()
        try:
            return c.execute("SELECT COUNT(*) AS n FROM sandboxes WHERE expires_at > ?", (_iso(_now()),)).fetchone()["n"]
        finally:
            c.close()

    def create(self):
        """Returns (token, row) or None when at capacity. The seed is written before the row is visible."""
        self.sweep()
        with self.lock:
            if self.live_count() >= self.cfg.max_sandboxes:
                return None
            token = secrets.token_hex(32)
            f = os.path.join(self.cfg.dir, f"sb_{secrets.token_hex(12)}.db")
            created = _now()
            expires = created + timedelta(minutes=self.cfg.ttl_minutes)
            c = self._conn()
            try:
                c.execute("INSERT INTO sandboxes(token, file, created_at, expires_at) VALUES (?,?,?,?)", (token, f, _iso(created), _iso(expires)))
            finally:
                c.close()
        try:
            conn = connect(f)
            try:
                seedmod.seed(conn)
            finally:
                conn.close()
        except Exception:
            self.end(token)
            raise
        return token, self.lookup(token)

    def lookup(self, token):
        """Valid, unexpired sandbox row for a well formed token, else None."""
        if not token or not TOKEN_RE.match(token):
            return None
        c = self._conn()
        try:
            r = c.execute("SELECT * FROM sandboxes WHERE token = ?", (token,)).fetchone()
        finally:
            c.close()
        if r is None or r["expires_at"] <= _iso(_now()):
            return None
        f = os.path.realpath(r["file"])
        if os.path.dirname(f) != os.path.realpath(self.cfg.dir) or not os.path.exists(f):
            return None
        return dict(r)

    def end(self, token):
        if not token or not TOKEN_RE.match(token):
            return False
        with self.lock:
            c = self._conn()
            try:
                r = c.execute("SELECT file FROM sandboxes WHERE token = ?", (token,)).fetchone()
                if r is None:
                    return False
                self._remove_file(r["file"])
                c.execute("DELETE FROM sandboxes WHERE token = ?", (token,))
                return True
            finally:
                c.close()

    def expire_now(self, token):
        """Test hook: mark a sandbox as expired."""
        c = self._conn()
        try:
            c.execute("UPDATE sandboxes SET expires_at = ? WHERE token = ?", ("2000-01-01T00:00:00Z", token))
        finally:
            c.close()


def minutes_left(row):
    exp = datetime.strptime(row["expires_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return max(0, int((exp - _now()).total_seconds() // 60))


def seconds_left(row):
    exp = datetime.strptime(row["expires_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return max(0, int((exp - _now()).total_seconds()))


def stage(conn):
    """Bring the sandbox case to the staged demo state through real core operations: the same end state
    as scripts/demo_stage.py staging (heart rate and the unsupported allergy candidate held)."""
    from continuum.core import ops

    from .extractors import FixtureExtractor, RuleExtractor
    cid = conn.execute("SELECT id FROM cases ORDER BY created_at LIMIT 1").fetchone()["id"]
    ver = lambda: conn.execute("SELECT version FROM cases WHERE id = ?", (cid,)).fetchone()["version"]
    src = ops.ingest(conn, cid, seedmod.summary_text(), "u_referrer")
    ops.propose(conn, cid, src["source_id"], [FixtureExtractor(), RuleExtractor()], "u_referrer")
    bulk = ops.accept_all_supported(conn, cid, "u_referrer", ver())
    for c in bulk["needs_individual_confirmation"]:
        if not c["text_found_in_source"] or (c["property"], c["item"]) == ("observation", "hr"):
            continue
        ops.review(conn, c["rev_id"], "accept", "u_referrer", ver(), confirm_meaning=True)
    return cid
