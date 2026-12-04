"""Live AI readiness check without spending.

Run from the project root: python scripts/check_live_ai.py
If ANTHROPIC_API_KEY is absent it says so and exits. Otherwise it makes one GET request to the
Anthropic models list endpoint (no generation request, so no paid request) with a 10 second
timeout and reports whether CONTINUUM_MODEL is listed, or, when it is unset, which model the
application would choose (first listed id containing haiku, else sonnet). The key is never printed.
Live extraction stays off until CONTINUUM_ALLOW_LIVE_AI=1 is also set.
"""
import os
import sys

import httpx

URL = "https://api.anthropic.com/v1/models"
FOOTER = ("No paid request was made: only the models list endpoint was called. "
          "Live extraction stays off until CONTINUUM_ALLOW_LIVE_AI=1 is also set.")


def check(env=None, transport=None):
    env = os.environ if env is None else env
    model = env.get("CONTINUUM_MODEL", "").strip() or None
    key = env.get("ANTHROPIC_API_KEY", "")
    if not key:
        return {"status": "no_key", "model": model, "lines": ["ANTHROPIC_API_KEY is not set. Nothing was sent.",
                "Live extraction stays off until ANTHROPIC_API_KEY and CONTINUUM_ALLOW_LIVE_AI=1 are both set."]}
    ids, nxt, pages = [], None, 0
    try:
        with httpx.Client(timeout=10.0, transport=transport) as client:
            while pages < 5:
                params = {"limit": 100}
                if nxt:
                    params["after_id"] = nxt
                r = client.get(URL, headers={"x-api-key": key, "anthropic-version": "2023-06-01"}, params=params)
                pages += 1
                if r.status_code != 200:
                    return {"status": "http_error", "model": model, "lines": [f"Models list returned HTTP {r.status_code}.", FOOTER]}
                data = r.json()
                ids += [m.get("id") for m in data.get("data", [])]
                if not data.get("has_more"):
                    break
                nxt = data.get("last_id")
    except httpx.HTTPError as e:
        return {"status": "unreachable", "model": model, "lines": [f"Could not reach the models list: {type(e).__name__}.", FOOTER]}
    allowed = env.get("CONTINUUM_ALLOW_LIVE_AI") == "1"
    if model:
        listed = model in ids
        line = f"CONTINUUM_MODEL {model} is {'listed' if listed else 'NOT listed'}." + ("" if listed else " Live mode will stay off.")
    else:
        model = next((m for needle in ("haiku", "sonnet") for m in ids if needle in m), None)
        listed = model is not None
        line = (f"CONTINUUM_MODEL is not set. The application would choose {model} (first listed haiku, else sonnet)." if model
                else "CONTINUUM_MODEL is not set and no haiku or sonnet model is listed. Live mode will stay off.")
    return {"status": "ok", "model": model, "listed": listed, "models_seen": len(ids), "lines": [
        f"Key accepted by the models list endpoint. {len(ids)} models listed.", line,
        f"CONTINUUM_ALLOW_LIVE_AI is {'set to 1' if allowed else 'not set'}.", FOOTER]}


if __name__ == "__main__":
    res = check()
    print("\n".join(res["lines"]))
    sys.exit(0)
