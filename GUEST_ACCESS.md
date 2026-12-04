# Guest access (invited visitors)

CONTINUUM can run a second, separate guest instance so invited people can try the prototype from their own browser. Each visitor gets a private sandbox with synthetic data that expires. The judging instance on port 8000 is never shared and is never opened by the guest instance.

NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY. Do not enter real patient information.

## Procedure on the Mac

1. Start the guest instance (leave this Terminal open):

   ```
   ./run_guest.sh
   ```

   It serves http://127.0.0.1:8001 on this Mac only. Sandboxes are stored under `data/guest/`.

2. Install cloudflared once if needed: `brew install cloudflared`.

3. In a second Terminal, open the protected tunnel for the people you invite:

   ```
   ./run_guest_tunnel.sh alice@example.com bob@example.com
   ```

   The script refuses to run without at least one email address and refuses any port other than 8001. It starts a Cloudflare Quick Tunnel with the allowed mail option: a visitor must use one of the listed addresses and receives a one time PIN by email. A whole domain can be allowed with the form `*@example.com` in quotes. The printed trycloudflare.com address changes on every start and stops working when the tunnel stops.

4. Record the address for the storytelling website:

   ```
   python scripts/set_guest_url.py https://the-printed-address.trycloudflare.com
   ```

   This writes `guest_site_config.json` (not tracked by Git) with the URL, the access method, the synthetic data notice and `primary_instance_public: false`.

5. To stop: press Control C in the tunnel Terminal, then in the guest Terminal, then run `python scripts/set_guest_url.py clear`.

## What guests can and cannot do

- Can: start a private sandbox (empty, or already staged at the demo starting point), sign in as any of its four simulated accounts, capture the synthetic summary, review, release, open and acknowledge, correct, view the blast radius, receipts and audit, use the demo controls for their own sandbox (reset, clock advance, recipients acknowledge), and ask CONTINUUM Intelligence in offline mode.
- Cannot: see or reach any other visitor's sandbox or the judging database, create cases, change participants, inject faults, list sandboxes or visitors, use live Claude, or use the streaming assistant route. There is no administrative route in guest mode.

## Limits

- Sandbox lifetime 45 minutes by default (`CONTINUUM_GUEST_TTL_MINUTES`, at most 120). Expired sandboxes are refused and their files removed when the instance starts and whenever a sandbox is created.
- At most 40 live sandboxes (`CONTINUUM_GUEST_MAX`); beyond that a new start is refused with a clear message.
- Requests: 240 per minute per sandbox, 600 per minute per address, 6 sandbox starts per address per 10 minutes, 30 starts per minute overall. The page polls every 2 seconds, well below these.
- Request body at most 64 KB, source text at most 6000 characters, at most 20 sources and 300 information revisions per sandbox.
- Every changing request needs a matching CSRF cookie and header, and a request from another site (Origin mismatch) is refused. Cookies are HttpOnly where possible, SameSite Strict, and Secure when the request arrived over HTTPS through the tunnel.
- Security headers on every response: a strict Content Security Policy, no framing, no referrer, no content sniffing, and no caching of API responses.
- The guest instance runs without an access log, so cookies, tokens and addresses are not written to the terminal.

## Turn it all off

Stop both processes. Nothing else runs. To remove all guest data, delete the `data/guest` folder while the guest instance is stopped. The judging instance and its database are unaffected.

## Verification results (5 December 2026, build workspace, Linux, Python 3.13)

- `python3 -m pytest -q tests`: 136 passed, 0 failed (121 earlier tests plus 15 in tests/test_guest.py).
- tests/test_guest.py covers: two visitors cannot read each other's case, packages, receipts, audit, tasks, blocks or sources by id or listing; a session token from one sandbox is refused in another; 12 simultaneous visitors each start a sandbox and run all seven staged demo beats with distinct files and cases and a consistent registry; one visitor's reset leaves another sandbox byte identical, and a judging database outside the guest directory keeps the same SHA-256 through starts, resets and ends; no sandbox, a forged token, malformed tokens with path characters, an expired sandbox and an ended sandbox all get 401; missing or mismatched CSRF and a foreign Origin get 403; rate limits return 429 with Retry-After; the sandbox cap returns 503; disabled routes return 404; input bounds return 422 or 429; security headers and cookie flags; live AI stays off with a key and the primary switch set; the staged start matches the demo staging; startup refuses a guest directory that overlaps the judging database; the primary instance reports guest mode off, keeps streaming and does not require the CSRF header.
- Manual start of the guest server in the build workspace (uvicorn on 127.0.0.1:8001 with a temporary guest directory, stopped in the same command): the status route answered with the security headers and the CSRF cookie, `/api/cases` without a sandbox answered 401, no judging database file was created, and the log held no request lines.
- `./run_guest_tunnel.sh` with a port other than 8001 refused as intended. cloudflared is not installed in the build workspace, so the script stopped at its installation check before the email check, and the tunnel itself was not run; the Mac rehearsal is the first real tunnel test.
