# Resource budget

- Money: zero spend. No live model calls were made during the build. Tests use mocked HTTP only.
- Live extractor limits if ever enabled: max 1500 output tokens, 20 second timeout, one retry, one request per source, gated behind ANTHROPIC_API_KEY and CONTINUUM_ALLOW_LIVE_AI=1.
- Runtime: one Python process, one SQLite file. Latency on the build machine is in EVALUATION.md.
- Time: built on the day of the semi final; stop loss order in directive section 17.
