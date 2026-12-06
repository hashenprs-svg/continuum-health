# SPDX-License-Identifier: Apache-2.0

"""Hash chained, append only audit log (invariant I17: identifiers and actions only)."""
from .util import canonical, sha256_hex

GENESIS = "0" * 64


def _row_hash(prev_hash, ts, actor, action, case_id, object_ref, detail_json) -> str:
    return sha256_hex(canonical([prev_hash, ts, actor, action, case_id, object_ref, detail_json]))


def append(conn, ts, actor, action, case_id=None, object_ref=None, detail=None) -> int:
    detail_json = canonical(detail or {})
    row = conn.execute("SELECT hash FROM audit ORDER BY id DESC LIMIT 1").fetchone()
    prev = row["hash"] if row else GENESIS
    h = _row_hash(prev, ts, actor, action, case_id, object_ref, detail_json)
    cur = conn.execute(
        "INSERT INTO audit(ts, actor, action, case_id, object_ref, detail_json, prev_hash, hash) VALUES (?,?,?,?,?,?,?,?)",
        (ts, actor, action, case_id, object_ref, detail_json, prev, h),
    )
    return cur.lastrowid


def verify(conn) -> dict:
    prev = GENESIS
    n = 0
    for r in conn.execute("SELECT * FROM audit ORDER BY id"):
        n += 1
        if r["prev_hash"] != prev:
            return {"ok": False, "checked": n, "broken_at": r["id"], "reason": "previous hash does not match"}
        h = _row_hash(r["prev_hash"], r["ts"], r["actor"], r["action"], r["case_id"], r["object_ref"], r["detail_json"])
        if h != r["hash"]:
            return {"ok": False, "checked": n, "broken_at": r["id"], "reason": "row hash does not match its contents"}
        prev = r["hash"]
    return {"ok": True, "checked": n, "broken_at": None, "reason": None}
