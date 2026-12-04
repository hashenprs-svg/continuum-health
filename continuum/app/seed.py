"""Seed the synthetic demo: python -m continuum.app.seed

Creates fictional organisations, one demo user per role, synthetic templates and policy,
and one empty transfer case for a clearly fictional patient. Resets the database file.
"""
import os
import sqlite3

from continuum.core import ops
from continuum.core.db import connect, default_db_path, init_schema

from . import domain

SUMMARY_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "summary.txt")
START_TIME = "2026-12-05T09:00:00Z"


def summary_text() -> str:
    with open(SUMMARY_PATH, encoding="utf-8") as f:
        return f.read()


def seed(conn) -> str:
    init_schema(conn, START_TIME)
    for oid, name in domain.ORGS:
        conn.execute("INSERT INTO orgs(id, name) VALUES (?,?)", (oid, name))
    for uid, name, org, _role in domain.USERS:
        conn.execute("INSERT INTO users(id, name, org_id) VALUES (?,?,?)", (uid, name, org))
    for name, doc in domain.TEMPLATES.items():
        ops.put_template(conn, name, doc)
    ops.put_policy(conn, "transfer_policy", domain.TRANSFER_POLICY_V1)
    ops.put_policy(conn, "transfer_policy", domain.TRANSFER_POLICY)  # version 2 adds bulk_accept_allowlist (I25)
    participants = [(uid, role) for uid, _n, _o, role in domain.USERS if role]
    return ops.create_case(conn, "transfer", "Jordan Sample (synthetic patient)", "org_wattle", "u_referrer", "transfer_policy",
                           participants, domain.PACKAGE_SPECS)


def _save_usage(conn):
    """The AI usage ledger survives demo resets so the budget cap holds across restarts."""
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM usage")]
    except sqlite3.Error:
        return []


def _restore_usage(conn, rows):
    for r in rows:
        r.pop("id", None)
        cols = [c for c in r if c in {x["name"] for x in conn.execute("PRAGMA table_info(usage)")}]
        conn.execute(f"INSERT INTO usage({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})", [r[c] for c in cols])


def reset(path: str | None = None) -> str:
    path = path or default_db_path()
    kept = []
    if path != ":memory:" and os.path.exists(path):
        old = connect(path)
        try:
            kept = _save_usage(old)
        finally:
            old.close()
    if path != ":memory:":
        for suffix in ("", "-wal", "-shm", "-journal"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
    conn = connect(path)
    try:
        cid = seed(conn)
        _restore_usage(conn, kept)
        return cid
    finally:
        conn.close()


def reset_in_place(conn) -> str:
    """Used by the demo reset route: drop everything and reseed on the same connection."""
    kept = _save_usage(conn)
    conn.execute("PRAGMA foreign_keys = OFF")
    names = [r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")]
    trig = [r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'")]
    for t in trig:
        conn.execute(f"DROP TRIGGER IF EXISTS {t}")
    for n in names:
        conn.execute(f"DROP TABLE IF EXISTS {n}")
    conn.execute("PRAGMA foreign_keys = ON")
    cid = seed(conn)
    _restore_usage(conn, kept)
    return cid


if __name__ == "__main__":
    cid = reset()
    print(f"Seeded synthetic demo case {cid} into {default_db_path()}")
