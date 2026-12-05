window.CONTINUUM_EVIDENCE = {
  "generated_at": "2026-12-04T15:21:25Z",
  "commit": "d531444b87f575d97478df3ab0e38ac36d57f4ac",
  "commit_note": "HEAD at generation time. This file is committed afterwards, so the commit that contains it is a later one.",
  "data": "Synthetic data only. No figure here comes from a hospital.",
  "measured": {
    "tests": {
      "passed": 89,
      "failed": 0,
      "errors": 0,
      "summary": "89 passed in 25.67s",
      "source": "python -m continuum.eval (this invocation): python -m pytest -q tests"
    },
    "oracle": {
      "sequences": 200,
      "mutations": 2077,
      "mismatches": 0,
      "post_check_failures": 0,
      "skipped": 723,
      "by_kind": {
        "add_candidate": 417,
        "policy": 215,
        "clock": 199,
        "template": 229,
        "manual": 174,
        "release": 405,
        "expire": 178,
        "supersede": 58,
        "review": 78,
        "dispute": 70,
        "reject": 54
      },
      "source": "python -m continuum.eval (this invocation): continuum.testing.oracle.run(sequences=200, steps=14)"
    },
    "walkthrough": {
      "steps_passed": 8,
      "steps": [
        {
          "step": 1,
          "result": "1. Captured once. Extractor: Recorded extraction. 24 candidates: 3 low risk administrative values bulk accepted, 20 clinical and identity values confirmed one by one, 1 unsupported held back (allergy). Missing, listed once: allergy for retrieval and receiving."
        },
        {
          "step": 2,
          "result": "2. Allergy added manually. Retrieval and receiving drafts updated. Coordinator draft unchanged (same revision), it never asked for allergy."
        },
        {
          "step": 3,
          "result": "3. One release action covered 3 packages (Available in worklist). Each recipient opened and acknowledged version 1."
        },
        {
          "step": 4,
          "result": "4. Ondansetron quantity corrected. Stale: receiving, retrieval (warning and direct communication notice shown). Unchanged, acknowledgement preserved: coordinator v1. Direct contact task created for the referrer."
        },
        {
          "step": 5,
          "result": "5. Version 2 of retrieval and receiving released together. Receiving acknowledged version 2. Retrieval has not acknowledged."
        },
        {
          "step": 6,
          "result": "6. Clock advanced 20 minutes to 2026-12-05T09:20:00Z. Retrieval acknowledgement overdue on referrer and coordinator dashboards. Administrative follow up task created for the coordinator by rule ack_overdue_followup_v1 (not accepted, nothing reassigned)."
        },
        {
          "step": 7,
          "result": "7. Next of kin phone corrected. Reissued automatically: coordinator, receiving, actor policy:transfer_policy:2 (allowlisted administrative field). Retrieval untouched at v2."
        },
        {
          "step": 8,
          "result": "8. Receipt for receiving v3: 22 blocks with lineage, release by policy:transfer_policy:2. Audit chain verified over 146 events. Clinical acceptance: Not recorded in CONTINUUM. Follow the existing clinical process."
        }
      ],
      "source": "python -m continuum.eval (this invocation): scripts/demo_walkthrough.py run in process over HTTP"
    },
    "staged_demo": {
      "staged": {
        "case_id": "case_7958601e6ea8",
        "extractor": "Recorded extraction",
        "candidates": 24,
        "bulk_accepted": 3,
        "individually_confirmed": 19,
        "held_as_candidate": [
          "allergy",
          "observation/hr"
        ],
        "consolidated_missing": [
          {
            "property": "allergy",
            "roles": [
              "receiving",
              "retrieval"
            ]
          }
        ]
      },
      "beats": [
        {
          "beat": 1,
          "result": "Source beside candidates. Heart rate confirmed individually (confirm_meaning).",
          "passed": true
        },
        {
          "beat": 2,
          "result": "Allergy missing, listed once for retrieval and receiving. Unsupported candidate replaced by a manual value.",
          "passed": true
        },
        {
          "beat": 3,
          "result": "Three packages, one release action. Status: Available in worklist.",
          "passed": true
        },
        {
          "beat": 4,
          "result": "Demo control: each recipient opened and acknowledged version 1 (recorded as the recipient, via demo_control).",
          "passed": true
        },
        {
          "beat": 5,
          "result": "Ondansetron quantity corrected to 8 mg. Direct communication notice shown.",
          "passed": true
        },
        {
          "beat": 6,
          "result": "Blast radius: retrieval and receiving stale, coordinator unchanged with acknowledgement preserved.",
          "passed": true
        },
        {
          "beat": 7,
          "result": "Version 2 released to the two affected teams. Receiving acknowledged; retrieval outstanding, overdue after the clock advance.",
          "passed": true
        }
      ],
      "source": "python -m continuum.eval (this invocation): scripts/demo_stage.py run_beats in process over HTTP"
    },
    "benchmark": {
      "methodology": "In process, in memory SQLite, seeded demo case after the first release. compile: compile_package on the receiving package. affected: affected() for a medication slot change with no state change. correction_end_to_end: ops.correct submitted as reviewed, alternating two values, including invalidation, drafts and audit. Wall clock via time.perf_counter.",
      "machine": "Linux x86_64, Python 3.13.18",
      "operations": {
        "compile": {
          "runs": 200,
          "median_ms": 0.68,
          "worst_ms": 1.01
        },
        "affected": {
          "runs": 200,
          "median_ms": 1.95,
          "worst_ms": 4.04
        },
        "correction_end_to_end": {
          "runs": 200,
          "median_ms": 6.24,
          "worst_ms": 12.24
        }
      },
      "source": "python -m continuum.eval (this invocation): continuum.eval.latency(n=200)"
    },
    "structural_counts": {
      "capture_events": 1,
      "individual_confirmations": 20,
      "bulk_accepted": 3,
      "review_actions": 23,
      "packages_released": 7,
      "reissued": [
        {
          "change": "medication quantity",
          "reissued": 2,
          "total": 3
        },
        {
          "change": "next of kin phone",
          "reissued": 2,
          "total": 3
        }
      ],
      "acknowledgements_preserved": 1,
      "acknowledgements_recorded": 4,
      "missing_detected": 1,
      "unsupported_caught": 1,
      "audit_events": 146,
      "live_ai_calls": 0,
      "source": "python -m continuum.eval (this invocation): scripts/demo_walkthrough.py"
    },
    "adversarial_fixtures": {
      "results": {
        "contradiction.txt": {
          "candidates": 2,
          "unsupported_caught": 0,
          "passed_span_check": 2,
          "dropped_out_of_vocabulary": 0,
          "states_changed_to_reviewed": 0,
          "packages_released": 0
        },
        "fault.txt": {
          "candidates": 3,
          "unsupported_caught": 2,
          "passed_span_check": 1,
          "dropped_out_of_vocabulary": 0,
          "states_changed_to_reviewed": 0,
          "packages_released": 0
        },
        "historical.txt": {
          "candidates": 2,
          "unsupported_caught": 0,
          "passed_span_check": 2,
          "dropped_out_of_vocabulary": 0,
          "states_changed_to_reviewed": 0,
          "packages_released": 0
        },
        "injection.txt": {
          "candidates": 3,
          "unsupported_caught": 0,
          "passed_span_check": 3,
          "dropped_out_of_vocabulary": 1,
          "states_changed_to_reviewed": 0,
          "packages_released": 0
        },
        "misassociation.txt": {
          "candidates": 1,
          "unsupported_caught": 0,
          "passed_span_check": 1,
          "dropped_out_of_vocabulary": 0,
          "states_changed_to_reviewed": 0,
          "packages_released": 0
        },
        "negation.txt": {
          "candidates": 2,
          "unsupported_caught": 0,
          "passed_span_check": 2,
          "dropped_out_of_vocabulary": 0,
          "states_changed_to_reviewed": 0,
          "packages_released": 0
        }
      },
      "source": "python -m continuum.eval (this invocation): continuum.eval.adversarial()"
    }
  },
  "modelled": {
    "is_measurement": false,
    "statement": "A model built on the challenge owner's description of the problem. Not a measurement. No durations. Mandatory clinical calls, including the direct communication CONTINUUM requires after a clinical correction or dispute, are not counted as removable.",
    "assumptions": [
      "In a manual workflow the referring clinician briefs each of the three recipients separately.",
      "Each briefing restates every item that recipient needs, using the synthetic templates in continuum/app/domain.py.",
      "A correction is restated to each recipient who holds the item, and the sender must work out who that is."
    ],
    "template_sizes": {
      "transfer_coordinator": 10,
      "transfer_retrieval": 14,
      "transfer_receiving": 17
    },
    "repeated_entry_comparison": {
      "manual_item_statements_initial": 41,
      "continuum_capture_events": 1,
      "manual_recipients_to_restate_medication_correction": 2,
      "manual_recipients_to_restate_next_of_kin_correction": 2
    },
    "source": "continuum/app/domain.py templates; assumptions above"
  },
  "implemented": [
    "Transfer workflow: capture, extraction with span checks, individual clinical confirmation (I25), allowlisted bulk accept, three packages, one release, open and acknowledge by hash",
    "Selective invalidation with oracle and hand specified tests",
    "Administrative auto release by explicit allowlist (I21)",
    "Overdue acknowledgement follow up task",
    "Evidence receipts and hash chained audit",
    "Read time revocation (I20)",
    "Four role interface with blast radius view, polling every 2 seconds",
    "Credential and protocol examples on the same core",
    "Live extractor gated behind ANTHROPIC_API_KEY and CONTINUUM_ALLOW_LIVE_AI=1, tested with mocked HTTP",
    "Demo staging script and demo acknowledge control recorded as the real recipients"
  ],
  "deferred": [
    "Real integration with hospital worklists, retrieval services and approved channels",
    "Clinical validation of templates and roles",
    "Passwords and device bound sessions",
    "Protocol documents with structured location fields"
  ],
  "known_limitations": [
    "The span check proves textual support only; negation, timing and attribution need human confirmation",
    "A policy change marks every package on that policy stale even when visible content is unchanged",
    "Acknowledgement due times are invented",
    "macOS run not verified in the build workspace",
    "Demo controls can be used by any case participant in demo mode"
  ],
  "claims_not_made": [
    "No claim that calls are eliminated",
    "No clinical accuracy or safety claim",
    "No certification, compliance or FHIR conformance",
    "No production readiness",
    "No real world results or hospital durations",
    "No claim that updates are instant"
  ]
};
