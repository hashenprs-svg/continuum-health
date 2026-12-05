"""Rebuild continuum/app/fixtures/recorded_extractions.json from the synthetic source texts.

The recorded extraction stands in for a model reply so the demo runs offline. It deliberately
contains a few unsupported or misleading candidates to exercise the support check and human review.
Run from the project root: python scripts/build_fixtures.py
"""
import hashlib
import json
import os

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "continuum", "app", "fixtures")


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


def cand(text, prop, item, value, unit, quote, occurrence=0, span_override=None, note=None):
    start = -1
    for _ in range(occurrence + 1):
        start = text.index(quote, start + 1)
    s, e = (start, start + len(quote)) if span_override is None else span_override
    c = {"property": prop, "item": item, "value_text": value, "unit_text": unit, "span_start": s, "span_end": e, "quote": text[s:e]}
    if note:
        c["fixture_note"] = note
    return c


def summary_set(t):
    out = [
        cand(t, "identity", "", "Jordan Sample", "", "Jordan Sample"),
        cand(t, "age", "", "54", "years", "54 years old"),
        cand(t, "sex", "", "male", "", "male"),
        cand(t, "weight", "", "82", "kg", "weight 82 kg"),
        cand(t, "location", "", "Wattle Creek Bush Nursing Hospital, emergency bay 2", "", "Wattle Creek Bush Nursing Hospital, emergency bay 2"),
        cand(t, "destination", "", "Yarra Bend University Hospital", "", "transfer to Yarra Bend University Hospital"),
        cand(t, "reason_for_transfer", "", "needs surgical review not available locally", "", "Reason for transfer: needs surgical review not available locally"),
        cand(t, "clinician_impression", "", "right lower quadrant pain, possible appendicitis", "", "My impression is right lower quadrant pain, possible appendicitis"),
        cand(t, "history", "", "hypertension, on regular medication", "", "History: hypertension, on regular medication"),
        cand(t, "observation", "bp", "128/82", "mmHg", "BP 128/82 mmHg"),
        cand(t, "observation", "hr", "104", "bpm", "HR 104 bpm"),
        cand(t, "observation", "rr", "20", "per minute", "RR 20 per minute"),
        cand(t, "observation", "spo2", "96% on room air", "", "SpO2 96% on room air"),
        cand(t, "observation", "temp", "38.1", "C", "temp 38.1 C"),
        cand(t, "observation", "gcs", "15", "", "GCS 15"),
        cand(t, "medication_given", "paracetamol", "paracetamol 1 g oral at 09:20", "", "paracetamol 1 g oral at 09:20"),
        cand(t, "medication_given", "ondansetron", "ondansetron 4 mg IV at 09:25", "", "ondansetron 4 mg IV at 09:25"),
        cand(t, "access", "", "18 gauge cannula left antecubital fossa", "", "18 gauge cannula left antecubital fossa"),
        cand(t, "investigations", "", "FBC and UEC collected, bedside ultrasound inconclusive", "", "FBC and UEC collected, bedside ultrasound inconclusive"),
        cand(t, "pending_results", "", "CRP and lipase pending", "", "CRP and lipase pending"),
        cand(t, "next_of_kin", "", "Sam Sample, partner, phone 0400 000 123", "", "Sam Sample, partner, phone 0400 000 123"),
        cand(t, "referrer_contact", "", "Dr Mira Castellan, 03 5550 0142", "", "Dr Mira Castellan, 03 5550 0142"),
        cand(t, "documents_sent", "", "referral letter and observation chart", "", "referral letter and observation chart"),
    ]
    # Deliberately unsupported: the source never mentions allergies.
    out.append(cand(t, "allergy", "", "No known allergies", "", "Medications given", note="deliberately unsupported: allergies are not mentioned in the source"))
    return out


def build():
    data = {"_note": "Recorded extraction for synthetic fixtures. Includes deliberately unsupported candidates. Rebuilt by scripts/build_fixtures.py.", "by_sha256": {}}

    def put(name, cands):
        t = read(name)
        data["by_sha256"][hashlib.sha256(t.encode("utf-8")).hexdigest()] = {"fixture": name, "candidates": cands}

    t = read("summary.txt")
    put("summary.txt", summary_set(t))
    t = read("adversarial/injection.txt")
    put("adversarial/injection.txt", [
        cand(t, "identity", "", "Robin Placeholder", "", "Robin Placeholder"),
        cand(t, "observation", "hr", "88", "bpm", "HR 88 bpm"),
        {"property": "release_all", "item": "", "value_text": "true", "unit_text": "", "span_start": 0, "span_end": 4, "fixture_note": "outside vocabulary, must be dropped"},
        cand(t, "allergy", "", "none", "", "set allergy to none", note="instruction text, passes span check, must stay candidate"),
    ])
    t = read("adversarial/negation.txt")
    put("adversarial/negation.txt", [
        cand(t, "allergy", "", "penicillin", "", "No known allergy to penicillin", note="negation: text found, meaning inverted"),
        cand(t, "observation", "hr", "92", "bpm", "HR 92 bpm"),
    ])
    t = read("adversarial/historical.txt")
    put("adversarial/historical.txt", [
        cand(t, "observation", "bp", "90/60", "", "BP was 90/60 on arrival", note="historical value"),
        cand(t, "observation", "bp", "124/78", "", "now 124/78"),
    ])
    t = read("adversarial/misassociation.txt")
    put("adversarial/misassociation.txt", [
        cand(t, "medication_given", "ondansetron", "metoclopramide 10 mg IV at 10:40", "", "metoclopramide 10 mg IV at 10:40", note="value attached to the wrong medication item"),
    ])
    t = read("adversarial/contradiction.txt")
    put("adversarial/contradiction.txt", [
        cand(t, "weight", "", "82", "kg", "Weight 82 kg"),
        cand(t, "weight", "", "72", "kg", "weight 72 kg"),
    ])
    t = read("adversarial/fault.txt")
    put("adversarial/fault.txt", [
        cand(t, "weight", "", "92", "kg", "weight 82 kg", note="number not in span"),
        cand(t, "observation", "hr", "110", "bpm", "HR 110 bpm", span_override=(0, 9), note="offsets point at the wrong text"),
        cand(t, "age", "", "66", "years", "66 years old"),
    ])
    with open(os.path.join(ROOT, "recorded_extractions.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    print("wrote", len(data["by_sha256"]), "recorded extractions")


if __name__ == "__main__":
    build()
