# Security policy

CONTINUUM is a non-clinical hackathon prototype. It must only ever hold synthetic data. It is not production software and has not had a formal security assessment.

## Reporting a vulnerability

Please report privately through GitHub: **Security** tab, then **Report a vulnerability**. Do not open a public issue for a vulnerability. Include steps to reproduce using the synthetic demo only. The team aims to acknowledge reports within a few days.

## In scope

* Cross case, cross role or cross sandbox information leakage
* Bypass of review, release, acknowledgement or attestation rules
* Ways for model output or source text to change application state
* Exposure of API keys, tokens or cookies
* Guest instance isolation, CSRF, Origin, rate limit or lifetime bypass
* Live AI spending beyond the configured cap

## Design safeguards

* Server side authorisation on every route, evaluated at read time against current participation and policy.
* Model output is validated against a strict schema and can only create review candidates. The assistant is read only and has no tools.
* Live AI is off unless both `ANTHROPIC_API_KEY` and `CONTINUUM_ALLOW_LIVE_AI=1` are set on the server; spending is capped from a persisted ledger.
* The primary instance binds to `127.0.0.1`. Only the separate guest instance (port 8001) is designed to be shared, through an email protected tunnel.
* Audit details hold identifiers, not clinical text or secrets.

The safety and security invariants are listed in `docs/SECURITY_INVARIANTS.md`.

## Never do this

* Never expose port 8000 or a judging database to the internet.
* Never enter real patient information, even in a guest sandbox.
* Never commit keys, `.env` files, databases or `guest_site_config.json`.
