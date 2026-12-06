# SPDX-License-Identifier: Apache-2.0

"""Core operations (directive section 7). Every operation: authorisation check, one
transaction, audit events, typed errors. The model never decides a state (D6).
"""
import json

from . import audit, clock
from .compiler import (affected, compile_package, diff_content, heads, released_rev, store_draft)
from .config import load_policy, load_template, prop_class, validate_policy
from .db import next_seq, tx
from .errors import Conflict, Invalid, NotAuthorised, NotFound, Unavailable
from .support import check as support_check
from .util import add_minutes, canonical, hash_obj, new_id, sha256_hex

DIRECT_CONTACT_NOTICE = "Direct communication required. Use the existing escalation process."
NOT_RECORDED = "Not recorded in CONTINUUM. Follow the existing clinical process."
ORIGIN_LABEL_BY_NAME = {"anthropic": "Live Claude extraction", "fixture": "Recorded extraction", "rules": "Deterministic extraction"}
UNSCOPED = "*"  # review valid in every institutional context (used by the credential example)


# ---------- lookups and authorisation ----------

def get_case(conn, case_id):
    r = conn.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
    if r is None:
        raise NotFound("case")
    return r


def roles_of(conn, case_id, user_id) -> list:
    return [r["role"] for r in conn.execute("SELECT role FROM participants WHERE case_id = ? AND user_id = ? ORDER BY role", (case_id, user_id))]


def can(conn, case_id, user_id, action) -> bool:
    try:
        authorise(conn, case_id, user_id, action)
        return True
    except (NotAuthorised, NotFound):
        return False


def authorise(conn, case_id, user_id, action) -> str:
    """Invariant I11: session is checked by the app, then participation on this case, then the policy table.
    Evaluated against current participation and current policy at call time (I20)."""
    case = get_case(conn, case_id)
    roles = roles_of(conn, case_id, user_id)
    if not roles:
        raise NotAuthorised("not a participant on this case")
    pol = load_policy(conn, case["policy_name"])
    for role in roles:
        if action in pol["doc"].get("actions", {}).get(role, []):
            return role
    raise NotAuthorised(f"action {action} not permitted for role {','.join(roles)}")


def _check_version(case, expected_version):
    if expected_version is not None and int(expected_version) != case["version"]:
        raise Conflict(f"case version is {case['version']}, expected {expected_version}")


def _bump(conn, case_id):
    conn.execute("UPDATE cases SET version = version + 1 WHERE id = ?", (case_id,))


def get_block(conn, rev_id):
    r = conn.execute("SELECT * FROM block_revs WHERE rev_id = ?", (rev_id,)).fetchone()
    if r is None:
        raise NotFound("block revision")
    return r


def _set_block_state(conn, rev_id, state, actor, now, reviewed=False, extra=None):
    if reviewed:
        conn.execute("UPDATE block_revs SET state = ?, state_changed_at = ?, reviewed_by = ?, reviewed_at = ? WHERE rev_id = ?",
                     (state, now, actor, now, rev_id))
    else:
        conn.execute("UPDATE block_revs SET state = ?, state_changed_at = ? WHERE rev_id = ?", (state, now, rev_id))
    row = get_block(conn, rev_id)
    audit.append(conn, now, actor, f"block.{state}", case_id=row["case_id"], object_ref=rev_id,
                 detail={"property": row["property"], "item": row["item"], **(extra or {})})


def _insert_block(conn, case_id, prop, item, value_text, unit_text, method, state, actor, now, source_id=None,
                  span=(None, None), checks=None, supersedes=None, effective_at=None, expires_at=None, scope_org_id=None,
                  extractor=None, reviewed=False):
    rev_id = new_id("br")
    conn.execute(
        "INSERT INTO block_revs(rev_id, case_id, property, item, value_text, unit_text, value_json, source_id, span_start, span_end, method, state, "
        "supersedes_rev, checks_json, effective_at, expires_at, scope_org_id, created_by, created_at, reviewed_by, reviewed_at, state_changed_at, extractor, seq) "
        "VALUES (?,?,?,?,?,?,NULL,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (rev_id, case_id, prop, item or "", value_text, unit_text or "", source_id, span[0], span[1], method, state, supersedes,
         canonical(checks or {"passed": True, "checks": [], "note": "manual entry, no source span"}), effective_at, expires_at,
         scope_org_id, actor, now, actor if reviewed else None, now if reviewed else None, now, extractor, next_seq(conn, "block_revs")),
    )
    audit.append(conn, now, actor, f"block.create.{state}", case_id=case_id, object_ref=rev_id, detail={"property": prop, "item": item or "", "method": method})
    return rev_id


def bulk_allowlist(conn, case) -> set:
    """I25: properties that may be accepted in bulk on textual support alone."""
    return set(load_policy(conn, case["policy_name"])["doc"].get("bulk_accept_allowlist", []))


def _vocab_check(conn, case, prop):
    pol = load_policy(conn, case["policy_name"])
    if prop not in pol["doc"].get("property_class", {}):
        raise Invalid(f"property {prop} is not in the vocabulary")
    return pol


# ---------- configuration ----------

def put_template(conn, name, doc, actor="system"):
    with tx(conn):
        now = clock.now(conn)
        row = conn.execute("SELECT MAX(version) AS v FROM templates WHERE name = ?", (name,)).fetchone()
        v = (row["v"] or 0) + 1
        conn.execute("INSERT INTO templates(id, name, version, json, sha256) VALUES (?,?,?,?,?)",
                     (f"{name}@{v}", name, v, canonical(doc), hash_obj(doc)))
        audit.append(conn, now, actor, "template.put", object_ref=f"{name}@{v}", detail={"sha256": hash_obj(doc)})
        blast = affected(conn, {"kind": "template", "ref": f"{name}@{v}", "templates": [name], "reason": f"Template {name} changed to version {v}"}, actor, now) if v > 1 else None
        return {"name": name, "version": v, "blast": blast}


def put_policy(conn, name, doc, actor="system"):
    validate_policy(doc)
    with tx(conn):
        now = clock.now(conn)
        row = conn.execute("SELECT MAX(version) AS v FROM policies WHERE id = ?", (name,)).fetchone()
        v = (row["v"] or 0) + 1
        doc = dict(doc, name=name, version=v)
        conn.execute("INSERT INTO policies(id, version, json, sha256) VALUES (?,?,?,?)", (name, v, canonical(doc), hash_obj(doc)))
        audit.append(conn, now, actor, "policy.put", object_ref=f"{name}@{v}", detail={"sha256": hash_obj(doc)})
        blast = affected(conn, {"kind": "policy", "ref": f"{name}@{v}", "policies": [name], "reason": f"Policy {name} changed to version {v}"}, actor, now) if v > 1 else None
        return {"name": name, "version": v, "blast": blast}


def create_case(conn, kind, subject_label, origin_org_id, actor, policy_name, participants, packages):
    """participants: [(user_id, role)]. packages: [{recipient_role, template_name, context_org_id?, label?}]."""
    with tx(conn):
        now = clock.now(conn)
        load_policy(conn, policy_name)
        case_id = new_id("case")
        conn.execute("INSERT INTO cases(id, kind, subject_label, origin_org_id, policy_name, created_by, created_at) VALUES (?,?,?,?,?,?,?)",
                     (case_id, kind, subject_label, origin_org_id, policy_name, actor, now))
        for uid, role in participants:
            conn.execute("INSERT INTO participants(case_id, user_id, role) VALUES (?,?,?)", (case_id, uid, role))
        audit.append(conn, now, actor, "case.create", case_id=case_id, object_ref=case_id, detail={"kind": kind})
        for p in packages:
            load_template(conn, p["template_name"])
            pid = new_id("pkg")
            conn.execute("INSERT INTO packages(id, case_id, recipient_role, template_name, context_org_id, label) VALUES (?,?,?,?,?,?)",
                         (pid, case_id, p["recipient_role"], p["template_name"], p.get("context_org_id"), p.get("label")))
            c = compile_package(conn, pid, now)
            rev = store_draft(conn, pid, c, 1, None, now)
            audit.append(conn, now, actor, "package.draft", case_id=case_id, object_ref=rev, detail={"package_id": pid, "version_no": 1})
        return case_id


def set_participation(conn, case_id, user_id, role, present: bool, actor):
    """Add or remove a participant. Removal takes effect on every read at once (I20)."""
    with tx(conn):
        authorise(conn, case_id, actor, "manage_participants")
        now = clock.now(conn)
        if present:
            conn.execute("INSERT OR IGNORE INTO participants(case_id, user_id, role) VALUES (?,?,?)", (case_id, user_id, role))
        else:
            conn.execute("DELETE FROM participants WHERE case_id = ? AND user_id = ? AND role = ?", (case_id, user_id, role))
        _bump(conn, case_id)
        audit.append(conn, now, actor, "participant.add" if present else "participant.remove", case_id=case_id, object_ref=user_id, detail={"role": role})


# ---------- capture and review ----------

def ingest(conn, case_id, text, actor, kind="dictation"):
    if not text or not text.strip():
        raise Invalid("source text is empty")
    with tx(conn):
        authorise(conn, case_id, actor, "ingest")
        now = clock.now(conn)
        sid = new_id("src")
        sha = sha256_hex(text)
        conn.execute("INSERT INTO sources(id, case_id, kind, content, sha256, created_by, created_at) VALUES (?,?,?,?,?,?,?)",
                     (sid, case_id, kind, text, sha, actor, now))
        _bump(conn, case_id)
        audit.append(conn, now, actor, "source.ingest", case_id=case_id, object_ref=sid, detail={"sha256": sha, "length": len(text)})
        return {"source_id": sid, "sha256": sha}


def propose(conn, case_id, source_id, extractors, actor):
    """Run extractors in order. A failing extractor stores nothing; the next one is tried.
    Returns status 'ok' or 'degraded'. Candidates always start as candidate (I1)."""
    with tx(conn):
        authorise(conn, case_id, actor, "propose")
        src = conn.execute("SELECT * FROM sources WHERE id = ?", (source_id,)).fetchone()
        if src is None or src["case_id"] != case_id:
            raise NotFound("source on this case")  # evidence never crosses cases (I11)
        case = get_case(conn, case_id)
        pol = load_policy(conn, case["policy_name"])
        vocab = pol["doc"].get("property_class", {})
    notes, cands, used = [], None, None
    for ex in extractors:
        try:
            out = ex.extract(src["content"], source_sha256=src["sha256"], case_id=case_id, conn=conn)
        except Unavailable as e:
            notes.append({"extractor": ex.name, "status": "unavailable", "detail": e.detail})
            continue
        if out is None:
            notes.append({"extractor": ex.name, "status": "not_applicable"})
            continue
        cands, used = out, ex
        break
    with tx(conn):
        now = clock.now(conn)
        degraded = "; ".join(f"{n['extractor']}: {n['detail']}" for n in notes if n["status"] == "unavailable") or None
        if cands is None:
            audit.append(conn, now, actor, "propose.degraded", case_id=case_id, object_ref=source_id, detail={"notes": [n["extractor"] for n in notes]})
            return {"status": "degraded", "extractor": None, "candidates": [], "notes": notes, "origin_label": None,
                    "degraded": degraded or "no extractor applied",
                    "message": "Extraction unavailable. Nothing was stored. Continue with manual entry."}
        stored, dropped, slots = [], 0, set()
        for cd in cands:
            prop = cd.get("property")
            if prop not in vocab:
                dropped += 1  # I18: properties outside the vocabulary are dropped
                continue
            res = support_check(src["content"], cd)
            unc = cd.get("uncertainty")
            if unc:
                res["uncertainty"] = unc
            rev = _insert_block(conn, case_id, prop, cd.get("item", ""), cd.get("value_text", ""), cd.get("unit_text", ""),
                                used.method, "candidate", actor, now, source_id=source_id,
                                span=(cd.get("span_start"), cd.get("span_end")), checks=res, extractor=used.name)
            stored.append({"rev_id": rev, "property": prop, "item": cd.get("item", ""), "passed": res["passed"], "uncertainty": unc or None})
            slots.add(prop)
        _bump(conn, case_id)
        audit.append(conn, now, actor, "propose", case_id=case_id, object_ref=source_id,
                     detail={"extractor": used.name, "stored": len(stored), "dropped": dropped})
        blast = affected(conn, {"case_id": case_id, "kind": "propose", "ref": source_id, "slots": sorted(slots), "reason": "New candidates proposed"}, actor, now)
        status = "degraded" if notes and any(n["status"] == "unavailable" for n in notes) else "ok"
        out = {"status": status, "extractor": used.name, "origin": used.label, "candidates": stored, "dropped": dropped,
               "notes": notes, "change_id": blast["change_id"], "degraded": degraded,
               "origin_label": getattr(used, "origin_label", None) or ORIGIN_LABEL_BY_NAME.get(used.name, used.label)}
        if getattr(used, "last_path", None):
            out["structured_output_path"] = used.last_path
        return out


def review(conn, rev_id, decision, actor, expected_version, manual_value=None, manual_unit="", confirm_meaning=False):
    """decision: accept, reject, or replace (manual value). Always a human (I1).
    I25: accepting a property outside the bulk allowlist needs confirm_meaning=True from the caller."""
    with tx(conn):
        row = get_block(conn, rev_id)
        case = get_case(conn, row["case_id"])
        authorise(conn, case["id"], actor, "review")
        _check_version(case, expected_version)
        if row["state"] != "candidate":
            raise Conflict(f"block is {row['state']}, only candidates can be reviewed")
        now = clock.now(conn)
        result = {"rev_id": rev_id}
        if decision == "accept":
            checks = json.loads(row["checks_json"])
            if row["method"] != "manual" and not checks.get("passed"):
                raise Invalid("candidate failed the support check and cannot be accepted as is. Enter a manual value instead.")
            needs_confirm = row["property"] not in bulk_allowlist(conn, case)
            if needs_confirm and confirm_meaning is not True:
                raise Invalid("this value needs explicit confirmation of its meaning (confirm_meaning true). "
                              "Text found in source does not establish negation, timing or attribution.")
            _set_block_state(conn, rev_id, "reviewed", actor, now, reviewed=True,
                             extra={"confirmed_meaning": True} if needs_confirm else {"bulk_allowlisted": True})
            conn.execute("UPDATE block_revs SET scope_org_id = COALESCE(scope_org_id, ?) WHERE rev_id = ?", (case["origin_org_id"], rev_id))
            if row["supersedes_rev"]:
                prev = get_block(conn, row["supersedes_rev"])
                if prev["state"] in ("reviewed", "disputed"):
                    _set_block_state(conn, prev["rev_id"], "superseded", actor, now)
        elif decision == "reject":
            _set_block_state(conn, rev_id, "rejected", actor, now)
        elif decision == "replace":
            if not manual_value or not manual_value.strip():
                raise Invalid("a manual value is required")
            _set_block_state(conn, rev_id, "superseded", actor, now)
            new = _insert_block(conn, case["id"], row["property"], row["item"], manual_value, manual_unit, "manual", "reviewed", actor, now,
                                supersedes=rev_id, scope_org_id=case["origin_org_id"], reviewed=True)
            result["new_rev_id"] = new
        else:
            raise Invalid("decision must be accept, reject or replace")
        _bump(conn, case["id"])
        blast = affected(conn, {"case_id": case["id"], "kind": "review", "ref": rev_id, "slots": [row["property"]], "reason": f"Review: {row['property']}"}, actor, now)
        result["change_id"] = blast["change_id"]
        return result


def accept_all_supported(conn, case_id, actor, expected_version):
    with tx(conn):
        case = get_case(conn, case_id)
        authorise(conn, case_id, actor, "review")
        _check_version(case, expected_version)
        now = clock.now(conn)
        allow = bulk_allowlist(conn, case)
        accepted, slots, needs = [], set(), []
        for r in conn.execute("SELECT * FROM block_revs WHERE case_id = ? AND state = 'candidate' ORDER BY seq", (case_id,)).fetchall():
            passed = r["method"] != "manual" and json.loads(r["checks_json"]).get("passed")
            if not passed or r["property"] not in allow:
                needs.append({"rev_id": r["rev_id"], "property": r["property"], "item": r["item"], "text_found_in_source": bool(passed)})
                continue
            if passed:
                _set_block_state(conn, r["rev_id"], "reviewed", actor, now, reviewed=True, extra={"bulk_allowlisted": True})
                conn.execute("UPDATE block_revs SET scope_org_id = COALESCE(scope_org_id, ?) WHERE rev_id = ?", (case["origin_org_id"], r["rev_id"]))
                accepted.append(r["rev_id"])
                slots.add(r["property"])
        _bump(conn, case_id)
        blast = affected(conn, {"case_id": case_id, "kind": "review", "ref": "accept_all_supported", "slots": sorted(slots), "reason": "Accepted supported candidates"}, actor, now)
        return {"accepted": accepted, "needs_individual_confirmation": needs, "change_id": blast["change_id"]}


def add_manual(conn, case_id, prop, item, value_text, unit_text, actor, expected_version, effective_at=None, expires_at=None, scope_org_id=None):
    if not value_text or not value_text.strip():
        raise Invalid("value is required")
    with tx(conn):
        case = get_case(conn, case_id)
        authorise(conn, case_id, actor, "add_manual")
        _check_version(case, expected_version)
        _vocab_check(conn, case, prop)
        now = clock.now(conn)
        rev = _insert_block(conn, case_id, prop, item, value_text, unit_text, "manual", "reviewed", actor, now,
                            effective_at=effective_at, expires_at=expires_at,
                            scope_org_id=None if scope_org_id == UNSCOPED else (scope_org_id or case["origin_org_id"]), reviewed=True)
        _bump(conn, case_id)
        blast = affected(conn, {"case_id": case_id, "kind": "manual", "ref": rev, "slots": [prop], "reason": f"Added: {prop}"}, actor, now)
        return {"rev_id": rev, "change_id": blast["change_id"], "blast": blast}


def _direct_contact(conn, case, prop, actor, now, ref):
    pol = load_policy(conn, case["policy_name"])
    if prop_class(pol, prop) != "clinical":
        return None
    tid = new_id("task")
    conn.execute(
        "INSERT INTO tasks(id, case_id, kind, title, owner_role, owner_user_id, assigned_by, package_rev_id, assigned_at, accepted_at, origin) "
        "VALUES (?,?,?,?,NULL,?,?,NULL,?,?,?)",
        (tid, case["id"], "direct_contact_confirmation", f"Confirm direct contact made about the {prop} change",
         actor, actor, now, now, "rule:direct_contact_required"))
    audit.append(conn, now, actor, "task.create", case_id=case["id"], object_ref=tid, detail={"kind": "direct_contact_confirmation", "ref": ref})
    return {"notice": DIRECT_CONTACT_NOTICE, "task_id": tid}


def dispute(conn, rev_id, actor, reason, expected_version=None):
    """D7: anyone on the case can dispute. The stale flag travels with no approval."""
    if not reason or not reason.strip():
        raise Invalid("a reason is required")
    with tx(conn):
        row = get_block(conn, rev_id)
        case = get_case(conn, row["case_id"])
        authorise(conn, case["id"], actor, "dispute")
        _check_version(case, expected_version)
        if row["state"] != "reviewed":
            raise Conflict(f"block is {row['state']}, only reviewed blocks can be disputed")
        now = clock.now(conn)
        did = new_id("dsp")
        conn.execute("INSERT INTO disputes(id, rev_id, by_user, at, reason) VALUES (?,?,?,?,?)", (did, rev_id, actor, now, reason))
        _set_block_state(conn, rev_id, "disputed", actor, now)
        _bump(conn, case["id"])
        dc = _direct_contact(conn, case, row["property"], actor, now, did)
        blast = affected(conn, {"case_id": case["id"], "kind": "dispute", "ref": rev_id, "slots": [row["property"]],
                                "reason": f"Disputed: {row['property']}" + (f" ({row['item']})" if row["item"] else "")}, actor, now)
        return {"dispute_id": did, "change_id": blast["change_id"], "direct_contact": dc, "blast": blast}


def correct(conn, rev_id, actor, value_text, unit_text="", expected_version=None, submit_reviewed=False,
            source_id=None, span_start=None, span_end=None, expires_at=None):
    """Correction is a new revision pointing at the one it supersedes (I4)."""
    if not value_text or not value_text.strip():
        raise Invalid("a corrected value is required")
    with tx(conn):
        row = get_block(conn, rev_id)
        case = get_case(conn, row["case_id"])
        authorise(conn, case["id"], actor, "correct")
        _check_version(case, expected_version)
        if row["state"] not in ("reviewed", "disputed"):
            raise Conflict(f"block is {row['state']}, only reviewed or disputed blocks can be corrected")
        now = clock.now(conn)
        checks, method, span = None, "manual", (None, None)
        if source_id:
            src = conn.execute("SELECT * FROM sources WHERE id = ?", (source_id,)).fetchone()
            if src is None or src["case_id"] != case["id"]:
                raise NotFound("source on this case")
            checks = support_check(src["content"], {"value_text": value_text, "unit_text": unit_text, "span_start": span_start, "span_end": span_end})
            if not checks["passed"]:
                raise Invalid("corrected value is not found in the cited source span")
            span = (span_start, span_end)
        if submit_reviewed:
            authorise(conn, case["id"], actor, "review")
            new = _insert_block(conn, case["id"], row["property"], row["item"], value_text, unit_text, method, "reviewed", actor, now,
                                source_id=source_id, span=span, checks=checks, supersedes=rev_id, scope_org_id=case["origin_org_id"],
                                expires_at=expires_at, reviewed=True)
            _set_block_state(conn, rev_id, "superseded", actor, now)
        else:
            new = _insert_block(conn, case["id"], row["property"], row["item"], value_text, unit_text, method, "candidate", actor, now,
                                source_id=source_id, span=span, checks=checks, supersedes=rev_id, expires_at=expires_at)
            if row["state"] == "reviewed":
                _set_block_state(conn, rev_id, "disputed", actor, now)
        _bump(conn, case["id"])
        dc = _direct_contact(conn, case, row["property"], actor, now, new)
        blast = affected(conn, {"case_id": case["id"], "kind": "correction", "ref": new, "slots": [row["property"]],
                                "reason": f"Corrected: {row['property']}" + (f" ({row['item']})" if row["item"] else "")}, actor, now)
        return {"new_rev_id": new, "change_id": blast["change_id"], "direct_contact": dc, "blast": blast}


# ---------- release and delivery ----------

def _releasable(conn, rev, now):
    """I5 and I23. Returns a list of reasons the revision cannot be released (empty if it can)."""
    reasons = []
    content = json.loads(rev["content_json"])
    for f in content["fields"]:
        if f["consequence"] != "clinical":
            continue
        for e in f["entries"]:
            if e["state"] != "reviewed":
                reasons.append(f"{f['property']} is {e['state']}")
    for ex in content["exceptions"]:
        if ex["kind"] in ("disputed_input", "conflicting_values"):
            reasons.append(f"{ex['kind']} on {ex['property']}")
    fresh = compile_package(conn, rev["package_id"], now)
    if fresh.fingerprint != rev["fingerprint"]:
        reasons.append("evidence, policy, template or expiry changed since this draft was compiled")
    return sorted(set(reasons))


def _do_release(conn, rev, actor, now, release_id, pol):
    pkg = conn.execute("SELECT * FROM packages WHERE id = ?", (rev["package_id"],)).fetchone()
    prev = released_rev(conn, rev["package_id"])
    if prev is not None:
        conn.execute("UPDATE package_revs SET state = 'superseded' WHERE rev_id = ?", (prev["rev_id"],))
    conn.execute("UPDATE package_revs SET state = 'released', released_by = ?, released_at = ?, release_ref = ? WHERE rev_id = ?",
                 (actor, now, release_id, rev["rev_id"]))
    deliveries = []
    for u in conn.execute("SELECT user_id FROM participants WHERE case_id = ? AND role = ?", (pkg["case_id"], pkg["recipient_role"])).fetchall():
        failed = conn.execute("SELECT 1 FROM faults WHERE kind = 'delivery' AND key IN (?, ?)", (u["user_id"], pkg["recipient_role"])).fetchone()
        if failed:
            conn.execute("INSERT INTO deliveries(package_rev_id, user_id, failed_at, failure_reason) VALUES (?,?,?,?)",
                         (rev["rev_id"], u["user_id"], now, "Simulated delivery failure. Not available in worklist."))
            audit.append(conn, now, actor, "delivery.failed", case_id=pkg["case_id"], object_ref=rev["rev_id"], detail={"user_id": u["user_id"]})
        else:
            conn.execute("INSERT INTO deliveries(package_rev_id, user_id, available_at) VALUES (?,?,?)", (rev["rev_id"], u["user_id"], now))
            audit.append(conn, now, actor, "delivery.available", case_id=pkg["case_id"], object_ref=rev["rev_id"], detail={"user_id": u["user_id"]})
        deliveries.append({"user_id": u["user_id"], "available": not failed})
    audit.append(conn, now, actor, "package.release", case_id=pkg["case_id"], object_ref=rev["rev_id"],
                 detail={"release_id": release_id, "content_hash": rev["content_hash"], "supersedes": prev["rev_id"] if prev else None,
                         "policy": f"{pol['name']}@{pol['version']}", "policy_sha256": pol["sha256"]})
    return {"package_rev": rev["rev_id"], "package_id": rev["package_id"], "version_no": rev["version_no"],
            "supersedes": prev["rev_id"] if prev else None, "deliveries": deliveries}


def release(conn, case_id, items, actor, idem_key=None, expected_version=None):
    """One action covering a set of package revisions bound to their content hashes (D8, I5, I6, I16, I23)."""
    if not items:
        raise Invalid("nothing to release")
    with tx(conn):
        if idem_key:
            prior = conn.execute("SELECT * FROM releases WHERE idem_key = ?", (idem_key,)).fetchone()
            if prior is not None:
                if prior["actor"] != actor or prior["case_id"] != case_id:
                    raise Conflict("idempotency key already used for a different request")
                return dict(json.loads(prior["result_json"]), replayed=True)
        case = get_case(conn, case_id)
        authorise(conn, case_id, actor, "release")
        _check_version(case, expected_version)
        now = clock.now(conn)
        pol = load_policy(conn, case["policy_name"])
        revs = []
        for it in items:
            rev = conn.execute("SELECT * FROM package_revs WHERE rev_id = ?", (it.get("package_rev"),)).fetchone()
            if rev is None:
                raise NotFound("package revision")
            pkg = conn.execute("SELECT * FROM packages WHERE id = ?", (rev["package_id"],)).fetchone()
            if pkg["case_id"] != case_id:
                raise NotFound("package revision on this case")
            if rev["state"] != "draft":
                raise Conflict(f"revision {rev['rev_id']} is {rev['state']}, only the current draft can be released")
            if rev["content_hash"] != it.get("content_hash"):
                raise Conflict(f"content hash mismatch for {rev['rev_id']}")
            reasons = _releasable(conn, rev, now)
            if reasons:
                raise Conflict(f"revision {rev['rev_id']} cannot be released: " + "; ".join(reasons))
            revs.append(rev)
        release_id = new_id("rel")
        results = [_do_release(conn, rev, actor, now, release_id, pol) for rev in revs]
        _bump(conn, case_id)
        result = {"release_id": release_id, "released": results, "policy": {"name": pol["name"], "version": pol["version"], "sha256": pol["sha256"]},
                  "status_text": "Available in worklist"}
        conn.execute("INSERT INTO releases(id, idem_key, case_id, actor, at, result_json) VALUES (?,?,?,?,?,?)",
                     (release_id, idem_key, case_id, actor, now, canonical(result)))
        return result


def auto_release_eligible(conn, entry) -> bool:
    """I21: every changed property must be on the policy's explicit allowlist."""
    case = get_case(conn, entry["case_id"])
    pol = load_policy(conn, case["policy_name"])
    doc = pol["doc"]
    if not doc.get("admin_auto_release"):
        return False
    allow = set(doc.get("auto_release_allowlist", [])) - set(doc.get("never_auto_release", []))
    if not entry["diff"]:
        return False
    for d in entry["diff"]:
        if d["property"] not in allow or prop_class(pol, d["property"]) != "administrative" or d["consequence"] == "clinical":
            return False
    return True


def auto_release(conn, entry, now):
    case = get_case(conn, entry["case_id"])
    pol = load_policy(conn, case["policy_name"])
    rev = conn.execute("SELECT * FROM package_revs WHERE rev_id = ?", (entry["new_draft"],)).fetchone()
    if _releasable(conn, rev, now):
        return None
    rule = pol["doc"].get("rules", {}).get("auto_release", "admin_auto_release")
    actor = f"policy:{pol['name']}:{pol['version']}"
    release_id = new_id("rel")
    res = _do_release(conn, rev, actor, now, release_id, pol)
    result = {"release_id": release_id, "released": [res], "rule": rule, "actor": actor,
              "policy": {"name": pol["name"], "version": pol["version"], "sha256": pol["sha256"]}, "status_text": "Available in worklist"}
    conn.execute("INSERT INTO releases(id, idem_key, case_id, actor, at, result_json) VALUES (?,?,?,?,?,?)",
                 (release_id, None, case["id"], actor, now, canonical(result)))
    return result


def _pkg_rev_for_recipient(conn, rev_id, actor):
    rev = conn.execute("SELECT * FROM package_revs WHERE rev_id = ?", (rev_id,)).fetchone()
    if rev is None:
        raise NotFound("package revision")
    pkg = conn.execute("SELECT * FROM packages WHERE id = ?", (rev["package_id"],)).fetchone()
    roles = roles_of(conn, pkg["case_id"], actor)
    if pkg["recipient_role"] not in roles:
        raise NotAuthorised("this package is not addressed to your role on this case")
    return rev, pkg


def open_package(conn, rev_id, actor, via=None):
    with tx(conn):
        rev, pkg = _pkg_rev_for_recipient(conn, rev_id, actor)
        authorise(conn, pkg["case_id"], actor, "open")
        d = conn.execute("SELECT * FROM deliveries WHERE package_rev_id = ? AND user_id = ?", (rev_id, actor)).fetchone()
        if d is None or d["available_at"] is None:
            raise Conflict("this revision is not available in your worklist")
        now = clock.now(conn)
        if d["opened_at"] is None:
            conn.execute("UPDATE deliveries SET opened_at = ? WHERE package_rev_id = ? AND user_id = ?", (now, rev_id, actor))
            audit.append(conn, now, actor, "delivery.opened", case_id=pkg["case_id"], object_ref=rev_id, detail={"via": via} if via else None)
        return {"package_rev": rev_id, "opened_at": d["opened_at"] or now}


def acknowledge(conn, rev_id, content_hash, actor, idem_key=None, via=None):
    """I7: bound to one revision by hash. A non current or stale revision is rejected with Conflict."""
    with tx(conn):
        rev, pkg = _pkg_rev_for_recipient(conn, rev_id, actor)
        authorise(conn, pkg["case_id"], actor, "ack")
        d = conn.execute("SELECT * FROM deliveries WHERE package_rev_id = ? AND user_id = ?", (rev_id, actor)).fetchone()
        if d is not None and d["acknowledged_at"] is not None:
            if idem_key and d["ack_idem_key"] and d["ack_idem_key"] != idem_key and content_hash != rev["content_hash"]:
                raise Conflict("content hash does not match")
            return {"package_rev": rev_id, "acknowledged_at": d["acknowledged_at"], "replayed": True}
        if rev["state"] != "released":
            raise Conflict(f"revision is {rev['state']}, not the current released version")
        if rev["stale_reason"]:
            raise Conflict("revision is stale. A corrected version is being prepared.")
        if content_hash != rev["content_hash"]:
            raise Conflict("content hash does not match the current revision")
        if d is None or d["available_at"] is None:
            raise Conflict("this revision is not available in your worklist")
        now = clock.now(conn)
        conn.execute("UPDATE deliveries SET acknowledged_at = ?, ack_idem_key = ?, opened_at = COALESCE(opened_at, ?) WHERE package_rev_id = ? AND user_id = ?",
                     (now, idem_key, now, rev_id, actor))
        audit.append(conn, now, actor, "delivery.acknowledged", case_id=pkg["case_id"], object_ref=rev_id,
                     detail={"content_hash": content_hash, **({"via": via} if via else {})})
        return {"package_rev": rev_id, "acknowledged_at": now, "replayed": False}


def set_fault(conn, kind, key, on=True):
    with tx(conn):
        if on:
            conn.execute("INSERT OR IGNORE INTO faults(kind, key) VALUES (?,?)", (kind, key))
        else:
            conn.execute("DELETE FROM faults WHERE kind = ? AND key = ?", (kind, key))


def redeliver(conn, rev_id, user_id, actor):
    with tx(conn):
        rev = conn.execute("SELECT * FROM package_revs WHERE rev_id = ?", (rev_id,)).fetchone()
        if rev is None:
            raise NotFound("package revision")
        pkg = conn.execute("SELECT * FROM packages WHERE id = ?", (rev["package_id"],)).fetchone()
        authorise(conn, pkg["case_id"], actor, "release")
        d = conn.execute("SELECT * FROM deliveries WHERE package_rev_id = ? AND user_id = ?", (rev_id, user_id)).fetchone()
        if d is None or d["failed_at"] is None:
            raise Conflict("no failed delivery to retry")
        if rev["state"] != "released":
            raise Conflict("only the current released revision can be redelivered")
        if conn.execute("SELECT 1 FROM faults WHERE kind = 'delivery' AND key IN (?, ?)", (user_id, pkg["recipient_role"])).fetchone():
            raise Unavailable("delivery is still failing")
        now = clock.now(conn)
        conn.execute("UPDATE deliveries SET available_at = ?, failed_at = NULL, failure_reason = NULL WHERE package_rev_id = ? AND user_id = ?", (now, rev_id, user_id))
        audit.append(conn, now, actor, "delivery.available", case_id=pkg["case_id"], object_ref=rev_id, detail={"user_id": user_id, "retry": True})
        return {"package_rev": rev_id, "user_id": user_id, "available_at": now}


# ---------- tasks and attestations (I8, I9, I10) ----------

def assign_task(conn, case_id, title, actor, owner_role=None, owner_user_id=None, kind="general", package_rev_id=None, due_at=None):
    if not title or not title.strip():
        raise Invalid("title is required")
    with tx(conn):
        authorise(conn, case_id, actor, "assign_task")
        if package_rev_id is not None:
            ref = conn.execute("SELECT p.case_id FROM package_revs pr JOIN packages p ON p.id = pr.package_id WHERE pr.rev_id = ?",
                               (package_rev_id,)).fetchone()
            if ref is None or ref["case_id"] != case_id:
                raise NotFound("package revision on this case")  # evidence never crosses cases (I11)
        now = clock.now(conn)
        tid = new_id("task")
        conn.execute("INSERT INTO tasks(id, case_id, kind, title, owner_role, owner_user_id, assigned_by, package_rev_id, assigned_at, due_at, origin) "
                     "VALUES (?,?,?,?,?,?,?,?,?,?, 'user')", (tid, case_id, kind, title, owner_role, owner_user_id, actor, package_rev_id, now, due_at))
        audit.append(conn, now, actor, "task.create", case_id=case_id, object_ref=tid, detail={"kind": kind, "owner_role": owner_role})
        return {"task_id": tid}


def _task(conn, task_id):
    t = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    if t is None:
        raise NotFound("task")
    return t


def _may_act_on_task(conn, t, actor):
    roles = roles_of(conn, t["case_id"], actor)
    if not roles:
        raise NotAuthorised("not a participant on this case")
    if t["owner_user_id"]:
        if t["owner_user_id"] != actor:
            raise NotAuthorised("task is owned by another user")
    elif t["owner_role"] not in roles:
        raise NotAuthorised("task is addressed to another role")


def accept_task(conn, task_id, actor):
    with tx(conn):
        t = _task(conn, task_id)
        _may_act_on_task(conn, t, actor)
        if t["accepted_at"] or t["declined_at"] or t["completed_at"]:
            raise Conflict("task is not open for acceptance")
        now = clock.now(conn)
        conn.execute("UPDATE tasks SET accepted_at = ?, owner_user_id = ? WHERE id = ?", (now, actor, task_id))
        audit.append(conn, now, actor, "task.accept", case_id=t["case_id"], object_ref=task_id)
        return {"task_id": task_id, "accepted_at": now}


def decline_task(conn, task_id, actor):
    with tx(conn):
        t = _task(conn, task_id)
        _may_act_on_task(conn, t, actor)
        if t["completed_at"] or t["declined_at"]:
            raise Conflict("task is closed")
        now = clock.now(conn)
        conn.execute("UPDATE tasks SET declined_at = ? WHERE id = ?", (now, task_id))
        audit.append(conn, now, actor, "task.decline", case_id=t["case_id"], object_ref=task_id)
        return {"task_id": task_id, "declined_at": now, "with": t["assigned_by"]}


def complete_task(conn, task_id, actor):
    with tx(conn):
        t = _task(conn, task_id)
        _may_act_on_task(conn, t, actor)
        if not t["accepted_at"]:
            raise Conflict("task must be accepted before it is completed")
        if t["completed_at"]:
            return {"task_id": task_id, "completed_at": t["completed_at"], "replayed": True}
        now = clock.now(conn)
        conn.execute("UPDATE tasks SET completed_at = ? WHERE id = ?", (now, task_id))
        audit.append(conn, now, actor, "task.complete", case_id=t["case_id"], object_ref=task_id)
        return {"task_id": task_id, "completed_at": now}


def attest(conn, case_id, kind, actor, note=None):
    """I9: only an explicit attestation by the receiving clinician role."""
    if kind not in ("clinical_acceptance", "transfer_of_care"):
        raise Invalid("unknown attestation kind")
    with tx(conn):
        authorise(conn, case_id, actor, "attest")
        now = clock.now(conn)
        aid = new_id("att")
        conn.execute("INSERT INTO attestations(id, case_id, kind, by_user_id, at, note) VALUES (?,?,?,?,?,?)", (aid, case_id, kind, actor, now, note))
        audit.append(conn, now, actor, f"attest.{kind}", case_id=case_id, object_ref=aid)
        return {"attestation_id": aid, "kind": kind, "at": now}


# ---------- simulated time ----------

def tick(conn, actor="system", advance_minutes=None):
    """Advance the simulated clock, evaluate expiry (through affected) and overdue acknowledgements.
    Overdue creates an administrative follow up task for the coordinator role. Nothing is reassigned."""
    with tx(conn):
        if advance_minutes:
            clock.advance(conn, advance_minutes)
        now = clock.now(conn)
        audit.append(conn, now, actor, "clock.tick", detail={"now": now})
        blast = affected(conn, {"kind": "clock", "ref": now, "reason": "Input expired"}, actor, now)
        created = []
        rows = conn.execute(
            "SELECT d.*, pr.package_id, p.case_id, p.recipient_role FROM deliveries d JOIN package_revs pr ON pr.rev_id = d.package_rev_id "
            "JOIN packages p ON p.id = pr.package_id WHERE pr.state = 'released' AND d.acknowledged_at IS NULL AND d.available_at IS NOT NULL").fetchall()
        for d in rows:
            case = get_case(conn, d["case_id"])
            pol = load_policy(conn, case["policy_name"])
            due_min = pol["doc"].get("ack_due_minutes", {}).get(d["recipient_role"])
            if due_min is None:
                continue
            due_at = add_minutes(d["available_at"], due_min)
            if due_at > now:
                continue
            if conn.execute("SELECT 1 FROM tasks WHERE kind = 'ack_overdue_followup' AND package_rev_id = ?", (d["package_rev_id"],)).fetchone():
                continue
            rule = pol["doc"].get("rules", {}).get("ack_overdue", "ack_overdue_followup")
            follow_role = pol["doc"].get("followup_role", "coordinator")
            tid = new_id("task")
            conn.execute(
                "INSERT INTO tasks(id, case_id, kind, title, owner_role, owner_user_id, assigned_by, package_rev_id, assigned_at, due_at, origin) "
                "VALUES (?,?,?,?,?,NULL,?,?,?,NULL,?)",
                (tid, d["case_id"], "ack_overdue_followup",
                 f"Administrative follow up: {d['recipient_role']} acknowledgement overdue", follow_role,
                 f"policy:{pol['name']}:{pol['version']}", d["package_rev_id"], now, rule))
            audit.append(conn, now, f"policy:{pol['name']}:{pol['version']}", "task.create", case_id=d["case_id"], object_ref=tid,
                         detail={"kind": "ack_overdue_followup", "rule": rule, "package_rev": d["package_rev_id"]})
            created.append(tid)
        return {"now": now, "change_id": blast["change_id"], "affected": [a["package_id"] for a in blast["affected"]], "followup_tasks": created}


def record_usage(conn, case_id, model, input_tokens, output_tokens, cost_usd):
    with tx(conn):
        conn.execute("INSERT INTO usage(at, case_id, model, input_tokens, output_tokens, cost_usd) VALUES (?,?,?,?,?,?)",
                     (clock.now(conn), case_id, model, input_tokens, output_tokens, cost_usd))
