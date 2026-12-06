# SPDX-License-Identifier: Apache-2.0

"""The compiler and selective invalidation (directive section 6).

compile_package is a pure function of database state and the simulated time.
Dependencies are recorded automatically while compiling (the read-set).
affected() decides staleness by recomputing fingerprints of candidate heads.
"""
import json
from dataclasses import dataclass, field

from . import audit, clock
from .config import is_visible, load_policy, load_template, prop_class
from .db import next_seq
from .util import canonical, hash_obj, new_id

DEFAULT_ACCEPT = ["reviewed", "disputed"]

# Test hooks: callables run at the start of affected(conn). Used by the oracle test.
AFFECTED_HOOKS: list = []

ORIGIN_LABELS = {"ai": "Live AI extraction", "fixture": "Recorded extraction", "rule": "Deterministic rules", "manual": "Manual entry"}


def origin_label(row) -> str:
    if row["method"] == "manual":
        return ORIGIN_LABELS["manual"]
    if row["extractor"] == "fixture":
        return ORIGIN_LABELS["fixture"]
    if row["method"] == "ai":
        return ORIGIN_LABELS["ai"]
    return ORIGIN_LABELS["rule"]


@dataclass
class Compiled:
    content: dict
    content_hash: str
    fingerprint: str
    deps: list
    missing: list
    exceptions: list
    valid_until: str | None
    receipt: dict
    selected: list = field(default_factory=list)


def slot_key(case_id: str, prop: str) -> str:
    return f"{case_id}:{prop}"


def compile_package(conn, package_id: str, now: str | None = None) -> Compiled:
    now = now or clock.now(conn)
    pkg = conn.execute("SELECT * FROM packages WHERE id = ?", (package_id,)).fetchone()
    case = conn.execute("SELECT * FROM cases WHERE id = ?", (pkg["case_id"],)).fetchone()
    tpl = load_template(conn, pkg["template_name"])
    pol = load_policy(conn, case["policy_name"])
    role = pkg["recipient_role"]
    context_org = pkg["context_org_id"] or case["origin_org_id"]
    deps = [("template", tpl["name"]), ("policy", pol["name"])]
    fields_out, missing, exceptions, withheld, fp_reqs, boundaries, selected_all = [], [], [], [], [], [], []

    for req in tpl["doc"]["requirements"]:
        prop = req["property"]
        deps.append(("slot", slot_key(case["id"], prop)))  # recorded whether or not anything is found
        rows = conn.execute(
            "SELECT * FROM block_revs WHERE case_id = ? AND property = ? ORDER BY item, seq", (case["id"], prop)
        ).fetchall()
        if not is_visible(pol, role, prop):
            withheld.append(prop)
            fp_reqs.append({"property": prop, "withheld": True})
            continue
        accept = req.get("accept_states", DEFAULT_ACCEPT)
        chosen = []
        for r in rows:
            for t in (r["effective_at"], r["expires_at"]):
                if t and t > now:
                    boundaries.append(t)
            if r["state"] == "candidate" and not json.loads(r["checks_json"]).get("passed", False) and r["method"] != "manual":
                exceptions.append({"kind": "unsupported_candidate", "property": prop, "item": r["item"], "rev_id": r["rev_id"]})
            if r["state"] not in accept:
                continue
            if r["effective_at"] and r["effective_at"] > now:
                continue
            if r["expires_at"] and r["expires_at"] <= now:
                exceptions.append({"kind": "expired_input", "property": prop, "item": r["item"], "rev_id": r["rev_id"]})
                continue
            if r["scope_org_id"] and r["scope_org_id"] != context_org:
                exceptions.append({"kind": "review_out_of_scope", "property": prop, "item": r["item"], "rev_id": r["rev_id"]})
                continue
            chosen.append(r)
            if r["state"] == "disputed":
                exceptions.append({"kind": "disputed_input", "property": prop, "item": r["item"], "rev_id": r["rev_id"]})
        by_item = {}
        for r in chosen:
            by_item.setdefault(r["item"], []).append(r)
        for item, rs in by_item.items():
            if len({(r["value_text"], r["unit_text"]) for r in rs}) > 1:  # differing reviewed values in one slot
                exceptions.append({"kind": "conflicting_values", "property": prop, "item": item, "rev_ids": sorted(r["rev_id"] for r in rs)})
        if not req.get("multi") and len(by_item) > 1:
            exceptions.append({"kind": "conflicting_values", "property": prop, "item": "*", "rev_ids": sorted(r["rev_id"] for r in chosen)})
        if not chosen and req.get("required"):
            missing.append(prop)
        entries = []
        for r in chosen:
            deps.append(("block_rev", r["rev_id"]))
            selected_all.append(r)
            entries.append({
                "rev_id": r["rev_id"], "item": r["item"], "value_text": r["value_text"], "unit_text": r["unit_text"],
                "state": r["state"], "method": r["method"], "origin": origin_label(r),
                "warning": "Disputed. Last known value shown. Direct communication required." if r["state"] == "disputed" else None,
            })
        fields_out.append({"property": prop, "consequence": req.get("consequence", prop_class(pol, prop)),
                           "required": bool(req.get("required")), "entries": entries})
        fp_reqs.append({"property": prop, "selected": sorted([r["rev_id"], r["state"]] for r in chosen)})

    exceptions.sort(key=canonical)
    valid_until = min(boundaries) if boundaries else None
    if valid_until:
        deps.append(("clock", valid_until))
    fingerprint = hash_obj({
        "template": tpl["sha256"], "policy": pol["sha256"], "role": role, "context_org": context_org,
        "requirements": fp_reqs, "missing": missing, "exceptions": exceptions, "withheld": withheld,
    })
    content = {
        "package_id": package_id, "case_id": case["id"], "recipient_role": role,
        "template": {"name": tpl["name"], "version": tpl["version"]},
        "policy": {"name": pol["name"], "version": pol["version"]},
        "fields": fields_out, "missing": missing, "exceptions": exceptions, "withheld_by_policy": withheld,
    }
    content_hash = hash_obj(content)
    receipt = build_receipt_base(conn, pkg, tpl, pol, selected_all, missing, exceptions, content_hash, fingerprint, now)
    return Compiled(content, content_hash, fingerprint, deps, missing, exceptions, valid_until, receipt, selected_all)


def build_receipt_base(conn, pkg, tpl, pol, selected, missing, exceptions, content_hash, fingerprint, now) -> dict:
    blocks = []
    for r in selected:
        src = conn.execute("SELECT id, sha256, content FROM sources WHERE id = ?", (r["source_id"],)).fetchone() if r["source_id"] else None
        quoted = src["content"][r["span_start"]:r["span_end"]] if src and r["span_start"] is not None else None
        blocks.append({
            "rev_id": r["rev_id"], "property": r["property"], "item": r["item"], "method": r["method"], "origin": origin_label(r),
            "state": r["state"], "reviewed_by": r["reviewed_by"], "reviewed_at": r["reviewed_at"],
            "source_id": src["id"] if src else None, "source_sha256": src["sha256"] if src else None,
            "span": [r["span_start"], r["span_end"]] if src else None, "quoted_span": quoted,
            "checks": json.loads(r["checks_json"]), "supersedes_rev": r["supersedes_rev"],
        })
    return {
        "package_id": pkg["id"], "recipient_role": pkg["recipient_role"], "content_hash": content_hash, "fingerprint": fingerprint,
        "created_at": now, "template": {"name": tpl["name"], "version": tpl["version"], "sha256": tpl["sha256"]},
        "policy": {"name": pol["name"], "version": pol["version"], "sha256": pol["sha256"]},
        "blocks": blocks, "missing": missing, "exceptions": exceptions,
    }


# ---------- package revision storage ----------

def heads(conn, case_id: str | None = None):
    """Head revision per package: the open draft if any, otherwise the released revision."""
    q = "SELECT p.id AS package_id FROM packages p" + (" WHERE p.case_id = ?" if case_id else "")
    out = {}
    for p in conn.execute(q, (case_id,) if case_id else ()):
        r = conn.execute(
            "SELECT * FROM package_revs WHERE package_id = ? AND state IN ('draft','released') "
            "ORDER BY CASE state WHEN 'draft' THEN 0 ELSE 1 END, seq DESC LIMIT 1", (p["package_id"],)
        ).fetchone()
        if r is not None:
            out[p["package_id"]] = r
    return out


def released_rev(conn, package_id: str):
    return conn.execute("SELECT * FROM package_revs WHERE package_id = ? AND state = 'released' ORDER BY seq DESC LIMIT 1", (package_id,)).fetchone()


def store_draft(conn, package_id: str, c: Compiled, version_no: int, prev_rev: str | None, now: str) -> str:
    rev_id = new_id("pr")
    conn.execute(
        "INSERT INTO package_revs(rev_id, package_id, version_no, content_json, content_hash, fingerprint, readset_json, missing_json, "
        "exceptions_json, valid_until, state, created_at, receipt_json, prev_rev, seq) VALUES (?,?,?,?,?,?,?,?,?,?, 'draft', ?,?,?,?)",
        (rev_id, package_id, version_no, canonical(c.content), c.content_hash, c.fingerprint, canonical(c.deps), canonical(c.missing),
         canonical(c.exceptions), c.valid_until, now, canonical(c.receipt), prev_rev, next_seq(conn, "package_revs")),
    )
    conn.executemany("INSERT INTO deps(package_rev_id, kind, key) VALUES (?,?,?)", [(rev_id, k, v) for k, v in c.deps])
    return rev_id


def diff_content(old: dict | None, new: dict) -> list:
    """Field level diff. Each property compares its entries, its exceptions and whether it is missing."""
    def view(content):
        if content is None:
            return {}
        out = {}
        for f in content["fields"]:
            out[f["property"]] = {
                "consequence": f["consequence"],
                "entries": [{k: e[k] for k in ("item", "value_text", "unit_text", "state", "rev_id")} for e in f["entries"]],
                "exceptions": sorted([ex["kind"] for ex in content["exceptions"] if ex.get("property") == f["property"]]),
                "missing": f["property"] in content["missing"],
            }
        for p in content.get("withheld_by_policy", []):
            out[p] = {"consequence": "withheld", "entries": [], "exceptions": [], "missing": False, "withheld": True}
        return out
    a, b = view(old), view(new)
    changes = []
    for prop in sorted(set(a) | set(b)):
        if a.get(prop) != b.get(prop):
            before, after = a.get(prop), b.get(prop)
            changes.append({
                "property": prop,
                "consequence": (after or before)["consequence"],
                "change": "added" if before is None else "removed" if after is None else "changed",
                "before": before, "after": after,
            })
    return changes


def delivery_states(conn, package_rev_id: str) -> list:
    return [dict(r) for r in conn.execute(
        "SELECT d.user_id, u.name, d.available_at, d.opened_at, d.acknowledged_at, d.failed_at, d.failure_reason "
        "FROM deliveries d JOIN users u ON u.id = d.user_id WHERE d.package_rev_id = ? ORDER BY d.user_id", (package_rev_id,))]


def affected(conn, change: dict, actor: str, now: str | None = None) -> dict:
    """Selective invalidation. change keys: case_id, kind, ref, slots [property], templates [name], policies [name], reason.

    Returns the blast radius and records it in the changes table.
    """
    now = now or clock.now(conn)
    for hook in AFFECTED_HOOKS:
        hook(conn, now)
    case_id = change.get("case_id")
    keys = set()
    for prop in change.get("slots", []):
        keys.add(("slot", slot_key(case_id, prop)))
    for t in change.get("templates", []):
        keys.add(("template", t))
    for p in change.get("policies", []):
        keys.add(("policy", p))

    all_heads = heads(conn)
    candidates = []
    for pkg_id, head in all_heads.items():
        hit = head["valid_until"] is not None and head["valid_until"] <= now
        if not hit and keys:
            for k, v in keys:
                if conn.execute("SELECT 1 FROM deps WHERE package_rev_id = ? AND kind = ? AND key = ? LIMIT 1", (head["rev_id"], k, v)).fetchone():
                    hit = True
                    break
        if hit:
            candidates.append((pkg_id, head))

    affected_list, auto_released = [], []
    affected_ids = set()
    reason = change.get("reason") or change.get("kind", "change")
    for pkg_id, head in candidates:
        c = compile_package(conn, pkg_id, now)
        if c.fingerprint == head["fingerprint"]:
            if c.valid_until != head["valid_until"]:
                # Content is unchanged but the next time boundary moved (for example a block that becomes
                # effective later). Refresh the time annotation so the clock dependency stays exact.
                conn.execute("UPDATE package_revs SET valid_until = ? WHERE rev_id = ?", (c.valid_until, head["rev_id"]))
                conn.execute("DELETE FROM deps WHERE package_rev_id = ? AND kind = 'clock'", (head["rev_id"],))
                if c.valid_until:
                    conn.execute("INSERT INTO deps(package_rev_id, kind, key) VALUES (?, 'clock', ?)", (head["rev_id"], c.valid_until))
            continue
        affected_ids.add(pkg_id)
        rel = released_rev(conn, pkg_id)
        if head["state"] == "released":
            conn.execute("UPDATE package_revs SET stale_reason = ?, stale_at = ? WHERE rev_id = ?", (reason, now, head["rev_id"]))
            audit.append(conn, now, actor, "package.stale", case_id=_case_of(conn, pkg_id), object_ref=head["rev_id"], detail={"reason_kind": change.get("kind")})
        else:
            conn.execute("UPDATE package_revs SET state = 'superseded' WHERE rev_id = ?", (head["rev_id"],))
        version_no = (rel["version_no"] if rel else 0) + 1
        new_rev = store_draft(conn, pkg_id, c, version_no, head["rev_id"], now)
        audit.append(conn, now, actor, "package.draft", case_id=_case_of(conn, pkg_id), object_ref=new_rev, detail={"package_id": pkg_id, "version_no": version_no})
        base = json.loads(rel["content_json"]) if rel else json.loads(head["content_json"])
        d = diff_content(base, c.content)
        pkg = conn.execute("SELECT * FROM packages WHERE id = ?", (pkg_id,)).fetchone()
        affected_list.append({
            "package_id": pkg_id, "recipient_role": pkg["recipient_role"], "case_id": pkg["case_id"],
            "stale_rev": rel["rev_id"] if rel else None, "stale_version": rel["version_no"] if rel else None,
            "previous_head": head["rev_id"], "new_draft": new_rev, "new_version": version_no, "diff": d,
            "deliveries": delivery_states(conn, rel["rev_id"]) if rel else [],
        })

    # Administrative auto release under the named policy (D9, I21).
    from . import ops  # local import to avoid a cycle
    for entry in affected_list:
        evidence_only = bool(change.get("slots")) and not change.get("templates") and not change.get("policies")
        if entry["stale_rev"] and evidence_only and ops.auto_release_eligible(conn, entry):
            res = ops.auto_release(conn, entry, now)
            if res:
                entry["auto_released"] = res
                auto_released.append(entry["package_id"])

    unaffected = []
    for pkg_id, head in heads(conn, case_id).items() if case_id else []:
        if pkg_id in affected_ids:
            continue
        pkg = conn.execute("SELECT * FROM packages WHERE id = ?", (pkg_id,)).fetchone()
        rel = released_rev(conn, pkg_id)
        unaffected.append({
            "package_id": pkg_id, "recipient_role": pkg["recipient_role"], "head_rev": head["rev_id"], "head_state": head["state"],
            "content_hash": head["content_hash"], "released_rev": rel["rev_id"] if rel else None,
            "deliveries": delivery_states(conn, rel["rev_id"]) if rel else [],
        })

    change_id = new_id("chg")
    result = {
        "change_id": change_id, "kind": change.get("kind"), "ref": change.get("ref"), "case_id": case_id, "at": now,
        "changed": {"slots": change.get("slots", []), "templates": change.get("templates", []), "policies": change.get("policies", [])},
        "affected": affected_list, "unaffected": unaffected, "auto_released": auto_released,
        "candidates_checked": len(candidates),
    }
    conn.execute("INSERT INTO changes(id, case_id, kind, ref, actor, at, result_json) VALUES (?,?,?,?,?,?,?)",
                 (change_id, case_id, change.get("kind", "change"), change.get("ref"), actor, now, canonical(result)))
    return result


def _case_of(conn, package_id):
    return conn.execute("SELECT case_id FROM packages WHERE id = ?", (package_id,)).fetchone()["case_id"]


def stale_heads(conn, now: str | None = None) -> set:
    """Brute force: package ids whose head fingerprint differs from a full recompile. The test oracle."""
    now = now or clock.now(conn)
    return {pid for pid, h in heads(conn).items() if compile_package(conn, pid, now).fingerprint != h["fingerprint"]}
