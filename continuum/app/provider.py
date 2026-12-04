"""Shared Anthropic HTTP client for CONTINUUM Intelligence (directive sections 5, 6 and 11).

One place for: the live switch, model discovery and selection, pricing, the budget guard,
timeouts and retries, and the usage ledger. Extraction and the assistant both call it.

Key handling: the key is read from the server environment only. It is never printed, logged,
stored, returned or put in an error message. Live use needs ANTHROPIC_API_KEY and
CONTINUUM_ALLOW_LIVE_AI=1.

Budget guard, enforced before every request (including retries):
  aggregate cap CONTINUUM_AI_BUDGET_USD (default 2.00, clamped to at most 2.00 in release 3),
  request cap CONTINUUM_AI_REQUEST_CAP (default 60, aggregate over the usage table),
  conservative pre estimate: ceil(characters / 3) input tokens plus the full max output tokens.
The ledger is the usage table, so the cap holds across restarts and demo resets.
"""
import json
import math
import os
import time
from datetime import datetime, timezone

import httpx

from continuum.core.db import tx
from continuum.core.errors import Unavailable

API = "https://api.anthropic.com"
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PRICING_PATH = os.path.join(ROOT, "data", "pricing.json")

MAX_BUDGET_USD = 2.0
DEFAULT_REQUEST_CAP = 60
MAX_INPUT_CHARS = 60000
TIMEOUT_S = 20.0
MAX_OUTPUT = {"extraction": 2000, "assistant": 500}

# Process lifetime cache of model discovery, keyed by a non reversible marker of the key so a
# changed key rediscovers. The key itself is never kept here.
_DISCOVERY = {}
_FAILURE_TTL_S = 60.0
_STATE = {"last_error": None}


def last_error():
    return _STATE["last_error"]


def note_error(detail):
    _STATE["last_error"] = detail


def reset_discovery_cache():
    _DISCOVERY.clear()


class ProviderError(Unavailable):
    """A provider failure. detail is short and never contains the key."""

    def __init__(self, detail, kind="unavailable"):
        super().__init__(detail)
        self.kind = kind


class BudgetRefused(ProviderError):
    def __init__(self, detail):
        super().__init__(detail, kind="budget")


def _now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_pricing(path=None):
    try:
        with open(path or PRICING_PATH, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"models": [], "source": None, "retrieved": None}


def price_for(model, pricing=None):
    """Return (input_per_mtok, output_per_mtok, verified). Unknown models use the highest listed rate."""
    pricing = pricing or load_pricing()
    rows = pricing.get("models", [])
    for r in rows:
        if model and r.get("match") and r["match"] in model:
            return float(r["input"]), float(r["output"]), True
    hi_in = max([float(r["input"]) for r in rows] or [15.0])
    hi_out = max([float(r["output"]) for r in rows] or [75.0])
    return hi_in, hi_out, False


def estimate_input_tokens(*texts):
    return math.ceil(sum(len(t or "") for t in texts) / 3)


def cost_usd(model, input_tokens, output_tokens, pricing=None):
    pin, pout, verified = price_for(model, pricing)
    return input_tokens / 1e6 * pin + output_tokens / 1e6 * pout, verified


class Provider:
    def __init__(self, env=None, transport=None, model=None, pricing=None):
        self.env = os.environ if env is None else env
        self.transport = transport
        self._forced_model = model
        self.pricing = pricing or load_pricing()
        self.last_error = None

    # ---------- configuration ----------

    @property
    def _key(self):
        return self.env.get("ANTHROPIC_API_KEY", "")

    def live_switch(self):
        """True only when a key is present and live use is explicitly allowed."""
        return bool(self._key) and self.env.get("CONTINUUM_ALLOW_LIVE_AI") == "1"

    def _headers(self):
        return {"x-api-key": self._key, "anthropic-version": self.env.get("CONTINUUM_ANTHROPIC_VERSION", "2023-06-01"),
                "content-type": "application/json"}

    def cap_usd(self):
        try:
            v = float(self.env.get("CONTINUUM_AI_BUDGET_USD", MAX_BUDGET_USD))
        except ValueError:
            v = MAX_BUDGET_USD
        return max(0.0, min(v, MAX_BUDGET_USD))

    def request_cap(self):
        try:
            return max(0, int(self.env.get("CONTINUUM_AI_REQUEST_CAP", DEFAULT_REQUEST_CAP)))
        except ValueError:
            return DEFAULT_REQUEST_CAP

    # ---------- model discovery ----------

    def _cache_key(self):
        import hashlib
        return (hashlib.sha256(self._key.encode()).hexdigest()[:12], id(self.transport) if self.transport else None)

    def discover(self):
        """List model ids available to this key (GET /v1/models, newest first). Cached per process."""
        ck = self._cache_key()
        hit = _DISCOVERY.get(ck)
        if hit and hit.get("transport") is not self.transport:
            hit = None  # an id was reused by a different transport object (tests only)
        if hit and (hit["ok"] or time.monotonic() - hit["at"] < _FAILURE_TTL_S):
            if not hit["ok"]:
                raise ProviderError(hit["error"])
            return hit["ids"]
        ids, after, pages = [], None, 0
        try:
            with httpx.Client(timeout=10.0, transport=self.transport) as client:
                while pages < 5:
                    params = {"limit": 100}
                    if after:
                        params["after_id"] = after
                    r = client.get(API + "/v1/models", headers=self._headers(), params=params)
                    pages += 1
                    if r.status_code != 200:
                        raise ProviderError(f"models list returned HTTP {r.status_code}")
                    data = r.json()
                    ids += [m.get("id") for m in data.get("data", []) if isinstance(m, dict) and m.get("id")]
                    if not data.get("has_more"):
                        break
                    after = data.get("last_id")
        except ProviderError as e:
            _DISCOVERY[ck] = {"ok": False, "error": e.detail, "at": time.monotonic(), "transport": self.transport}
            raise
        except (httpx.HTTPError, ValueError) as e:
            msg = f"models list unreachable: {type(e).__name__}"
            _DISCOVERY[ck] = {"ok": False, "error": msg, "at": time.monotonic(), "transport": self.transport}
            raise ProviderError(msg)
        _DISCOVERY[ck] = {"ok": True, "ids": ids, "at": time.monotonic(), "transport": self.transport}
        return ids

    def select_model(self):
        """Return (model_id, source). source is configured, discovered or forced (tests only).
        Never assumes an identifier: a configured id must be in the discovered list."""
        if self._forced_model:
            return self._forced_model, "configured"
        ids = self.discover()
        configured = self.env.get("CONTINUUM_MODEL", "").strip()
        if configured:
            if configured not in ids:
                raise ProviderError(f"configured model {configured} is not in the models list for this key", kind="model")
            return configured, "configured"
        for needle in ("haiku", "sonnet"):
            for mid in ids:
                if needle in mid:
                    return mid, "discovered"
        raise ProviderError("no haiku or sonnet model is listed for this key", kind="model")

    # ---------- budget ----------

    def budget(self, conn):
        r = conn.execute("SELECT COUNT(*) AS n, COALESCE(SUM(cost_usd), 0) AS c FROM usage").fetchone()
        return {"cap_usd": self.cap_usd(), "spent_usd": round(float(r["c"]), 6), "requests": int(r["n"]),
                "request_cap": self.request_cap()}

    def guard(self, conn, model, est_input_tokens, max_output):
        b = self.budget(conn)
        if b["requests"] >= b["request_cap"]:
            raise BudgetRefused(f"request cap reached ({b['requests']} of {b['request_cap']})")
        est, _ = cost_usd(model, est_input_tokens, max_output, self.pricing)
        if b["spent_usd"] + est > b["cap_usd"]:
            raise BudgetRefused(f"budget cap would be exceeded (spent {b['spent_usd']:.4f} of {b['cap_usd']:.2f} USD, "
                                f"next request estimated at up to {est:.4f} USD)")
        return est

    def record(self, conn, case_id, model, purpose, input_tokens, output_tokens, cost, latency_ms, status, estimated, path=None):
        with tx(conn):
            conn.execute("INSERT INTO usage(at, case_id, model, input_tokens, output_tokens, cost_usd, purpose, latency_ms, status, estimated, output_path) "
                         "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                         (_now_iso(), case_id, model, int(input_tokens), int(output_tokens), float(cost), purpose, int(latency_ms), status,
                          1 if estimated else 0, path))

    # ---------- requests ----------

    def _ready(self, conn, purpose, system, user_text):
        if not self.live_switch() and self.transport is None:
            raise ProviderError("live AI is disabled", kind="disabled")
        if conn is None:
            raise ProviderError("no usage ledger available, request refused", kind="budget")
        if len(system) + len(user_text) > MAX_INPUT_CHARS:
            raise ProviderError("input is larger than the per request cap", kind="input")
        model, _src = self.select_model()
        return model, MAX_OUTPUT[purpose]

    def messages(self, conn, purpose, system, user_text, schema=None, case_id=None):
        """One bounded Messages request. Returns {text, model, usage, cost_usd, pricing_verified, path, latency_ms}.
        With schema: structured output via output_config; on HTTP 400 retries once without it (plain JSON
        instruction) and records the path. Raises ProviderError (subclass of Unavailable) on failure."""
        try:
            res = self._messages(conn, purpose, system, user_text, schema, case_id)
        except ProviderError as e:
            note_error(e.detail)
            raise
        note_error(None)
        return res

    def _messages(self, conn, purpose, system, user_text, schema, case_id):
        model, max_out = self._ready(conn, purpose, system, user_text)
        path = "structured" if schema is not None else "plain"
        retried = fell_back = False
        while True:
            sys_txt = system if path != "plain_json_fallback" else system + " Respond with the JSON object only, no other text."
            body = {"model": model, "max_tokens": max_out, "system": sys_txt, "messages": [{"role": "user", "content": user_text}]}
            if path == "structured":
                body["output_config"] = {"format": {"type": "json_schema", "schema": schema}}
            est_in = estimate_input_tokens(sys_txt, user_text, json.dumps(schema) if path == "structured" else "")
            est = self.guard(conn, model, est_in, max_out)
            t0 = time.monotonic()
            try:
                with httpx.Client(timeout=TIMEOUT_S, transport=self.transport) as client:
                    r = client.post(API + "/v1/messages", json=body, headers=self._headers())
            except httpx.TimeoutException:
                # Possibly billed: record the conservative estimate as spent.
                self.record(conn, case_id, model, purpose, est_in, max_out, est, (time.monotonic() - t0) * 1000, "timeout", True, path)
                if not retried:
                    retried = True
                    continue
                raise ProviderError("provider timed out", kind="timeout")
            except httpx.HTTPError as e:
                self.record(conn, case_id, model, purpose, 0, 0, 0.0, (time.monotonic() - t0) * 1000, "unreachable", False, path)
                if not retried:
                    retried = True
                    continue
                raise ProviderError(f"provider unreachable: {type(e).__name__}")
            ms = (time.monotonic() - t0) * 1000
            if r.status_code != 200:
                self.record(conn, case_id, model, purpose, 0, 0, 0.0, ms, f"http_{r.status_code}", False, path)
                if r.status_code == 400 and path == "structured" and not fell_back:
                    path, fell_back = "plain_json_fallback", True
                    continue
                if r.status_code >= 500 and not retried:
                    retried = True
                    continue
                raise ProviderError(f"provider returned HTTP {r.status_code}", kind="http")
            try:
                data = r.json()
            except ValueError:
                self.record(conn, case_id, model, purpose, est_in, max_out, est, ms, "bad_body", True, path)
                raise ProviderError("provider reply was not JSON", kind="malformed")
            u = data.get("usage") or {}
            it, ot = int(u.get("input_tokens", 0) or 0), int(u.get("output_tokens", 0) or 0)
            c, verified = cost_usd(model, it, ot, self.pricing)
            self.record(conn, case_id, model, purpose, it, ot, c, ms, "ok", not verified, path)
            text = "".join(b.get("text", "") for b in data.get("content", []) if isinstance(b, dict) and b.get("type") == "text")
            return {"text": text, "model": model, "usage": {"input_tokens": it, "output_tokens": ot, "cost_usd": round(c, 6)},
                    "pricing_verified": verified, "path": path, "latency_ms": round(ms), "stop_reason": data.get("stop_reason")}

    def stream(self, conn, purpose, system, user_text, case_id=None):
        """Streaming Messages request. Yields ("delta", text) events then ("done", usage dict).
        Raises ProviderError before the first delta on failure. No retry once streaming has started."""
        model, max_out = self._ready(conn, purpose, system, user_text)
        body = {"model": model, "max_tokens": max_out, "system": system, "stream": True, "messages": [{"role": "user", "content": user_text}]}
        est_in = estimate_input_tokens(system, user_text)
        est = self.guard(conn, model, est_in, max_out)
        t0 = time.monotonic()
        it = ot = 0
        self._last_stream_usage = None
        status = "ok"
        try:
            with httpx.Client(timeout=TIMEOUT_S, transport=self.transport) as client:
                with client.stream("POST", API + "/v1/messages", json=body, headers=self._headers()) as r:
                    if r.status_code != 200:
                        status = f"http_{r.status_code}"
                        raise ProviderError(f"provider returned HTTP {r.status_code}", kind="http")
                    event = None
                    for line in r.iter_lines():
                        if line.startswith("event:"):
                            event = line[6:].strip()
                            continue
                        if not line.startswith("data:"):
                            continue
                        try:
                            d = json.loads(line[5:].strip())
                        except ValueError:
                            continue
                        kind = d.get("type") or event
                        if kind == "message_start":
                            it = int(((d.get("message") or {}).get("usage") or {}).get("input_tokens", 0) or 0)
                        elif kind == "content_block_delta" and (d.get("delta") or {}).get("type") == "text_delta":
                            yield ("delta", d["delta"].get("text", ""))
                        elif kind == "message_delta":
                            ot = int((d.get("usage") or {}).get("output_tokens", ot) or ot)
                        elif kind == "error":
                            status = "stream_error"
                            raise ProviderError("provider reported an error during streaming", kind="http")
        except httpx.TimeoutException:
            status = "timeout"
            raise ProviderError("provider timed out", kind="timeout")
        except httpx.HTTPError as e:
            status = "unreachable"
            raise ProviderError(f"provider unreachable: {type(e).__name__}")
        finally:
            ms = (time.monotonic() - t0) * 1000
            if status == "ok":
                c, verified = cost_usd(model, it, ot, self.pricing)
                self.record(conn, case_id, model, purpose, it, ot, c, ms, "ok", not verified, "stream")
                self._last_stream_usage = {"input_tokens": it, "output_tokens": ot, "cost_usd": round(c, 6)}
            elif status == "timeout" or status == "stream_error":
                self.record(conn, case_id, model, purpose, est_in, max_out, est, ms, status, True, "stream")
            else:
                self.record(conn, case_id, model, purpose, 0, 0, 0.0, ms, status, False, "stream")
        yield ("done", self._last_stream_usage)

    # ---------- status ----------

    def status(self, conn):
        """Intelligence status for GET /api/intelligence/status. Never makes a paid request;
        may call the free models list once per process (cached)."""
        b = self.budget(conn)
        out = {"live_enabled": self.live_switch(), "model": None, "model_source": None,
               "budget": dict(b, pricing_verified=False), "last_error": None}
        usable = False
        if out["live_enabled"]:
            try:
                model, src = self.select_model()
                out["model"], out["model_source"] = model, src
                out["budget"]["pricing_verified"] = price_for(model, self.pricing)[2]
                self.guard(conn, model, 1000, MAX_OUTPUT["assistant"])
                usable = True
            except ProviderError as e:
                out["last_error"] = e.detail
            if out["last_error"] is None:
                out["last_error"] = last_error()
        if usable:
            out["extraction_mode"], out["assistant_mode"] = "Live Claude extraction", "Live Claude assistance"
        elif out["live_enabled"]:
            out["extraction_mode"], out["assistant_mode"] = "Provider unavailable", "Provider unavailable"
        else:
            out["extraction_mode"], out["assistant_mode"] = "Recorded extraction", "Offline workflow assistance"
        out["extraction_fallback"] = ("Recorded extraction where a recording exists for the source text, "
                                      "otherwise Deterministic extraction")
        out["usable"] = usable
        return out
