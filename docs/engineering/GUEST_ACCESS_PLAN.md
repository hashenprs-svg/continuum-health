# CONTINUUM: ISOLATED GUEST ACCESS PLAN

Issued 03:40 Melbourne time, Saturday 5 December 2026, from the founder's guest access directive. Backend work belongs to the INTELLIGENCE workstream (branch r3-intelligence). The same ownership rules as RELEASE_3_PLAN.md apply. The primary judging instance on 127.0.0.1:8000 and the offline fallback must be unaffected: with guest mode off, every existing behaviour and test stays the same.

## Shape

- A second process, started by `./run_guest.sh`, on 127.0.0.1:8001 with `CONTINUUM_GUEST=1`. It binds to localhost only. Outside access is only through a Cloudflare Tunnel that the founder starts himself.
- One SQLite database file per visitor sandbox under `CONTINUUM_GUEST_DIR` (default `data/guest/`), created from the synthetic seed. A small registry database `data/guest/registry.db` maps sandbox tokens to files. This gives each visitor a private clock, reset, case, sessions and audit with no core change.
- The guest process must never open the judging database. On startup it refuses to run if the guest directory contains, equals or is a parent or child of the resolved `CONTINUUM_DB` path, and it ignores `CONTINUUM_DB` for request handling.

## Sandbox lifecycle

- `GET /api/guest/status` (no sandbox needed): `{"guest_mode": true, "has_sandbox": bool, "expires_at": "...", "minutes_left": n, "limits": {...}, "notice": "Synthetic data only. Do not enter real patient information. Simulated clinical roles."}`. With guest mode off it returns `{"guest_mode": false}`. It also issues the CSRF cookie.
- `POST /api/guest/start` body `{"staged": bool}` creates a sandbox, sets cookie `continuum_guest` (random 32 byte token, HttpOnly, SameSite=Strict, Secure when the request arrived over HTTPS according to `X-Forwarded-Proto` or when `CONTINUUM_GUEST_SECURE=1`), and returns the status object. `staged: true` additionally brings the sandbox case to the staged demo state through the real core operations (same end state as scripts/demo_stage.py staging), if this can be done cleanly; otherwise omit the option and say so.
- `POST /api/guest/end` deletes the caller's sandbox.
- Every other `/api` route in guest mode needs a valid, unexpired sandbox cookie, otherwise 401 with `{error: "guest_sandbox_required"}`. The database connection for the request is the sandbox file found through the registry. The file path is taken from the registry row, never built from the cookie value. Tokens must match a strict hex pattern before lookup.
- Lifetime: `CONTINUUM_GUEST_TTL_MINUTES` default 45, hard maximum 120. Expired sandboxes are refused and their files removed by a sweep on start and on each sandbox creation. Maximum live sandboxes `CONTINUUM_GUEST_MAX` default 40: beyond that, start returns 503 with a clear message.
- Inside a sandbox the normal demo login works, limited to that sandbox's own four simulated accounts. Account names carry "simulated" in their label (they already say demo). The in-sandbox session cookie also gets the Secure rule above and expires with the sandbox.

## Controls in guest mode

- `POST /api/demo/reset` resets only the caller's sandbox (recreate its file from seed). It cannot name another target.
- `POST /api/demo/clock/advance` and `POST /api/demo/recipients-ack` work inside the caller's sandbox only.
- `POST /api/demo/faults`, `POST /api/cases` (creating cases) and `POST /api/cases/{id}/participants` return 404 or 403 in guest mode. No route lists sandboxes or visitors. No administrative route exists in guest mode.
- Input bounds: request body at most 64 KB, source text at most 6000 characters, at most 20 sources and 300 block revisions per sandbox, otherwise 422 or 429 with a clear message.
- CSRF: double submit. Cookie `continuum_csrf` (not HttpOnly, SameSite=Strict) and header `X-CSRF-Token` must match on every non GET `/api` request in guest mode, otherwise 403 `{error: "csrf"}`. In both modes, when an `Origin` header is present on a non GET request it must match the request host (taking `X-Forwarded-Host` into account only in guest mode), otherwise 403. The primary instance does not require the CSRF header, so existing scripts keep working, but it accepts it.
- Rate limits, in memory, per sandbox token and per client address (`CF-Connecting-IP` when present in guest mode, else the socket address): default 240 requests per minute per sandbox, 600 per minute per address, 6 sandbox starts per address per 10 minutes, 30 starts per minute overall. Excess returns 429 with `Retry-After`. Note the page polls every 2 seconds, so keep normal use far below the limit.
- Response headers in guest mode: `Content-Security-Policy: default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`, `Cache-Control: no-store` on `/api`.
- Live Claude is off for guests. The guest process ignores `ANTHROPIC_API_KEY` unless `CONTINUUM_GUEST_ALLOW_LIVE_AI=1` is also set, and then spending is bounded by a registry wide ledger (all sandboxes together): `CONTINUUM_GUEST_AI_BUDGET_USD` default 0.25, hard maximum 0.50, plus at most 5 live requests per sandbox. If the registry wide ledger cannot be completed safely in time, keep live AI impossible in guest mode and state that in your notes. Either way the status object must show the true mode, and the intelligence status gains `"streaming": false` in guest mode (Cloudflare Quick Tunnels do not carry Server-Sent Events, per Cloudflare's documentation); with guest mode off it is `true`. The stream route returns 404 in guest mode.
- Logs: no cookies, tokens, addresses or clinical text.

## Founder procedure files

- `run_guest.sh`: same interpreter search as run.sh, sets the guest environment, port 8001, never reads the Keychain unless `CONTINUUM_GUEST_ALLOW_LIVE_AI=1`, prints the local URL and the reminder that port 8000 must never be tunnelled.
- `run_guest_tunnel.sh EMAILS`: checks `cloudflared` is installed (else prints `brew install cloudflared`), refuses to run without at least one allowed email address, refuses any port other than 8001, and starts a protected Quick Tunnel to http://127.0.0.1:8001 with the allowed mail option (documented by Cloudflare, October 2026: visitors receive a one time PIN by email). It prints that the URL changes on every start and stops when the process stops.
- `scripts/set_guest_url.py URL`: validates an https URL and writes `guest_site_config.json` at the repository root (ignored by Git) with `{"application": "CONTINUUM Transfer", "guest_url": "...", "updated_at": "...", "access": "Email one time PIN through Cloudflare, invited addresses only", "notice": "Non-clinical prototype. Synthetic data only. Each visitor gets a private sandbox that expires.", "primary_instance_public": false}` for the separate storytelling website to read. With `clear` it writes `guest_url: null`.
- `GUEST_ACCESS.md`: the short reproducible procedure (start, tunnel, set URL, stop, what guests can and cannot do, limits, how to turn it all off) and the verification results.

## Tests (new file tests/test_guest.py, all in process)

Cross sandbox isolation (two visitors: neither can read the other's case, packages, receipts, audit or tasks, by id or by listing); simultaneous visitors (at least 12 threads each starting a sandbox and running the staged demo flow concurrently, all succeed, no cross talk, registry consistent); reset isolation (one visitor's reset leaves another sandbox byte identical, and a judging database file placed outside the guest directory keeps the same SHA-256 through guest starts, resets and ends); unauthorised access (no sandbox, forged token, malformed token with path characters, expired sandbox, ended sandbox); CSRF (missing, mismatched) and Origin mismatch; rate limits (429 with Retry-After); sandbox cap; disabled routes; input bounds; security headers; live AI off for guests even with a key and the primary switch set; guest AI ledger cap if implemented; startup refusal when the guest directory overlaps the judging database path; primary mode unchanged (guest routes report guest_mode false, existing suite passes).

## When done

Commit on r3-intelligence with messages starting `R3 guest:`. Add a "Guest access" section to R3_INTELLIGENCE_NOTES.md. Report commit, exact test counts, what was cut, and exact verification results.
