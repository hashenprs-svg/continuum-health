// Shared state and small helpers. NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY.

export const S = {
  me: null, caseId: null, tab: "work", data: {}, rendered: {}, selCand: null, receipt: null, receiptRev: null,
  guest: null, backoffUntil: 0, changeId: null, audit: null, verify: null, roles: [], acts: new Set(), showHistory: false, wlMore: false, drawer: false,
  intel: { status: null, unavailable: false, suggestions: [], busy: false, answer: null, error: null, question: "", controller: null },
};

export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
export const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

export const ROLE_LABEL = { referrer: "Referring clinician", coordinator: "Transfer coordinator", retrieval: "Retrieval team", receiving: "Receiving team" };
export const ROLE_ORDER = ["coordinator", "retrieval", "receiving"];
export const PROP_LABEL = (p) => String(p || "").replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
export const lower = (s) => String(s || "").replace(/^./, (c) => c.toLowerCase());
export const cap = (s) => String(s || "").replace(/^./, (c) => c.toUpperCase());
export const shortName = (n) => String(n || "").replace(/\s*\(demo[^)]*\)\s*/i, "");
export const hhmm = (ts) => (ts ? String(ts).slice(11, 16) : "");
export const when = (ts) => (ts ? String(ts).replace("T", " ").replace(/:\d\dZ$/, "").replace("Z", "") : "");
export const hash = (h, n = 10) => (h ? String(h).slice(0, n) : "");

export const CHECK_LABEL = {
  offsets_in_source: "Span lies inside the stored source",
  quote_matches_offsets: "Quote matches the stored span",
  value_verbatim_in_span: "Value appears word for word in the span",
  numbers_literal_in_span: "Every number appears literally in the span",
};
export const EXC_LABEL = {
  disputed_input: "Disputed input", expired_input: "Expired input", unsupported_candidate: "Unsupported candidate waiting",
  conflicting_values: "Conflicting reviewed values", review_out_of_scope: "Review not valid in this context",
};

// Status pill. Every pill carries its meaning in text; the mark only repeats it.
export const pill = (text, kind = "muted", extra = "") => `<span class="pill p-${kind}" ${extra}><span class="pill-mark" aria-hidden="true"></span>${esc(text)}</span>`;

export function stateKind(s) {
  return { candidate: "idle", reviewed: "gold", rejected: "muted", disputed: "warn", superseded: "muted" }[s] || "muted";
}
export function stateText(s) {
  return { candidate: "Awaiting review", reviewed: "Reviewed", rejected: "Rejected", disputed: "Disputed", superseded: "Superseded" }[s] || s;
}
export function deliveryPill(d) {
  if (!d) return pill("Not released to this recipient", "muted");
  const kind = d.failed_at ? "bad" : d.acknowledged_at ? "ok" : d.overdue ? "bad" : d.opened_at ? "idle" : "gold";
  return pill(d.label + (d.overdue ? ". Acknowledgement overdue" : ""), kind);
}

export const ICON = {
  check: `<svg viewBox="0 0 16 16" aria-hidden="true" class="ic"><path d="M3.5 8.5l3 3 6-7" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
  cross: `<svg viewBox="0 0 16 16" aria-hidden="true" class="ic"><path d="M4.5 4.5l7 7M11.5 4.5l-7 7" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>`,
  alert: `<svg viewBox="0 0 16 16" aria-hidden="true" class="ic"><path d="M8 2.5l6 11H2z" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round"/><path d="M8 6.5v3.2M8 11.6v.1" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>`,
  dot: `<svg viewBox="0 0 16 16" aria-hidden="true" class="ic"><circle cx="8" cy="8" r="3" fill="currentColor"/></svg>`,
  ring: `<svg viewBox="0 0 16 16" aria-hidden="true" class="ic"><circle cx="8" cy="8" r="4" fill="none" stroke="currentColor" stroke-width="1.4"/></svg>`,
  capture: `<svg viewBox="0 0 20 20" aria-hidden="true" class="ic"><path d="M5 3.5h7l3 3v10H5z" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round"/><path d="M7.5 9.5h5M7.5 12.5h5" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/></svg>`,
  packages: `<svg viewBox="0 0 20 20" aria-hidden="true" class="ic"><circle cx="10" cy="4.5" r="2" fill="none" stroke="currentColor" stroke-width="1.4"/><circle cx="4" cy="15.5" r="2" fill="none" stroke="currentColor" stroke-width="1.4"/><circle cx="10" cy="15.5" r="2" fill="none" stroke="currentColor" stroke-width="1.4"/><circle cx="16" cy="15.5" r="2" fill="none" stroke="currentColor" stroke-width="1.4"/><path d="M10 6.5v7M9 6.3L4.8 13.6M11 6.3l4.2 7.3" stroke="currentColor" stroke-width="1.2"/></svg>`,
  blast: `<svg viewBox="0 0 20 20" aria-hidden="true" class="ic"><circle cx="4" cy="10" r="2" fill="currentColor"/><path d="M6 10c4 0 4-5 8-5M6 10c4 0 4 5 8 5" fill="none" stroke="currentColor" stroke-width="1.4"/><circle cx="15.5" cy="5" r="1.6" fill="none" stroke="currentColor" stroke-width="1.3"/><circle cx="15.5" cy="15" r="1.6" fill="none" stroke="currentColor" stroke-width="1.3"/></svg>`,
  trail: `<svg viewBox="0 0 20 20" aria-hidden="true" class="ic"><path d="M6 3v14" stroke="currentColor" stroke-width="1.4"/><circle cx="6" cy="5" r="1.6" fill="currentColor"/><circle cx="6" cy="10" r="1.6" fill="currentColor"/><circle cx="6" cy="15" r="1.6" fill="currentColor"/><path d="M9.5 5h6M9.5 10h6M9.5 15h4" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/></svg>`,
  list: `<svg viewBox="0 0 20 20" aria-hidden="true" class="ic"><path d="M4 5.5h12M4 10h12M4 14.5h8" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/></svg>`,
};

// CSRF: every non GET request carries the continuum_csrf cookie value, when the server set one.
export function csrfHeaders(method, base = {}) {
  const h = { ...base };
  if (String(method || "GET").toUpperCase() !== "GET") {
    const m = document.cookie.match(/(?:^|;\s*)continuum_csrf=([^;]*)/);
    if (m) h["X-CSRF-Token"] = decodeURIComponent(m[1]);
  }
  return h;
}

// Task text from the server can carry raw keys (a property such as medication_given, a user id such as u_referrer).
// Show them as readable words. Display only: nothing is sent back.
export const taskText = (s) => String(s || "").replace(/\b([a-z]+(?:_[a-z]+)+)\b/g, (m) => m.startsWith("u_") ? "the " + m.slice(2).replace(/_/g, " ").replace(/^coord$/, "coordinator") : m.replace(/_/g, " "));
