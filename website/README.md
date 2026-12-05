# CONTINUUM storytelling website

The live static storytelling site from 5 December 2026, including the interactive science, Impact calculator and Present slides. The supplied checkout has no live guest address or private access credentials. Its historical engineering data is distinct from the Release 3 app evidence in the repository root.

## Start locally

From this directory run `./Start-CONTINUUM.command` on macOS, or `python3 -B tools/serve.py --mode local --port 8080 --instance local-demo` on macOS/Linux. Open http://127.0.0.1:8080/. Impact: `/business.html`; Present: `/presentation.html`. Offline `index.html` also works. Local Launch Workspace points to the separate loopback app at port 8000; remote Launch Workspace stays disabled until independently authorised. Do not use real patient information.

## Public distribution and optional guest access

`python3 -B tools/build_public.py` builds the 30-file visitor-only mirror at `../CONTINUUM-public/`. Do not tunnel the development site or private app. Run `./Configure-Workspace.command --guest-url https://guest.example.com` only with a verified, independently authorised guest service; `--clear` disables it. Start the optional guest app with `../run_guest.sh` from its existing checkout (see root docs/GUEST_ACCESS.md). For the guarded Mac sharing launcher see `./Share-CONTINUUM.command --help`. The invite-only gateway tooling requires an explicitly authorised local invite list in the ignored `.continuum-runtime/guest-invites.json` (JSON array of exact email addresses) and an available, locally installed cloudflared; no credentials are included. Never expose port 8000.

## Checks

Build the public mirror before testing. Run `node tests/story.test.cjs`, `node tests/business.test.cjs`, `node tests/presentation.test.cjs`, `node tests/workspace.test.cjs`, and each Python script under `tests/` using `python3 -B`.
