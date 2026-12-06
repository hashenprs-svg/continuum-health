# SPDX-License-Identifier: Apache-2.0

"""Read models. Authorisation and redaction are evaluated at read time against the
current policy and current participation (invariant I20), including for historical,
stale and superseded material.
"""
import json

from . import audit, clock
from .compiler import diff_content, heads, released_rev
from .config import load_policy, visible_props
from .errors import NotAuthorised, NotFound
from .ops import NOT_RECORDED, authorise, get_case, roles_of
from .util import add_minutes

RECEIPT_FOOTER = ("This receipt records lineage and the checks that were performed. "
                  "It does not certify that the information is true or clinically accurate.")


def viewer_visibility(conn, case_id, user_id):
    """Union of properties visible to the viewer's current roles. None means all."""
    case = get_case(conn, case_id)
    pol = load_policy(conn, case["policy_name"])
    roles = roles_of(conn, case_id, user_id)
    if not roles:
        raise NotAuthorised("not a participant on this case")
    out = set()
    for r in roles:
        v = visible_props(pol, r)
        if v is None:
            return None, pol
        out |= v
    return out, pol


def redact_content(content, visible):
    if visible is None:
        return content
    c = dict(content)
    c["fields"] = [f for f in content["fields"] if f["property"] in visible]
    c["exceptions"] = [e for e in content["exceptions"] if e.get("property") in visible]
    c["missing"] = [m for m in content["missing"] if m in visible]
    c["redacted_now"] = sorted({f["property"] for f in content["fields"]} - visible)
    return c


def _pkg(conn, package_id):
    return conn.execute("SELECT * FROM packages WHERE id = ?", (package_id,)).fetchone()


def access_rev(conn, rev_id, user_id):
    """Return (rev, pkg, visible) if the user may read this revision now, else raise."""
    rev = conn.execute("SELECT * FROM package_revs WHERE rev_id = ?", (rev_id,)).fetchone()
    if rev is None:
        raise NotFound("package revision")
    pkg = _pkg(conn, rev["package_id"])
    authorise(conn, pkg["case_id"], user_id, "view_case")
    roles = roles_of(conn, pkg["case_id"], user_id)
    full = _can(conn, pkg["case_id"], user_id, "view_all_packages")
    if not full:
        if pkg["recipient_role"] not in roles:
            raise NotAuthorised("this package is not addressed to your role")
        d = conn.execute("SELECT 1 FROM deliveries WHERE package_rev_id = ? AND user_id = ?", (rev_id, user_id)).fetchone()
        if rev["state"] == "draft" or d is None:
            raise NotAuthorised("this revision was not made available to you")
    visible, _ = viewer_visibility(conn, pkg["case_id"], user_id)
    return rev, pkg, visible


def _can(conn, case_id, user_id, action):
    try:
        authorise(conn, case_id, user_id, action)
        return True
    except NotAuthorised:
        return False


def due_at(conn, pkg, rev, delivery):
    case = get_case(conn, pkg["case_id"])
    pol = load_policy(conn, case["policy_name"])
    m = pol["doc"].get("ack_due_minutes", {}).get(pkg["recipient_role"])
    if m is None or not delivery or not delivery["available_at"]:
        return None
    return add_minutes(delivery["available_at"], m)


def delivery_status(conn, pkg, rev, d, now):
    """I8 and I24: each label maps to exactly one recorded timestamp."""
    if d is None:
        return {"label": "Not released to this recipient", "available_at": None, "opened_at": None, "acknowledged_at": None, "overdue": False}
    due = due_at(conn, pkg, rev, d)
    overdue = bool(due and not d["acknowledged_at"] and due <= now and rev["state"] == "released")
    if d["failed_at"]:
        label = "Delivery failed: not available in worklist"
    elif d["acknowledged_at"]:
        label = "Acknowledged"
    elif d["opened_at"]:
        label = "Opened, not acknowledged"
    else:
        label = "Available in worklist, not opened"
    return {"label": label, "available_at": d["available_at"], "opened_at": d["opened_at"], "acknowledged_at": d["acknowledged_at"],
            "failed_at": d["failed_at"], "failure_reason": d["failure_reason"], "due_at": due, "overdue": overdue}


def rev_summary(conn, rev, visible, include_content=True):
    out = {"rev_id": rev["rev_id"], "package_id": rev["package_id"], "version_no": rev["version_no"], "state": rev["state"],
           "stale": bool(rev["stale_reason"]), "stale_reason": rev["stale_reason"], "stale_at": rev["stale_at"],
           "content_hash": rev["content_hash"], "fingerprint": rev["fingerprint"], "released_by": rev["released_by"],
           "released_at": rev["released_at"], "release_ref": rev["release_ref"], "created_at": rev["created_at"], "prev_rev": rev["prev_rev"]}
    if include_content:
        c = redact_content(json.loads(rev["content_json"]), visible)
        out["content"] = c
        out["missing"] = c["missing"]
        out["exceptions"] = c["exceptions"]
    return out


def attestation_status(conn, case_id):
    out = {}
    for kind in ("clinical_acceptance", "transfer_of_care"):
        a = conn.execute("SELECT * FROM attestations WHERE case_id = ? AND kind = ? ORDER BY at DESC LIMIT 1", (case_id, kind)).fetchone()
        out[kind] = {"recorded": True, "by": a["by_user_id"], "at": a["at"], "label": f"Attested by {a['by_user_id']} at {a['at']}"} if a else \
            {"recorded": False, "label": NOT_RECORDED}
    return out


def case_view(conn, case_id, user_id):
    role = authorise(conn, case_id, user_id, "view_case")
    case = get_case(conn, case_id)
    parts = [dict(r) for r in conn.execute(
        "SELECT p.user_id, p.role, u.name, o.name AS org FROM participants p JOIN users u ON u.id = p.user_id JOIN orgs o ON o.id = u.org_id WHERE p.case_id = ? ORDER BY p.role", (case_id,))]
    pol = load_policy(conn, case["policy_name"])
    my_roles = roles_of(conn, case_id, user_id)
    actions = sorted({a for r in my_roles for a in pol["doc"].get("actions", {}).get(r, [])})
    return {"id": case["id"], "kind": case["kind"], "subject_label": case["subject_label"], "version": case["version"],
            "origin_org_id": case["origin_org_id"], "created_at": case["created_at"], "participants": parts, "my_roles": my_roles,
            "my_actions": actions, "attestations": attestation_status(conn, case_id), "policy": {"name": pol["name"], "version": pol["version"]},
            "bulk_accept_allowlist": pol["doc"].get("bulk_accept_allowlist", []),
            "now": clock.now(conn), "role": role}


def list_blocks(conn, case_id, user_id):
    authorise(conn, case_id, user_id, "view_blocks")
    visible, _ = viewer_visibility(conn, case_id, user_id)
    out = []
    for r in conn.execute("SELECT * FROM block_revs WHERE case_id = ? ORDER BY seq", (case_id,)):
        if visible is not None and r["property"] not in visible:
            continue
        from .compiler import origin_label
        disp = conn.execute("SELECT id, by_user, at, reason FROM disputes WHERE rev_id = ? ORDER BY at", (r["rev_id"],)).fetchall()
        out.append({k: r[k] for k in ("rev_id", "property", "item", "value_text", "unit_text", "source_id", "span_start", "span_end", "method", "state",
                                      "supersedes_rev", "created_by", "created_at", "reviewed_by", "reviewed_at", "expires_at", "scope_org_id", "extractor")}
                   | {"checks": json.loads(r["checks_json"]), "origin": origin_label(r), "disputes": [dict(d) for d in disp]})
    return out


def get_source(conn, source_id, user_id):
    s = conn.execute("SELECT * FROM sources WHERE id = ?", (source_id,)).fetchone()
    if s is None:
        raise NotFound("source")
    authorise(conn, s["case_id"], user_id, "view_sources")
    return {k: s[k] for k in ("id", "case_id", "kind", "content", "sha256", "created_by", "created_at")}


def list_sources(conn, case_id, user_id):
    authorise(conn, case_id, user_id, "view_sources")
    return [dict(r) for r in conn.execute("SELECT id, kind, content, sha256, created_by, created_at FROM sources WHERE case_id = ? ORDER BY created_at, id", (case_id,))]


def list_packages(conn, case_id, user_id):
    authorise(conn, case_id, user_id, "view_case")
    full = _can(conn, case_id, user_id, "view_all_packages")
    roles = roles_of(conn, case_id, user_id)
    visible, _ = viewer_visibility(conn, case_id, user_id)
    now = clock.now(conn)
    out = []
    for pkg in conn.execute("SELECT * FROM packages WHERE case_id = ? ORDER BY recipient_role", (case_id,)).fetchall():
        if not full and pkg["recipient_role"] not in roles:
            continue
        rel = released_rev(conn, pkg["id"])
        draft = conn.execute("SELECT * FROM package_revs WHERE package_id = ? AND state = 'draft' ORDER BY seq DESC LIMIT 1", (pkg["id"],)).fetchone()
        entry = {"package_id": pkg["id"], "recipient_role": pkg["recipient_role"], "template_name": pkg["template_name"], "label": pkg["label"]}
        if rel is not None:
            ok = full or conn.execute("SELECT 1 FROM deliveries WHERE package_rev_id = ? AND user_id = ?", (rel["rev_id"], user_id)).fetchone()
            if ok:
                entry["released"] = rev_summary(conn, rel, visible)
                entry["released"]["deliveries"] = [
                    dict(delivery_status(conn, pkg, rel, d, now), user_id=d["user_id"])
                    for d in conn.execute("SELECT * FROM deliveries WHERE package_rev_id = ? ORDER BY user_id", (rel["rev_id"],)).fetchall()
                    if full or d["user_id"] == user_id]
                entry["released"]["diff"] = rev_diff(conn, rel, visible)
        if draft is not None and full:
            entry["draft"] = rev_summary(conn, draft, visible)
            base = json.loads(rel["content_json"]) if rel else None
            entry["draft"]["diff_from_released"] = _redact_diff(diff_content(base, json.loads(draft["content_json"])), visible) if rel else []
            from .ops import _releasable
            entry["draft"]["release_blockers"] = _releasable(conn, draft, now)
        out.append(entry)
    return out


def _redact_diff(d, visible):
    if visible is None:
        return d
    return [x for x in d if x["property"] in visible]


def rev_diff(conn, rev, visible):
    """Diff of this revision against the previously released revision of the same package."""
    prev = conn.execute(
        "SELECT * FROM package_revs WHERE package_id = ? AND released_at IS NOT NULL AND seq < ? ORDER BY seq DESC LIMIT 1",
        (rev["package_id"], rev["seq"])).fetchone()
    if prev is None:
        return []
    return _redact_diff(diff_content(json.loads(prev["content_json"]), json.loads(rev["content_json"])), visible)


def package_view(conn, rev_id, user_id):
    rev, pkg, visible = access_rev(conn, rev_id, user_id)
    out = rev_summary(conn, rev, visible)
    out["recipient_role"] = pkg["recipient_role"]
    out["case_id"] = pkg["case_id"]
    d = conn.execute("SELECT * FROM deliveries WHERE package_rev_id = ? AND user_id = ?", (rev_id, user_id)).fetchone()
    out["my_delivery"] = delivery_status(conn, pkg, rev, d, clock.now(conn)) if d else None
    if rev["stale_reason"]:
        out["stale_notice"] = "This version is under reassessment. Last known values are shown. " + "Direct communication required. Use the existing escalation process."
    return out


def package_diff(conn, rev_id, user_id):
    rev, pkg, visible = access_rev(conn, rev_id, user_id)
    return {"rev_id": rev_id, "version_no": rev["version_no"], "diff": rev_diff(conn, rev, visible)}


def receipt(conn, rev_id, user_id):
    rev, pkg, visible = access_rev(conn, rev_id, user_id)
    base = json.loads(rev["receipt_json"])
    blocks = base["blocks"] if visible is None else [b for b in base["blocks"] if b["property"] in visible]
    if not _can(conn, pkg["case_id"], user_id, "view_sources"):
        blocks = [dict(b, quoted_span=b["quoted_span"]) for b in blocks]
    rel_actor = rev["released_by"]
    return dict(base, blocks=blocks,
                missing=[m for m in base["missing"] if visible is None or m in visible],
                exceptions=[e for e in base["exceptions"] if visible is None or e.get("property") in visible],
                package_rev=rev["rev_id"], version_no=rev["version_no"], status=_status_text(rev),
                release={"ref": rev["release_ref"], "actor": rel_actor, "at": rev["released_at"]} if rev["release_ref"] else None,
                supersedes=rev["prev_rev"], footer=RECEIPT_FOOTER)


def _status_text(rev):
    if rev["state"] == "released" and rev["stale_reason"]:
        return f"Released, stale: {rev['stale_reason']}"
    return {"draft": "Draft, not released", "released": "Released, current", "superseded": "Superseded"}[rev["state"]]


def audit_view(conn, case_id, user_id):
    authorise(conn, case_id, user_id, "view_audit")
    visible, _ = viewer_visibility(conn, case_id, user_id)
    out = []
    for r in conn.execute(
            "SELECT id, ts, actor, action, case_id, object_ref, detail_json, hash FROM audit WHERE case_id = ? ORDER BY id", (case_id,)):
        e = dict(r)
        detail = json.loads(e.pop("detail_json"))
        # I12 and I20: an event about a property the viewer may not see keeps its place in the
        # chain (id, time, actor, action, hash) but its detail is withheld, evaluated at read time.
        if visible is not None and "property" in detail and detail["property"] not in visible:
            detail = {"restricted": True}
        e["detail"] = detail
        out.append(e)
    return out


def audit_verify(conn, case_id, user_id):
    authorise(conn, case_id, user_id, "view_audit")
    return audit.verify(conn)


def tasks_view(conn, case_id, user_id):
    authorise(conn, case_id, user_id, "view_case")
    out = []
    hidden = hidden_props(conn, case_id, user_id)
    for t in conn.execute("SELECT * FROM tasks WHERE case_id = ? ORDER BY assigned_at, id", (case_id,)):
        out.append(task_dict(t, hidden))
    return out


RESTRICTED_TASK_TITLE = "Direct contact task about an item not visible to your role"


def hidden_props(conn, case_id, user_id):
    """Properties the viewer may not see now (I12, I20). Empty when everything is visible."""
    visible, pol = viewer_visibility(conn, case_id, user_id)
    if visible is None:
        return set()
    return set(pol["doc"].get("property_class", {})) - visible


def task_dict(t, hidden=()):
    d = dict(t)
    # A system task title can name a property. Never name one the viewer cannot see.
    if any(prop in d["title"] for prop in hidden):
        d["title"] = RESTRICTED_TASK_TITLE
    if t["completed_at"]:
        d["status"] = "Task completed"
    elif t["declined_at"]:
        d["status"] = f"Declined. Remains with {t['assigned_by']}"
    elif t["accepted_at"]:
        d["status"] = f"Task accepted by {t['owner_user_id']}"
    else:
        d["status"] = f"Not accepted. Remains with {t['assigned_by']}"
    return d


def graph(conn, case_id, user_id, change_id=None):
    """Nodes and edges for the blast radius view, from real engine output."""
    authorise(conn, case_id, user_id, "view_graph")
    visible, _ = viewer_visibility(conn, case_id, user_id)
    now = clock.now(conn)
    change = None
    if change_id:
        row = conn.execute("SELECT * FROM changes WHERE id = ?", (change_id,)).fetchone()
        if row is None:
            raise NotFound("change")
        change = json.loads(row["result_json"])
        if row["case_id"] not in (None, case_id):
            raise NotFound("change on this case")
    else:
        row = conn.execute("SELECT * FROM changes WHERE case_id = ? AND kind IN ('correction','dispute','manual') ORDER BY rowid DESC LIMIT 1", (case_id,)).fetchone()
        change = json.loads(row["result_json"]) if row else None
    affected_ids = {a["package_id"] for a in (change or {}).get("affected", []) if a.get("case_id") == case_id}
    auto_ids = set((change or {}).get("auto_released", []))
    changed_slots = set((change or {}).get("changed", {}).get("slots", []))
    if visible is not None:
        changed_slots &= visible
    pkgs = []
    for pkg in conn.execute("SELECT * FROM packages WHERE case_id = ? ORDER BY recipient_role", (case_id,)).fetchall():
        rel = released_rev(conn, pkg["id"])
        head = heads(conn, case_id).get(pkg["id"])
        rev = rel or head
        deps = {(r["kind"], r["key"]) for r in conn.execute("SELECT kind, key FROM deps WHERE package_rev_id = ?", (rev["rev_id"],))} if rev else set()
        reads = sorted(k.split(":", 1)[1] for kind, k in deps if kind == "slot")
        if visible is not None:
            reads = [p for p in reads if p in visible]
        recips = []
        if rel:
            for d in conn.execute("SELECT d.*, u.name FROM deliveries d JOIN users u ON u.id = d.user_id WHERE package_rev_id = ?", (rel["rev_id"],)).fetchall():
                st = delivery_status(conn, pkg, rel, d, now)
                recips.append({"user_id": d["user_id"], "name": d["name"], "status": st["label"], "acknowledged_at": d["acknowledged_at"], "overdue": st["overdue"]})
        pkgs.append({"package_id": pkg["id"], "recipient_role": pkg["recipient_role"], "reads": reads,
                     "affected": pkg["id"] in affected_ids, "released_rev": rel["rev_id"] if rel else None,
                     "version_no": rel["version_no"] if rel else None, "stale": bool(rel and rel["stale_reason"]),
                     "head_state": head["state"] if head else None, "head_version": head["version_no"] if head else None,
                     "content_hash": rel["content_hash"] if rel else None,
                     "label": _graph_label(pkg["id"] in affected_ids, pkg["id"] in auto_ids, rel, recips),
                     "recipients": recips})
    return {"change": {"id": change["change_id"], "kind": change["kind"], "at": change["at"], "slots": sorted(changed_slots),
                       "auto_released": change.get("auto_released", [])} if change else None,
            "packages": pkgs}


def _graph_label(affected, auto, rel, recips):
    """I24: wording follows recorded facts only."""
    acked = bool(recips) and all(r["acknowledged_at"] for r in recips)
    if affected:
        if rel and rel["stale_reason"]:
            return "affected, under reassessment"
        if auto:
            return "affected, reissued under administrative policy"
        return "affected, new version released"
    if acked:
        return "unchanged, acknowledgement preserved"
    return "unchanged, not reissued"


def blast(conn, case_id, user_id, change_id):
    authorise(conn, case_id, user_id, "view_graph")
    visible, _ = viewer_visibility(conn, case_id, user_id)
    row = conn.execute("SELECT * FROM changes WHERE id = ?", (change_id,)).fetchone()
    if row is None or row["case_id"] not in (None, case_id):
        raise NotFound("change on this case")
    res = json.loads(row["result_json"])
    res["affected"] = [dict(a, diff=_redact_diff(a["diff"], visible)) for a in res["affected"] if a.get("case_id") == case_id]
    if visible is not None:
        res["changed"]["slots"] = [s for s in res["changed"]["slots"] if s in visible]
    return res


def worklist(conn, user_id):
    now = clock.now(conn)
    out = {"user_id": user_id, "now": now, "packages": [], "tasks": [], "overdue": []}
    cases = [r["case_id"] for r in conn.execute("SELECT DISTINCT case_id FROM participants WHERE user_id = ?", (user_id,))]
    for cid in cases:
        roles = roles_of(conn, cid, user_id)
        if not _can(conn, cid, user_id, "view_case"):
            continue
        visible, _ = viewer_visibility(conn, cid, user_id)
        full = _can(conn, cid, user_id, "view_all_packages")
        for pkg in conn.execute("SELECT * FROM packages WHERE case_id = ?", (cid,)).fetchall():
            rel = released_rev(conn, pkg["id"])
            if rel is None:
                continue
            if pkg["recipient_role"] in roles:
                d = conn.execute("SELECT * FROM deliveries WHERE package_rev_id = ? AND user_id = ?", (rel["rev_id"], user_id)).fetchone()
                if d is not None and d["available_at"]:
                    item = rev_summary(conn, rel, visible)
                    item.update(recipient_role=pkg["recipient_role"], case_id=cid, delivery=delivery_status(conn, pkg, rel, d, now),
                                diff=rev_diff(conn, rel, visible))
                    if rel["stale_reason"]:
                        item["stale_notice"] = "Under reassessment. Last known values shown. Direct communication required. Use the existing escalation process."
                    out["packages"].append(item)
            if full or "coordinator" in roles:
                for d in conn.execute("SELECT * FROM deliveries WHERE package_rev_id = ?", (rel["rev_id"],)).fetchall():
                    st = delivery_status(conn, pkg, rel, d, now)
                    if st["overdue"]:
                        out["overdue"].append({"case_id": cid, "package_id": pkg["id"], "recipient_role": pkg["recipient_role"], "user_id": d["user_id"],
                                               "rev_id": rel["rev_id"], "version_no": rel["version_no"], "due_at": st["due_at"],
                                               "label": f"Acknowledgement overdue: {pkg['recipient_role']} v{rel['version_no']}"})
        for t in conn.execute("SELECT * FROM tasks WHERE case_id = ? AND completed_at IS NULL ORDER BY assigned_at", (cid,)).fetchall():
            if t["owner_user_id"] == user_id or (t["owner_role"] in roles and not t["owner_user_id"]) or t["assigned_by"] == user_id:
                out["tasks"].append(task_dict(t, hidden_props(conn, cid, user_id)))
    return out


def usage_total(conn):
    r = conn.execute("SELECT COUNT(*) AS n, COALESCE(SUM(input_tokens),0) AS i, COALESCE(SUM(output_tokens),0) AS o, COALESCE(SUM(cost_usd),0) AS c FROM usage").fetchone()
    return {"calls": r["n"], "input_tokens": r["i"], "output_tokens": r["o"], "cost_usd": round(r["c"], 6)}
