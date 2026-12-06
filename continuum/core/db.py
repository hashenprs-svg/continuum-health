# SPDX-License-Identifier: Apache-2.0

"""SQLite schema and connection handling. Standard library sqlite3 only.

Immutability (invariant I4) is enforced with triggers: content columns of
sources, block revisions, package revisions and audit rows cannot change.
"""
import os
import sqlite3
from contextlib import contextmanager

SCHEMA = r"""
CREATE TABLE IF NOT EXISTS orgs(id TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, name TEXT NOT NULL, org_id TEXT NOT NULL REFERENCES orgs(id));
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL, expires_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS clock(id INTEGER PRIMARY KEY CHECK (id = 1), now TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS templates(id TEXT PRIMARY KEY, name TEXT NOT NULL, version INTEGER NOT NULL, json TEXT NOT NULL, sha256 TEXT NOT NULL, UNIQUE(name, version));
CREATE TABLE IF NOT EXISTS policies(id TEXT NOT NULL, version INTEGER NOT NULL, json TEXT NOT NULL, sha256 TEXT NOT NULL, PRIMARY KEY(id, version));
CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY, kind TEXT NOT NULL, subject_label TEXT NOT NULL, origin_org_id TEXT NOT NULL REFERENCES orgs(id), policy_name TEXT NOT NULL, created_by TEXT NOT NULL, created_at TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS participants(case_id TEXT NOT NULL REFERENCES cases(id), user_id TEXT NOT NULL REFERENCES users(id), role TEXT NOT NULL, PRIMARY KEY(case_id, user_id, role));
CREATE TABLE IF NOT EXISTS sources(id TEXT PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id), kind TEXT NOT NULL, content TEXT NOT NULL, sha256 TEXT NOT NULL, created_by TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS block_revs(
  rev_id TEXT PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id), property TEXT NOT NULL, item TEXT NOT NULL DEFAULT '',
  value_text TEXT NOT NULL, unit_text TEXT NOT NULL DEFAULT '', value_json TEXT, source_id TEXT REFERENCES sources(id),
  span_start INTEGER, span_end INTEGER, method TEXT NOT NULL CHECK (method IN ('ai','rule','manual')),
  state TEXT NOT NULL CHECK (state IN ('candidate','reviewed','rejected','disputed','superseded')),
  supersedes_rev TEXT REFERENCES block_revs(rev_id), checks_json TEXT NOT NULL, effective_at TEXT, expires_at TEXT,
  scope_org_id TEXT, created_by TEXT NOT NULL, created_at TEXT NOT NULL, reviewed_by TEXT, reviewed_at TEXT, state_changed_at TEXT NOT NULL,
  extractor TEXT, seq INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_block_slot ON block_revs(case_id, property, item);
CREATE TABLE IF NOT EXISTS disputes(id TEXT PRIMARY KEY, rev_id TEXT NOT NULL REFERENCES block_revs(rev_id), by_user TEXT NOT NULL, at TEXT NOT NULL, reason TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS packages(id TEXT PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id), recipient_role TEXT NOT NULL, template_name TEXT NOT NULL, context_org_id TEXT, label TEXT, UNIQUE(case_id, recipient_role));
CREATE TABLE IF NOT EXISTS package_revs(
  rev_id TEXT PRIMARY KEY, package_id TEXT NOT NULL REFERENCES packages(id), version_no INTEGER NOT NULL,
  content_json TEXT NOT NULL, content_hash TEXT NOT NULL, fingerprint TEXT NOT NULL, readset_json TEXT NOT NULL,
  missing_json TEXT NOT NULL, exceptions_json TEXT NOT NULL, valid_until TEXT,
  state TEXT NOT NULL CHECK (state IN ('draft','released','superseded')),
  stale_reason TEXT, stale_at TEXT, released_by TEXT, released_at TEXT, release_ref TEXT,
  created_at TEXT NOT NULL, receipt_json TEXT NOT NULL, prev_rev TEXT, seq INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS deps(package_rev_id TEXT NOT NULL REFERENCES package_revs(rev_id), kind TEXT NOT NULL CHECK (kind IN ('slot','block_rev','template','policy','clock')), key TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS ix_deps_key ON deps(kind, key);
CREATE TABLE IF NOT EXISTS deliveries(package_rev_id TEXT NOT NULL REFERENCES package_revs(rev_id), user_id TEXT NOT NULL REFERENCES users(id), available_at TEXT, opened_at TEXT, acknowledged_at TEXT, ack_idem_key TEXT, failed_at TEXT, failure_reason TEXT, PRIMARY KEY(package_rev_id, user_id));
CREATE TABLE IF NOT EXISTS faults(kind TEXT NOT NULL, key TEXT NOT NULL, PRIMARY KEY(kind, key));
CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id), kind TEXT NOT NULL, title TEXT NOT NULL, owner_role TEXT, owner_user_id TEXT, assigned_by TEXT NOT NULL, package_rev_id TEXT, assigned_at TEXT NOT NULL, accepted_at TEXT, completed_at TEXT, declined_at TEXT, due_at TEXT, origin TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS attestations(id TEXT PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id), kind TEXT NOT NULL CHECK (kind IN ('clinical_acceptance','transfer_of_care')), by_user_id TEXT NOT NULL, at TEXT NOT NULL, note TEXT);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, case_id TEXT, object_ref TEXT, detail_json TEXT NOT NULL, prev_hash TEXT NOT NULL, hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS changes(id TEXT PRIMARY KEY, case_id TEXT, kind TEXT NOT NULL, ref TEXT, actor TEXT NOT NULL, at TEXT NOT NULL, result_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS releases(id TEXT PRIMARY KEY, idem_key TEXT UNIQUE, case_id TEXT NOT NULL, actor TEXT NOT NULL, at TEXT NOT NULL, result_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS usage(id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, case_id TEXT, model TEXT NOT NULL, input_tokens INTEGER NOT NULL, output_tokens INTEGER NOT NULL, cost_usd REAL NOT NULL);
CREATE TABLE IF NOT EXISTS seqgen(name TEXT PRIMARY KEY, value INTEGER NOT NULL);

CREATE TRIGGER IF NOT EXISTS t_sources_noupd BEFORE UPDATE ON sources BEGIN SELECT RAISE(ABORT, 'sources are immutable'); END;
CREATE TRIGGER IF NOT EXISTS t_sources_nodel BEFORE DELETE ON sources BEGIN SELECT RAISE(ABORT, 'sources are immutable'); END;
CREATE TRIGGER IF NOT EXISTS t_audit_noupd BEFORE UPDATE ON audit BEGIN SELECT RAISE(ABORT, 'audit is append only'); END;
CREATE TRIGGER IF NOT EXISTS t_audit_nodel BEFORE DELETE ON audit BEGIN SELECT RAISE(ABORT, 'audit is append only'); END;
CREATE TRIGGER IF NOT EXISTS t_block_content BEFORE UPDATE ON block_revs
 WHEN NEW.value_text IS NOT OLD.value_text OR NEW.unit_text IS NOT OLD.unit_text OR NEW.property IS NOT OLD.property
   OR NEW.item IS NOT OLD.item OR NEW.case_id IS NOT OLD.case_id OR NEW.source_id IS NOT OLD.source_id
   OR NEW.span_start IS NOT OLD.span_start OR NEW.span_end IS NOT OLD.span_end OR NEW.method IS NOT OLD.method
   OR NEW.checks_json IS NOT OLD.checks_json OR NEW.supersedes_rev IS NOT OLD.supersedes_rev
   OR NEW.expires_at IS NOT OLD.expires_at OR NEW.effective_at IS NOT OLD.effective_at OR NEW.value_json IS NOT OLD.value_json
 BEGIN SELECT RAISE(ABORT, 'block revision content is immutable'); END;
CREATE TRIGGER IF NOT EXISTS t_block_nodel BEFORE DELETE ON block_revs BEGIN SELECT RAISE(ABORT, 'block revisions are immutable'); END;
CREATE TRIGGER IF NOT EXISTS t_pkg_content BEFORE UPDATE ON package_revs
 WHEN NEW.content_json IS NOT OLD.content_json OR NEW.content_hash IS NOT OLD.content_hash OR NEW.fingerprint IS NOT OLD.fingerprint
   OR NEW.readset_json IS NOT OLD.readset_json OR NEW.receipt_json IS NOT OLD.receipt_json OR NEW.package_id IS NOT OLD.package_id
   OR NEW.version_no IS NOT OLD.version_no OR NEW.missing_json IS NOT OLD.missing_json OR NEW.exceptions_json IS NOT OLD.exceptions_json
 BEGIN SELECT RAISE(ABORT, 'package revision content is immutable'); END;
CREATE TRIGGER IF NOT EXISTS t_pkg_nodel BEFORE DELETE ON package_revs BEGIN SELECT RAISE(ABORT, 'package revisions are immutable'); END;
"""


def default_db_path() -> str:
    return os.environ.get("CONTINUUM_DB", os.path.join("data", "continuum.db"))


def connect(path: str | None = None) -> sqlite3.Connection:
    path = path or default_db_path()
    if path != ":memory:":
        d = os.path.dirname(path)
        if d:
            os.makedirs(d, exist_ok=True)
    conn = sqlite3.connect(path, isolation_level=None, check_same_thread=False, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 10000")
    return conn


USAGE_COLUMNS = {"purpose": "TEXT", "latency_ms": "INTEGER", "status": "TEXT", "estimated": "INTEGER NOT NULL DEFAULT 0", "output_path": "TEXT"}


def migrate(conn: sqlite3.Connection) -> None:
    """Release 3: extend the usage ledger in place. Existing rows keep their values."""
    have = {r["name"] for r in conn.execute("PRAGMA table_info(usage)")}
    for name, decl in USAGE_COLUMNS.items():
        if name not in have:
            conn.execute(f"ALTER TABLE usage ADD COLUMN {name} {decl}")


def init_schema(conn: sqlite3.Connection, start_time: str = "2026-12-05T09:00:00Z") -> None:
    conn.executescript(SCHEMA)
    migrate(conn)
    if conn.execute("SELECT 1 FROM clock WHERE id = 1").fetchone() is None:
        conn.execute("INSERT INTO clock(id, now) VALUES (1, ?)", (start_time,))


@contextmanager
def tx(conn: sqlite3.Connection):
    """Reentrant transaction. The outermost call owns BEGIN and COMMIT."""
    if conn.in_transaction:
        yield conn
        return
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")


def next_seq(conn: sqlite3.Connection, name: str) -> int:
    row = conn.execute("SELECT value FROM seqgen WHERE name = ?", (name,)).fetchone()
    v = (row["value"] if row else 0) + 1
    conn.execute("INSERT INTO seqgen(name, value) VALUES (?, ?) ON CONFLICT(name) DO UPDATE SET value = excluded.value", (name, v))
    return v
