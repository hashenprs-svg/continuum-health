# SPDX-License-Identifier: Apache-2.0

"""Support check for extracted candidates (invariant I2).

A candidate passes only if:
  1. its offsets lie inside the source text,
  2. any quote it carries equals the source text at those offsets exactly,
  3. its value text appears verbatim inside the span (whitespace and case tolerant),
  4. every number in its value and unit text appears literally in the span,
  5. its unit text, if any, appears literally in the span.
"""
import re

NUM_RE = re.compile(r"\d+(?:\.\d+)?")


def _norm(s: str) -> str:
    return " ".join(s.split()).lower()


def check(source_text: str, cand: dict) -> dict:
    checks = []
    s, e = cand.get("span_start"), cand.get("span_end")
    ok_offsets = isinstance(s, int) and isinstance(e, int) and 0 <= s < e <= len(source_text)
    checks.append({"name": "offsets_in_source", "passed": bool(ok_offsets)})
    span = source_text[s:e] if ok_offsets else ""
    quote = cand.get("quote")
    if quote is not None:
        checks.append({"name": "quote_matches_offsets", "passed": bool(ok_offsets and span == quote)})
    value = cand.get("value_text") or ""
    unit = cand.get("unit_text") or ""
    checks.append({"name": "value_verbatim_in_span", "passed": bool(value.strip()) and _norm(value) in _norm(span)})
    nums = NUM_RE.findall(value + " " + unit)
    missing_nums = [n for n in nums if n not in span]
    checks.append({"name": "numbers_literal_in_span", "passed": not missing_nums, "missing": missing_nums})
    if unit:
        checks.append({"name": "unit_literal_in_span", "passed": unit in span})
    passed = all(c["passed"] for c in checks)
    return {"passed": passed, "checks": checks, "quoted_span": span}
