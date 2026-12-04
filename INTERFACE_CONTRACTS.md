# Interface contracts

Restates directive sections 7, 9 and 10. All routes under `/api`, JSON in and out, errors as `{error, detail}` with 401, 403, 404, 409, 422 or 503.

## Core operations (continuum/core/ops.py)

`ingest`, `propose(case, source, extractors)`, `review(rev, accept|reject|replace, actor, expected_version)`, `accept_all_supported`, `add_manual`, `dispute`, `correct`, `release(case, [{package_rev, content_hash}], actor, idem_key)`, `open_package`, `acknowledge(rev, content_hash, actor, idem_key)`, `assign_task`, `accept_task`, `decline_task`, `complete_task`, `attest`, `tick`, `set_participation`, `put_template`, `put_policy`, `redeliver`, `set_fault`. Typed errors: NotAuthorised 403, Conflict 409, Invalid 422, NotFound 404, Unavailable 503.

## Extractor

`extract(text, source_sha256=, case_id=, conn=) -> list[{property, item, value_text, unit_text, span_start, span_end, quote?}]`, or None when not applicable, or raises Unavailable. Attributes `name`, `method`, `label` (Live AI extraction, Recorded extraction, Deterministic rules).

## HTTP routes (continuum/app/main.py)

Directive routes: login, logout, me; cases list, create, view; sources, propose; blocks list, review, manual, dispute, correct; packages, compile, release; worklist, open, ack; package, receipt, diff; blast, graph; tasks list, create, accept, decline, complete; attest; audit, audit verify; demo reset and clock advance.

Additional routes: `GET /api/demo-accounts`, `POST /api/cases/{id}/participants`, `GET /api/cases/{id}/sources`, `GET /api/sources/{sid}`, `POST /api/cases/{id}/blocks/accept-supported`, `POST /api/packages/{rev}/redeliver`, `GET /api/cases/{id}/changes`, `POST /api/demo/faults`, `GET /api/demo/summary-text`.

Mutations take `expected_version` (case version) where the directive asks for it; release and ack take `idempotency_key`.
