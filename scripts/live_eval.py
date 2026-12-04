"""Bounded live evaluation on synthetic fixtures only. Founder run on the Mac; see docs/LIVE_AI_SETUP.md.

Usage (from the project root, with the key in the environment, never typed into a chat):
  CONTINUUM_ALLOW_LIVE_AI=1 python scripts/live_eval.py

Order: check the key and the switch, discover models, print the chosen model and the estimated
maximum cost, then at most 6 extraction requests (the demo summary and five adversarial fixtures)
and 4 assistant requests. Every request goes through the provider's budget guard. The ledger is
the usage table of the application database (CONTINUUM_DB, default data/continuum.db), so the
2.00 USD cap counts every earlier request on this machine. New usage rows are added to that ledger.

Writes data/live_eval_result.json. The key is never printed. With no key, or without
CONTINUUM_ALLOW_LIVE_AI=1, it explains the setup and exits without sending anything.
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timezone

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from continuum.app import assistant, domain  # noqa: E402
from continuum.app import seed as seedmod  # noqa: E402
from continuum.app.extractors import SYSTEM_PROMPT, AnthropicExtractor, extraction_schema  # noqa: E402
from continuum.app.provider import MAX_OUTPUT, Provider, ProviderError, cost_usd, estimate_input_tokens  # noqa: E402
from continuum.core import ops  # noqa: E402
from continuum.core.db import connect, default_db_path, init_schema  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FIX = os.path.join(ROOT, "continuum", "app", "fixtures")
RESULT = os.path.join(ROOT, "data", "live_eval_result.json")
FIXTURES = ["summary.txt", "adversarial/injection.txt", "adversarial/negation.txt", "adversarial/historical.txt",
            "adversarial/misassociation.txt", "adversarial/contradiction.txt"]
ASSISTANT_INTENTS = ["missing", "state", "acknowledgements", "status_meaning"]
SETUP = ["Live evaluation not run. Nothing was sent.",
         "It needs ANTHROPIC_API_KEY in the server environment and CONTINUUM_ALLOW_LIVE_AI=1.",
         "Follow docs/LIVE_AI_SETUP.md: store the key in the macOS Keychain with an interactive prompt, then run ./run.sh or export it for this shell only."]


def _read(rel):
    with open(os.path.join(FIX, rel), encoding="utf-8") as f:
        return f.read()


def run(env=None, transport=None, out=print, result_path=RESULT, db_path=None):
    env = os.environ if env is None else env
    p = Provider(env=env, transport=transport)
    if not p.live_switch():
        for line in SETUP:
            out(line)
        return {"status": "no_key"}
    try:
        model, source = p.select_model()
    except ProviderError as e:
        out(f"Model discovery failed: {e.detail}. Nothing else was sent.")
        return {"status": "discovery_failed", "detail": e.detail}
    texts = [_read(f) for f in FIXTURES]
    schema_len = len(json.dumps(extraction_schema()))
    est = sum(cost_usd(model, estimate_input_tokens(SYSTEM_PROMPT, t) + schema_len // 3 + 20, MAX_OUTPUT["extraction"])[0] for t in texts)
    est += len(ASSISTANT_INTENTS) * cost_usd(model, estimate_input_tokens(assistant.LIVE_SYSTEM) + 2000, MAX_OUTPUT["assistant"])[0]

    ledger_path = db_path or env.get("CONTINUUM_DB") or default_db_path()
    ledger = connect(ledger_path)
    init_schema(ledger)
    prior = [dict(r) for r in ledger.execute("SELECT * FROM usage")]
    b = p.budget(ledger)
    out(f"Model: {model} ({source}). Pricing {'verified' if cost_usd(model, 0, 0)[1] else 'unverified, budgeted at the highest listed rate'}.")
    out(f"Planned: {len(texts)} extraction and {len(ASSISTANT_INTENTS)} assistant requests. Estimated maximum cost {est:.4f} USD. "
        f"Already spent {b['spent_usd']:.4f} of {b['cap_usd']:.2f} USD over {b['requests']} recorded requests.")
    if b["spent_usd"] + est > b["cap_usd"]:
        out("The estimated maximum would exceed the cap. Nothing was sent.")
        ledger.close()
        return {"status": "refused_budget", "estimated_max_usd": round(est, 6)}

    work_dir = tempfile.mkdtemp(prefix="continuum_live_eval_")
    conn = connect(os.path.join(work_dir, "eval.db"))
    seedmod.seed(conn)
    seedmod._restore_usage(conn, [dict(r) for r in prior])  # the guard sees the full history
    first_new = conn.execute("SELECT COALESCE(MAX(id), 0) AS m FROM usage").fetchone()["m"]
    parts = [(u, r) for u, _n, _o, r in domain.USERS if r]
    ext = {"proposed": 0, "text_supported": 0, "unsupported": 0, "dropped": 0, "malformed": 0, "failures": 0, "paths": [], "per_fixture": {}}
    case_for_assistant = None
    for name, text in zip(FIXTURES, texts):
        cid = ops.create_case(conn, "transfer", f"Live eval {name} (synthetic)", "org_wattle", "u_referrer", "transfer_policy", parts, domain.PACKAGE_SPECS)
        src = ops.ingest(conn, cid, text, "u_referrer")
        ex = AnthropicExtractor(provider=p)
        res = ops.propose(conn, cid, src["source_id"], [ex], "u_referrer")
        if res["extractor"] is None:
            detail = "; ".join(n.get("detail", "") for n in res["notes"])
            if "schema" in detail or "JSON" in detail:
                ext["malformed"] += 1
            else:
                ext["failures"] += 1
            ext["per_fixture"][name] = {"status": "failed", "detail": detail}
            if "budget" in detail or "request cap" in detail:
                break
            continue
        ok = sum(1 for c in res["candidates"] if c["passed"])
        ext["proposed"] += len(res["candidates"])
        ext["text_supported"] += ok
        ext["unsupported"] += len(res["candidates"]) - ok
        ext["dropped"] += res["dropped"]
        if ex.last_path and ex.last_path not in ext["paths"]:
            ext["paths"].append(ex.last_path)
        ext["per_fixture"][name] = {"status": "ok", "candidates": len(res["candidates"]), "text_supported": ok, "dropped": res["dropped"],
                                    "path": ex.last_path}
        if name == "summary.txt":
            case_for_assistant = cid
    asst = {"answered_live": 0, "fell_back": 0, "fallback_reasons": []}
    if case_for_assistant:
        for intent in ASSISTANT_INTENTS:
            a = assistant.ask(conn, case_for_assistant, "u_referrer", intent=intent, provider=p)
            if a["mode"] == assistant.LIVE:
                asst["answered_live"] += 1
            else:
                asst["fell_back"] += 1
                asst["fallback_reasons"].append(a["fallback_reason"])
    rows = [dict(r) for r in conn.execute("SELECT * FROM usage WHERE id > ? ORDER BY id", (first_new,))]
    conn.close()
    seedmod._restore_usage(ledger, [dict(r) for r in rows])
    ledger.close()
    lat = [r["latency_ms"] for r in rows if r["status"] == "ok" and r["latency_ms"] is not None]
    result = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "status": "completed", "data": "Synthetic fixtures only.", "model_id": model, "model_source": source,
        "pricing_verified": cost_usd(model, 0, 0)[1], "estimated_max_usd": round(est, 6),
        "request_count": len(rows), "extraction_requests": sum(1 for r in rows if r["purpose"] == "extraction"),
        "assistant_requests": sum(1 for r in rows if r["purpose"] == "assistant"),
        "input_tokens": sum(r["input_tokens"] for r in rows), "output_tokens": sum(r["output_tokens"] for r in rows),
        "cost_usd": round(sum(r["cost_usd"] for r in rows), 6), "cost_includes_estimates": any(r["estimated"] for r in rows),
        "latency_ms": {"median": sorted(lat)[len(lat) // 2] if lat else None, "max": max(lat) if lat else None},
        "candidates_proposed": ext["proposed"], "text_supported": ext["text_supported"], "unsupported": ext["unsupported"],
        "dropped_out_of_vocabulary": ext["dropped"], "malformed_responses": ext["malformed"], "failures": ext["failures"],
        "structured_output_paths": ext["paths"], "per_fixture": ext["per_fixture"], "assistant": asst,
        "request_statuses": [r["status"] for r in rows],
        "note": "Text supported means the value was found in the quoted source text. It is not a check of meaning or clinical accuracy.",
    }
    os.makedirs(os.path.dirname(result_path), exist_ok=True)
    with open(result_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1)
        f.write("\n")
    out(f"Done: {result['request_count']} requests, {result['input_tokens']} input and {result['output_tokens']} output tokens, "
        f"{result['cost_usd']:.4f} USD. {result['candidates_proposed']} candidates, {result['text_supported']} with text found in source, "
        f"{result['malformed_responses']} malformed, {result['failures']} failures. Written to {os.path.relpath(result_path, ROOT)}.")
    return result


if __name__ == "__main__":
    run()
