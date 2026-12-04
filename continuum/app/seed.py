"""Seed the synthetic demo: python -m continuum.app.seed

Creates fictional organisations, one demo user per role, synthetic templates and policy,
and one empty transfer case for a clearly fictional patient. Resets the database file.
"""
import os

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


def reset(path: str | None = None) -> str:
    path = path or default_db_path()
    if path != ":memory:":
        for suffix in ("", "-wal", "-shm", "-journal"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
    conn = connect(path)
    try:
        return seed(conn)
    finally:
        conn.close()


def reset_in_place(conn) -> str:
    """Used by the demo reset route: drop everything and reseed on the same connection."""
    conn.execute("PRAGMA foreign_keys = OFF")
    names = [r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")]
    trig = [r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'")]
    for t in trig:
        conn.execute(f"DROP TRIGGER IF EXISTS {t}")
    for n in names:
        conn.execute(f"DROP TABLE IF EXISTS {n}")
    conn.execute("PRAGMA foreign_keys = ON")
    return seed(conn)


if __name__ == "__main__":
    cid = reset()
    print(f"Seeded synthetic demo case {cid} into {default_db_path()}")
