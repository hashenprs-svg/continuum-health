// Workspace views. Every label is derived from recorded state returned by the server.
// NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY.
import { S, esc, ROLE_LABEL, ROLE_ORDER, PROP_LABEL, shortName, hhmm, when, hash, pill, stateKind, stateText, deliveryPill, CHECK_LABEL, EXC_LABEL, ICON, cap, taskText } from "./util.js";

const isRef = () => S.roles.includes("referrer");
export function who(uid) {
  if (!uid) return "";
  if (String(uid).startsWith("policy:")) return `Policy ${uid.split(":").slice(1).join(" version ")}`;
  const p = (S.data.case?.participants || []).find((x) => x.user_id === uid);
  if (p) return shortName(p.name);
  if (S.me && uid === S.me.id) return shortName(S.me.name);
  return uid;
}
const itemTxt = (b) => (b.item ? ` <span class="item">${esc(b.item)}</span>` : "");
const sortPk = (arr) => [...arr].sort((a, b) => ROLE_ORDER.indexOf(a.recipient_role) - ROLE_ORDER.indexOf(b.recipient_role));
const myCasePackages = () => (S.data.worklist?.packages || []).filter((p) => p.case_id === S.caseId);
function myOpenTasks() {
  const me = S.me.id;
  return (S.data.tasks || []).filter((x) => !x.completed_at && (x.owner_user_id === me || (!x.owner_user_id && S.roles.includes(x.owner_role))));
}

// ---------- top bar and case header ----------
export function topmetaHtml() {
  const d = S.data;
  return `<span class="enc"><span class="enc-label">Encounter</span><span class="enc-name">${esc(d.case.subject_label)}</span></span>
    <span class="meta-sep" aria-hidden="true"></span>
    <span class="enc"><span class="enc-label">Signed in as</span><span class="enc-name">${esc(shortName(S.me.name))}, ${esc(S.roles.map((r) => ROLE_LABEL[r] || r).join(", "))}</span></span>
    <span class="meta-sep" aria-hidden="true"></span>
    <span class="enc"><span class="enc-label">Simulated time. Refreshes every 2 seconds</span><span class="enc-name" id="clock">${esc(when(d.case.now))} UTC</span></span>`;
}

export function tabCount(k) {
  const d = S.data;
  if (k === "work" && isRef()) { const n = (d.blocks || []).filter((b) => b.state === "candidate").length; return n ? `<span class="count" aria-label="${n} awaiting review">${n}</span>` : ""; }
  if (k === "work" && !isRef()) { const n = myCasePackages().filter((p) => !p.delivery.acknowledged_at).length; return n ? `<span class="count" aria-label="${n} to acknowledge">${n}</span>` : ""; }
  if (k === "packages") { const n = (d.packages?.packages || []).filter((p) => p.draft && !p.draft.release_blockers.length).length; return n ? `<span class="count" aria-label="${n} drafts ready">${n}</span>` : ""; }
  return "";
}

function step(state, title, detail) {
  const icon = { done: ICON.check, active: ICON.ring, todo: ICON.ring, attn: ICON.alert, outside: ICON.ring }[state];
  const word = { done: "Done", active: "In progress", todo: "Not started", attn: "Needs attention", outside: "Outside CONTINUUM" }[state];
  return `<li class="step s-${state}"><span class="step-mark">${icon}</span><span class="step-body"><span class="step-title">${esc(title)} <span class="sr">${word}</span></span><span class="step-detail">${esc(detail)}</span></span></li>`;
}
function stepsHtml() {
  const d = S.data, att = d.case.attestations;
  const clin = "";
  if (isRef()) {
    const blocks = d.blocks || [], srcs = d.sources || [];
    const pend = blocks.filter((b) => b.state === "candidate").length, rev = blocks.filter((b) => b.state === "reviewed").length, disp = blocks.filter((b) => b.state === "disputed").length;
    const pk = d.packages.packages, rel = pk.filter((p) => p.released), stale = rel.filter((p) => p.released.stale).length;
    const drafts = pk.filter((p) => p.draft).length;
    const curRel = pk.filter((p) => p.released && !p.released.stale && !p.draft).length;
    const dels = rel.flatMap((p) => p.released.deliveries), acked = dels.filter((x) => x.acknowledged_at).length, over = dels.filter((x) => x.overdue).length;
    return `<ol class="steps" aria-label="Transfer progress, from recorded events">
      ${step(srcs.length ? "done" : "active", "Captured", srcs.length ? `${srcs.length} source${srcs.length > 1 ? "s" : ""} stored` : "No source captured yet")}
      ${step(!rev && !pend ? "todo" : pend ? "active" : disp ? "attn" : "done", "Reviewed", `${rev} reviewed, ${pend} awaiting review${disp ? `, ${disp} disputed` : ""}`)}
      ${step(!rel.length ? (drafts ? "active" : "todo") : stale ? "attn" : drafts ? "active" : "done", "Released", `${curRel} of ${pk.length} packages released and current${drafts ? `, ${drafts} draft${drafts > 1 ? "s" : ""} waiting` : ""}`)}
      ${step(!dels.length ? "todo" : over ? "attn" : acked === dels.length ? "done" : "active", "Acknowledged", dels.length ? `${acked} of ${dels.length} recipients acknowledged their latest version${over ? `, ${over} overdue` : ""}` : "Nothing released yet")}
      ${clin}</ol>`;
  }
  const p = myCasePackages()[0];
  if (!p) return `<ol class="steps" aria-label="Your progress, from recorded events">${step("todo", "Available", "Nothing released to you yet")}${clin}</ol>`;
  const dl = p.delivery;
  return `<ol class="steps" aria-label="Your progress, from recorded events">
    ${step("done", "Available", `Version ${p.version_no} in your worklist since ${hhmm(dl.available_at)}`)}
    ${step(dl.opened_at ? "done" : "active", "Opened", dl.opened_at ? `Opened at ${hhmm(dl.opened_at)}` : "Not opened")}
    ${step(dl.acknowledged_at ? "done" : p.stale ? "attn" : dl.overdue ? "attn" : "active", "Acknowledged", dl.acknowledged_at ? `Version ${p.version_no} acknowledged at ${hhmm(dl.acknowledged_at)}` : p.stale ? "A corrected version is being prepared" : dl.overdue ? "Acknowledgement overdue" : "Not acknowledged")}
    ${clin}</ol>`;
}
function attsHtml() {
  const a = S.data.case.attestations, can = S.acts.has("attest");
  const att = (k, label) => `<div class="att${a[k].recorded ? " rec" : ""}"><dt>${label}</dt><dd>${a[k].recorded ? pill(a[k].label, "ok") : esc(a[k].label)}
    ${can && !a[k].recorded ? `<button class="btn link" data-a="attest" data-kind="${k}">Record explicit attestation</button>` : ""}</dd></div>`;
  return `<dl class="atts">${att("clinical_acceptance", "Clinical acceptance")}${att("transfer_of_care", "Transfer of care")}</dl>`;
}
// Recipients on their worklist see the glance card first; case detail lives under Full details.
const recipientGlance = () => !isRef() && S.tab === "work" && myCasePackages().length > 0;
export function caseheadHtml() {
  const d = S.data;
  const [name, rest] = String(d.case.subject_label).split(/\s(?=\()/);
  if (recipientGlance()) return "";
  const showSteps = S.tab === "work" || S.tab === "packages";
  return `<div class="ch-top">
      <h1 class="subject">${esc(name)}${rest ? ` <span class="subject-note">${esc(rest)}</span>` : ""}</h1>
      <p class="ch-sub">Transfer case <span class="mono">${esc(d.case.id)}</span>. Policy ${esc(d.case.policy.name.replace(/_/g, " "))}, version ${d.case.policy.version}.</p></div>
    ${showSteps ? stepsHtml() : ""}
    ${attsHtml()}`;
}

// ---------- attention list ----------
export function attentionHtml() {
  const d = S.data, items = [], done = [];
  const add = (kind, text, tab, focus, sub) => items.push({ kind, text, tab, focus, sub });
  if (isRef()) {
    const cands = (d.blocks || []).filter((b) => b.state === "candidate");
    const unsup = cands.filter((b) => b.method !== "manual" && !b.checks.passed);
    if (unsup.length) add("bad", `${unsup.length} candidate${unsup.length > 1 ? "s" : ""} with text not found in source`, "work", `[data-sel="${unsup[0].rev_id}"]`, "Enter a manual value or reject");
    const sup = cands.length - unsup.length;
    if (sup) add("gold", `${sup} candidate${sup > 1 ? "s" : ""} awaiting your review`, "work", `[data-sel="${(cands.find((b) => b.checks.passed || b.method === "manual") || {}).rev_id}"]`, "Confirm each clinical value individually");
    for (const m of d.packages.consolidated_missing) add("bad", `${PROP_LABEL(m.property)} missing`, "packages", "#v-pkgs", `Needed by ${m.roles.map((r) => ROLE_LABEL[r]).join(" and ")}`);
    const ready = d.packages.packages.filter((p) => p.draft && !p.draft.release_blockers.length);
    if (ready.length) add("gold", `${ready.length} draft${ready.length > 1 ? "s" : ""} ready for release`, "packages", "#release-bar", ready.map((p) => ROLE_LABEL[p.recipient_role]).join(", "));
    for (const p of d.packages.packages.filter((x) => x.released && x.released.stale)) add("warn", `${ROLE_LABEL[p.recipient_role]} package stale`, "packages", `#pk-${p.recipient_role}`, "Direct communication required");
    const rel = d.packages.packages.filter((p) => p.released);
    if (rel.length && rel.every((p) => !p.released.stale && p.released.deliveries.every((x) => x.acknowledged_at)) && !ready.length) done.push("Every released package is acknowledged at its latest version");
    if ((d.blocks || []).length && !cands.length) done.push("No candidate is awaiting review");
  } else {
    for (const p of myCasePackages()) {
      if (p.stale) add("warn", `Your package is under reassessment`, "work", "#v-worklist", "Direct communication required");
      else if (!p.delivery.acknowledged_at) add(p.delivery.overdue ? "bad" : "gold", `Acknowledge version ${p.version_no}`, "work", `[data-a="ack"]`, p.delivery.overdue ? "Acknowledgement overdue" : (p.diff && p.diff.length ? `${p.diff.length} change${p.diff.length > 1 ? "s" : ""} since the previous version` : "Available in your worklist"));
      else done.push(`Version ${p.version_no} acknowledged at ${hhmm(p.delivery.acknowledged_at)}`);
    }
  }
  for (const o of (S.roles.includes("coordinator") || isRef()) ? d.worklist.overdue : []) add("bad", `${ROLE_LABEL[o.recipient_role] || o.recipient_role} acknowledgement overdue`, isRef() ? "packages" : "work", "#v-overdue", `Due ${hhmm(o.due_at)}. ${who(o.user_id)}`);
  for (const t of myOpenTasks()) add("idle", taskText(t.title), isRef() ? "packages" : "work", "#v-tasks", taskText(t.status));
  return `<section class="side-sec" aria-labelledby="attn-h"><h2 id="attn-h" class="side-h">Needs your attention</h2>
    ${items.length ? `<ul class="attn">${items.map((x) => `<li><button class="attn-item k-${x.kind}" data-a="goto" data-tab="${x.tab}" ${x.focus ? `data-focus="${esc(x.focus)}"` : ""}>
      <span class="attn-mark" aria-hidden="true"></span><span><span class="attn-text">${esc(x.text)}</span>${x.sub ? `<span class="attn-sub">${esc(x.sub)}</span>` : ""}</span></button></li>`).join("")}</ul>`
      : `<p class="quiet">Nothing needs your attention right now.</p>`}
    ${done.length ? `<ul class="done-list">${done.map((t) => `<li>${ICON.check}<span>${esc(t)}</span></li>`).join("")}</ul>` : ""}</section>`;
}

// ---------- referrer: capture and review ----------
function currentSource() { const s = S.data.sources || []; return s.length ? s[s.length - 1] : null; }
export function captureHtml() {
  const has = !!currentSource();
  const body = `<label class="field" for="cap">Dictated or typed summary (synthetic data only)</label>
    <textarea id="cap" placeholder="Paste or dictate the synthetic summary here"></textarea>
    <div class="cap-actions"><p class="hint">Extraction only proposes candidates. Nothing is reviewed or released without you.</p>
      <div class="btn-row">${S.me.demo_mode ? `<button data-a="load-summary" class="btn ghost">Load synthetic summary</button>` : ""}<button class="btn primary" data-a="capture">Capture and propose</button></div></div>`;
  return has ? `<details class="capture"><summary><span class="sum-title">Capture another summary</span><span class="hint">The current source is shown below.</span></summary><div class="capture-body">${body}</div></details>`
    : `<section class="capture open" aria-labelledby="cap-h"><h2 id="cap-h" class="sec-h">Capture once</h2>${body}</section>`;
}
export function sourceHtml() {
  const src = currentSource();
  if (!src) return `<section class="pane source-pane"><h2 class="sec-h">Source</h2><p class="quiet">No source captured yet. Capture a summary to begin.</p></section>`;
  const blocks = (S.data.blocks || []).filter((b) => b.source_id === src.id && b.span_start != null && b.span_start >= 0 && !["rejected", "superseded"].includes(b.state));
  const spans = blocks.map((b) => [b.span_start, b.span_end, b.rev_id, b.state]).sort((a, b) => a[0] - b[0]);
  let html = "", pos = 0;
  for (const [s, e, id, st] of spans) { if (s < pos) continue; html += esc(src.content.slice(pos, s)) + `<mark class="m-${st}${id === S.selCand ? " focus" : ""}" data-rev="${id}">${esc(src.content.slice(s, e))}</mark>`; pos = e; }
  html += esc(src.content.slice(pos));
  return `<section class="pane source-pane" aria-labelledby="src-h"><div class="pane-head"><h2 id="src-h" class="sec-h">Source</h2>
      <span class="meta"><span class="mono">${esc(src.id)}</span> SHA-256 <span class="mono" title="${esc(src.sha256)}">${esc(hash(src.sha256, 12))}</span></span></div>
    <div class="source-text" tabindex="0" aria-label="Source text">${html}</div>
    <p class="hint">Underlined text supports a candidate or a reviewed value; the selected candidate is filled. The hash shows these bytes were stored, nothing more.</p></section>`;
}
function checkPill(b) {
  if (b.method === "manual") return pill("Manual entry by " + who(b.created_by), "idle");
  return b.checks.passed ? pill("Text found in source", "ok") : pill("Text not found in source", "bad");
}
export function candsHtml() {
  const blocks = S.data.blocks || [];
  const cands = blocks.filter((b) => b.state === "candidate")
    .sort((x, y) => Number(x.checks.passed || x.method === "manual") - Number(y.checks.passed || y.method === "manual"));
  const reviewed = blocks.filter((b) => ["reviewed", "disputed"].includes(b.state)).length;
  const total = reviewed + cands.length;
  const allow = new Set(S.data.case.bulk_accept_allowlist || []);
  const bulkable = cands.filter((b) => b.method !== "manual" && b.checks.passed && allow.has(b.property)).length;
  const pct = total ? Math.round((reviewed / total) * 100) : 0;
  return `<section class="pane cands-pane" aria-labelledby="cand-h">
    <div class="pane-head"><h2 id="cand-h" class="sec-h">Candidates</h2><span class="meta">${cands.length} awaiting review</span></div>
    <div class="progress" role="img" aria-label="${reviewed} of ${total} values reviewed"><span style="width:${pct}%"></span></div>
    <p class="progress-label">${reviewed} of ${total} values reviewed</p>
    <p class="hint">"Text found in source" means the value appears in the quoted span. It is not a check of meaning and does not mean the value is correct: negation, timing and attribution still need your review. Clinical and identity values are confirmed one at a time.</p>
    <div class="admin-bulk" role="group" aria-labelledby="bulk-h">
      <div><h3 id="bulk-h" class="admin-h">Administrative fields only</h3>
      <p class="hint">Covers only ${esc([...allow].map(PROP_LABEL).join(", ") || "none")}, and only where text is found in source.</p></div>
      <button class="btn" data-a="accept-all" ${bulkable ? "" : "disabled"}>Accept low risk administrative fields only (${bulkable})</button></div>
    ${cands.length ? `<p class="kbd-hint">Keyboard: J and K or the arrow keys move between candidates. Enter confirms the focused candidate only.</p>` : ""}
    <ul class="cand-list" aria-label="Candidates awaiting review">${cands.map((b) => {
      const ok = b.checks.passed || b.method === "manual", admin = allow.has(b.property);
      return `<li class="cand${b.rev_id === S.selCand ? " sel" : ""}${ok ? "" : " unsupported"}" tabindex="0" data-sel="${b.rev_id}" data-focus-key="c-${b.rev_id}"
        aria-label="${esc(PROP_LABEL(b.property))}${b.item ? " " + esc(b.item) : ""}: ${esc(b.value_text)} ${esc(b.unit_text)}. ${ok ? (b.method === "manual" ? "Manual entry" : "Text found in source") : "Text not found in source"}">
        <div class="cand-top"><span class="cand-prop">${esc(PROP_LABEL(b.property))}${itemTxt(b)}</span>${checkPill(b)}</div>
        <div class="cand-val">${esc(b.value_text)}${b.unit_text ? ` <span class="unit">${esc(b.unit_text)}</span>` : ""}</div>
        <div class="cand-meta"><span>Origin: ${esc(b.origin)}</span>${b.supersedes_rev ? `<span>Proposed correction of <span class="mono">${esc(b.supersedes_rev)}</span></span>` : ""}${(b.uncertainty || b.checks.uncertainty) ? `<span class="uncert">Uncertainty: ${esc(b.uncertainty || b.checks.uncertainty)}</span>` : ""}</div>
        ${!ok ? `<p class="cand-fail">${ICON.alert}<span>Failed: ${esc(b.checks.checks.filter((c) => !c.passed).map((c) => CHECK_LABEL[c.name] || c.name.replace(/_/g, " ")).join("; "))}. Held back: enter a manual value or reject.</span></p>` : ""}
        ${admin || !ok ? "" : `<p class="cand-guide">Confirm the meaning, not just the words: check negation, timing and attribution.</p>`}
        <div class="cand-actions">${admin
          ? `<button class="btn" data-primary data-a="accept" data-rev="${b.rev_id}" ${ok ? "" : "disabled"}>Accept</button>`
          : `<button class="btn primary" data-primary data-a="confirm" data-rev="${b.rev_id}" ${ok ? "" : "disabled"}>Confirm value</button>`}
          <button class="btn ghost" data-a="edit" data-rev="${b.rev_id}">Enter manual value</button><button class="btn ghost danger" data-a="reject" data-rev="${b.rev_id}">Reject</button></div></li>`;
    }).join("")}</ul>
    ${cands.length ? "" : `<p class="quiet empty-cands">${ICON.check} No candidates awaiting review.</p>`}
    <div class="pane-foot"><button class="btn ghost" data-a="add-manual">Add a value manually</button></div></section>`;
}
export function reviewedHtml() {
  const all = S.data.blocks || [];
  const states = S.showHistory ? ["reviewed", "disputed", "superseded", "rejected"] : ["reviewed", "disputed"];
  const rows = all.filter((b) => states.includes(b.state));
  const hidden = all.filter((b) => ["superseded", "rejected"].includes(b.state)).length;
  return `<section class="pane reviewed" aria-labelledby="rev-h"><div class="pane-head"><h2 id="rev-h" class="sec-h">Reviewed information</h2>
      <span class="meta">${all.filter((b) => ["reviewed", "disputed"].includes(b.state)).length} values. Dispute or correct any value.</span>
      ${hidden ? `<button class="btn link" data-a="toggle-history" aria-pressed="${S.showHistory}">${S.showHistory ? "Hide" : "Show"} superseded and rejected (${hidden})</button>` : ""}</div>
    <table class="tbl rtable"><thead><tr><th scope="col">Information</th><th scope="col">Value, as recorded</th><th scope="col">State</th><th scope="col">Origin</th><th scope="col">Reviewed by</th><th scope="col"><span class="sr">Actions</span></th></tr></thead><tbody>
    ${rows.map((b) => `<tr class="r-${b.state}"><td data-label="Information">${esc(PROP_LABEL(b.property))}${itemTxt(b)}</td>
      <td data-label="Value" class="val">${esc(b.value_text)} ${esc(b.unit_text)}</td>
      <td data-label="State">${pill(stateText(b.state), stateKind(b.state))}${b.disputes.length ? `<div class="sub">${esc(who(b.disputes[b.disputes.length - 1].by_user))}: ${esc(b.disputes[b.disputes.length - 1].reason)}</div>` : ""}</td>
      <td data-label="Origin" class="sub">${esc(b.origin)}</td><td data-label="Reviewed by" class="sub">${esc(who(b.reviewed_by))}${b.reviewed_at ? ` at ${esc(hhmm(b.reviewed_at))}` : ""}</td>
      <td class="acts">${["reviewed", "disputed"].includes(b.state) ? `<button class="btn sm" data-a="correct" data-rev="${b.rev_id}" aria-label="Correct ${esc(PROP_LABEL(b.property))} ${esc(b.item)}">Correct</button>` : ""}${b.state === "reviewed" ? `<button class="btn sm ghost" data-a="dispute" data-rev="${b.rev_id}" aria-label="Dispute ${esc(PROP_LABEL(b.property))} ${esc(b.item)}">Dispute</button>` : ""}</td></tr>`).join("")}
    </tbody></table>${rows.length ? "" : `<p class="quiet">Nothing reviewed yet.</p>`}</section>`;
}

// ---------- fields, diffs, exceptions ----------
function fieldsHtml(content, shared) {
  return `<dl class="fields">${content.fields.map((f) => `<div class="f-row${shared && !shared.has(f.property) ? " specific" : ""}"><dt>${esc(PROP_LABEL(f.property))}${f.consequence === "administrative" ? ` <span class="tag">admin</span>` : ""}${shared && !shared.has(f.property) ? ` <span class="tag t-gold">this recipient only</span>` : ""}</dt><dd>${f.entries.length
    ? f.entries.map((e) => `<div class="f-val">${e.item && !String(e.value_text).toLowerCase().startsWith(String(e.item).toLowerCase()) ? `<span class="item">${esc(e.item)}</span> ` : ""}${esc(e.value_text)} ${esc(e.unit_text)}${e.state === "disputed" ? " " + pill("Disputed, last known value", "warn") : ""}
      ${S.acts.has("dispute") && e.state === "reviewed" && !isRef() ? `<button class="btn link sm" data-a="dispute" data-rev="${e.rev_id}" aria-label="Dispute ${esc(PROP_LABEL(f.property))} ${esc(e.item)}">Dispute</button>` : ""}</div>`).join("")
    : (content.missing.includes(f.property) ? pill("Missing, required", "bad") : `<span class="quiet">Not provided</span>`)}</dd></div>`).join("")}</dl>
    ${content.withheld_by_policy && content.withheld_by_policy.length ? `<p class="hint">Withheld by policy: ${esc(content.withheld_by_policy.map(PROP_LABEL).join(", "))}</p>` : ""}`;
}
function diffHtml(diff, title = "Changed since the previous released version") {
  if (!diff || !diff.length) return "";
  const fmt = (e) => `${e.item && !String(e.value_text).toLowerCase().startsWith(String(e.item).toLowerCase()) ? e.item + ": " : ""}${e.value_text} ${e.unit_text}`.trim() + (e.state === "disputed" ? " (disputed)" : "");
  const line = (x) => {
    const b = x.before ? x.before.entries.map(fmt) : [], a = x.after ? x.after.entries.map(fmt) : [];
    const gone = b.filter((v) => !a.includes(v)), added = a.filter((v) => !b.includes(v));
    const del = gone.length ? gone.join("; ") : (x.before && x.before.missing ? "missing" : "");
    const add = added.length ? added.join("; ") : (x.after && x.after.withheld ? "withheld by policy" : x.after && x.after.missing ? "missing" : (x.after && x.after.exceptions.length ? x.after.exceptions.join(", ") : ""));
    return `<li><span class="d-prop">${esc(PROP_LABEL(x.property))}</span>${del ? `<del>${esc(del)}</del><span class="d-arrow" aria-label="changed to">to</span>` : ""}<ins>${esc(add || "unchanged value, status changed")}</ins></li>`;
  };
  return `<div class="note n-warn"><p class="note-h">${esc(title)}</p><ul class="diff">${diff.map(line).join("")}</ul></div>`;
}
function excHtml(ex) {
  if (!ex || !ex.length) return "";
  return `<div class="note n-bad"><p class="note-h">Exceptions</p><ul class="plain">${ex.map((e) => `<li>${esc(EXC_LABEL[e.kind] || e.kind)}: ${esc(PROP_LABEL(e.property))}${e.item ? ` (${esc(e.item)})` : ""}</li>`).join("")}</ul></div>`;
}

// ---------- packages and release ----------
export function packagesHtml() {
  const P = S.data.packages, pk = sortPk(P.packages);
  const contentOf = (p) => (p.draft || p.released || {}).content;
  const props = pk.map((p) => new Set((contentOf(p)?.fields || []).map((f) => f.property)));
  const shared = new Set(props.length ? [...props[0]].filter((x) => props.every((s) => s.has(x))) : []);
  const reviewedN = (S.data.blocks || []).filter((b) => b.state === "reviewed").length;
  const src = currentSource();
  const ready = pk.filter((p) => p.draft && !p.draft.release_blockers.length);
  const cols = pk.map((p) => {
    const r = p.released, d = p.draft, c = contentOf(p);
    const own = c ? c.fields.filter((f) => !shared.has(f.property)).map((f) => PROP_LABEL(f.property)) : [];
    const status = r ? (r.stale ? pill(`Version ${r.version_no} stale`, "warn") : d ? pill(`Version ${r.version_no} released, draft ${d.version_no} pending`, "gold") : pill(`Version ${r.version_no} released, current`, "ok")) : d ? pill("Not released", "muted") : pill("No draft", "muted");
    return `<article class="pkg${r && r.stale ? " is-stale" : ""}" id="pk-${p.recipient_role}" tabindex="-1" aria-labelledby="pkh-${p.recipient_role}">
      <header class="pkg-head"><h3 id="pkh-${p.recipient_role}">${esc(ROLE_LABEL[p.recipient_role])}</h3>${status}</header>
      <p class="pkg-own"><span class="k">Beyond the shared fields</span> ${own.length ? esc(own.join(", ")) : "Nothing beyond the shared fields"}</p>
      ${r ? `<div class="pkg-sec"><p class="pkg-k">Released version ${r.version_no} <span class="mono" title="${esc(r.content_hash)}">${esc(hash(r.content_hash, 10))}</span></p>
        ${r.stale ? `<div class="note n-warn"><p class="note-h">Stale: ${esc(r.stale_reason)}</p><p>Direct communication required. Use the existing escalation process.</p></div>` : ""}
        <ul class="deliv">${r.deliveries.map((x) => `<li><span class="who">${esc(who(x.user_id))}</span>${deliveryPill(x)}${x.failed_at ? `<button class="btn sm" data-a="redeliver" data-rev="${r.rev_id}" data-user="${x.user_id}">Retry delivery</button>` : ""}</li>`).join("")}</ul>
        <button class="btn link sm" data-a="receipt" data-rev="${r.rev_id}">Open receipt for version ${r.version_no}</button></div>` : ""}
      ${d ? `<div class="pkg-sec draft"><div class="pkg-row"><p class="pkg-k">Draft version ${d.version_no}</p>${d.release_blockers.length ? pill("Cannot be released yet", "bad") : pill("Ready for authorised release", "gold")}</div>
        ${d.release_blockers.length ? `<p class="hint">${esc(d.release_blockers.join("; "))}</p>` : ""}
        ${d.missing.length ? `<p class="miss">Missing: ${d.missing.map((m) => pill(PROP_LABEL(m), "bad")).join(" ")}</p>` : ""}
        ${excHtml(d.exceptions)}${diffHtml(d.diff_from_released)}
        <label class="check pick"><input type="checkbox" data-pick="${d.rev_id}" data-hash="${d.content_hash}" ${d.release_blockers.length ? "disabled" : "checked"}><span>Include in release</span></label></div>`
        : `<p class="hint pkg-sec">No pending draft. The released version is current.</p>`}
      ${c ? `<details class="pkg-content"><summary>Contents, ${c.fields.length} fields</summary>${fieldsHtml(c, shared)}</details>` : ""}
    </article>`;
  }).join("");
  return `<section class="compiler" aria-labelledby="comp-h">
    <div class="pane-head"><h2 id="comp-h" class="sec-h">One record, three packages</h2><span class="meta">Each recipient receives only the fields its template reads.</span></div>
    <div class="comp-source">
      <div class="comp-node"><span class="comp-k">Reviewed record</span><span class="comp-v">${reviewedN} reviewed values${src ? ` from source <span class="mono">${esc(src.id)}</span>` : ""}</span></div>
      <p class="comp-shared"><span class="k">Shared by all ${pk.length}</span> ${esc([...shared].map(PROP_LABEL).join(", ") || "none")}</p>
      ${P.consolidated_missing.length ? `<div class="note n-bad comp-missing"><p class="note-h">Missing information, listed once</p><ul class="plain">${P.consolidated_missing.map((m) => `<li><strong>${esc(PROP_LABEL(m.property))}</strong>, needed by ${esc(m.roles.map((r) => ROLE_LABEL[r]).join(" and "))}</li>`).join("")}</ul></div>`
        : `<p class="comp-ok">${ICON.check} Nothing required is missing from the current drafts.</p>`}
    </div>
    <div class="comp-wires" aria-hidden="true"><span></span><span></span><span></span></div>
    <div class="pkg-cols">${cols}</div>
    <div class="release-bar${ready.length ? "" : " idle"}" id="release-bar" tabindex="-1"><div class="rb-text"><p class="rb-title">Release ${ready.length ? `${ready.length} ticked draft${ready.length > 1 ? "s" : ""}` : ""}</p><p class="hint">One action, each draft bound to its content hash. Recipients then see "Available in worklist". Release readiness is not clinical completeness, and release does not mean opened, acknowledged or accepted.</p></div>
      <button class="btn primary lg" data-a="release" ${ready.length ? "" : "disabled"}>Release ticked drafts</button></div>
  </section>`;
}
export function overdueHtml() {
  const o = S.data.worklist.overdue;
  return `<section class="pane" id="overdue-sec" aria-labelledby="ov-h"><h2 id="ov-h" class="sec-h sm">Outstanding acknowledgements</h2>${o.length ? `<ul class="plain rows">${o.map((x) => `<li class="row-bad">${ICON.alert}<span><strong>${esc(ROLE_LABEL[x.recipient_role] || x.recipient_role)}</strong>: ${esc(x.label)}. Due ${esc(hhmm(x.due_at))}. Recipient ${esc(who(x.user_id))}.</span></li>`).join("")}</ul>`
    : `<p class="quiet">No acknowledgement is overdue.</p>`}</section>`;
}
export function tasksHtml() {
  const me = S.me.id;
  const t = S.data.tasks.filter((x) => !x.completed_at && (isRef() || x.owner_user_id === me || x.assigned_by === me || (!x.owner_user_id && S.roles.includes(x.owner_role))));
  // Retrieval and receiving teams only see the Tasks block when there is something in it.
  if (!t.length && !isRef() && !S.roles.includes("coordinator")) return "";
  return `<section class="pane" aria-labelledby="task-h"><div class="pane-head"><h2 id="task-h" class="sec-h sm">Tasks</h2><button class="btn ghost sm" data-a="new-task">Assign a task</button></div>
    <p class="hint">A task nobody has accepted stays with the person or rule that assigned it. CONTINUUM never assigns clinical responsibility.</p>
    ${t.length ? `<ul class="tasks">${t.map((x) => {
      const mine = x.owner_user_id === me || (!x.owner_user_id && S.roles.includes(x.owner_role));
      return `<li class="task"><div class="task-top"><span class="task-title">${esc(taskText(x.title))}</span>${pill(taskText(x.status), x.accepted_at ? "idle" : x.declined_at ? "warn" : "gold")}</div>
      <p class="sub">For ${esc(x.owner_user_id ? who(x.owner_user_id) : ROLE_LABEL[x.owner_role] || x.owner_role)}. Assigned by ${esc(who(x.assigned_by))} at ${esc(hhmm(x.assigned_at))}.</p>
      ${mine ? `<div class="btn-row">${!x.accepted_at && !x.declined_at ? `<button class="btn sm" data-a="task" data-op="accept" data-id="${x.id}">Accept task</button><button class="btn sm ghost" data-a="task" data-op="decline" data-id="${x.id}">Decline</button>` : ""}
        ${x.accepted_at ? `<button class="btn sm" data-a="task" data-op="complete" data-id="${x.id}">Mark task completed</button>` : ""}</div>` : ""}</li>`;
    }).join("")}</ul>` : `<p class="quiet">No open tasks.</p>`}</section>`;
}

// ---------- recipients ----------
const valOf = (c, prop) => {
  const f = (c?.fields || []).find((x) => x.property === prop);
  return f && f.entries.length ? f.entries.map((e) => `${e.value_text} ${e.unit_text}`.trim()).join("; ") : "";
};
const inTemplate = (c, prop) => (c?.fields || []).some((x) => x.property === prop);
function changeLines(diff) {
  const fmt = (e) => `${e.value_text} ${e.unit_text}`.trim();
  return (diff || []).map((x) => {
    const b = x.before ? x.before.entries.map(fmt) : [], a = x.after ? x.after.entries.map(fmt) : [];
    const added = a.filter((v) => !b.includes(v)), gone = b.filter((v) => !a.includes(v));
    return { prop: PROP_LABEL(x.property), now: added.join("; ") || (x.after && x.after.missing ? "now missing" : "status changed"), was: gone.join("; ") };
  });
}
function glanceCard(kind, label, value, extra = "") {
  return `<div class="gl-card gl-${kind}"><span class="gl-ic">${kind === "ok" ? ICON.check : ICON.alert}</span><div><p class="gl-label">${esc(label)}</p><p class="gl-value">${value}</p>${extra}</div></div>`;
}
// Wide screens only: a quiet row of the practical facts a receiving team asks about next.
function factsHtml(c) {
  const facts = [["weight", "Weight"], ["access", "Access"], ["pending_results", "Pending results"]]
    .filter(([k]) => inTemplate(c, k)).map(([k, l]) => [l, valOf(c, k) || "Not provided"]);
  if (!facts.length) return "";
  return `<dl class="gl-facts">${facts.map(([l, v]) => `<div class="gl-fact"><dt>${esc(l)}</dt><dd>${esc(v)}</dd></div>`).join("")}</dl>`;
}
function glanceHtml(p) {
  const c = p.content, dl = p.delivery;
  const who = [cap(valOf(c, "sex")), valOf(c, "age")].filter(Boolean).join(", ") || "Incoming patient";
  const why = valOf(c, "clinician_impression") || valOf(c, "reason_for_transfer");
  const cards = [];
  if (p.stale) cards.push(glanceCard("warn", "Under reassessment", esc(p.stale_reason), `<p class="gl-note">Direct communication required.</p>`));
  if (inTemplate(c, "allergy")) {
    const al = valOf(c, "allergy");
    cards.push(glanceCard("bad", "Allergy", al ? esc(al) : "Not provided. Confirm directly."));
  }
  for (const ch of changeLines(p.diff)) cards.push(glanceCard("warn", `Changed: ${ch.prop}`, `${esc(ch.now)}${ch.was ? ` <del>${esc(ch.was)}</del>` : ""}`));
  const action = dl.acknowledged_at
    ? `<p class="gl-done">${ICON.check}<span>${esc(`Acknowledged version ${p.version_no} at ${hhmm(dl.acknowledged_at)}`)}</span></p>`
    : `<button class="btn primary gl-btn" data-a="ack" data-rev="${p.rev_id}" data-hash="${p.content_hash}" ${p.stale ? "disabled title='A corrected version is being prepared'" : ""}>Acknowledge version ${p.version_no}</button>
      ${p.stale ? "" : `<div class="gl-swipe" role="button" tabindex="0" data-rev="${p.rev_id}" data-hash="${p.content_hash}" aria-label="Acknowledge version ${p.version_no}. Swipe up, or press Enter.">
        <span class="gl-swipe-knob" aria-hidden="true"><svg viewBox="0 0 16 16" class="ic"><path d="M4 9.5l4-4 4 4" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg></span>
        <span class="gl-swipe-text">Swipe up to acknowledge version ${p.version_no}</span></div>`}`;
  return `<div class="glance">
    <p class="gl-eyebrow"><span>${esc(String(S.data.case.subject_label))}</span><span class="gl-dot" aria-hidden="true"></span><span>${esc(ROLE_LABEL[p.recipient_role])} handover</span>${dl.overdue && !dl.acknowledged_at ? `<span class="gl-overdue">Overdue</span>` : ""}</p>
    <h2 class="gl-who" id="wl-${p.rev_id}">${esc(who)}</h2>
    ${why ? `<p class="gl-why">${esc(why)}</p>` : ""}
    ${cards.length ? `<div class="gl-cards">${cards.join("")}</div>` : ""}
    ${factsHtml(c)}
    <div class="gl-foot">${action}
      <button class="btn ghost gl-more" data-a="toggle-more" aria-expanded="${S.wlMore ? "true" : "false"}">${S.wlMore ? "Hide full details" : "Full details"}</button></div>
  </div>`;
}
export function worklistHtml() {
  const items = myCasePackages();
  if (!items.length) return `<section class="pane empty"><h2 class="sec-h">Worklist</h2><p class="quiet">Nothing is available in your worklist for this case yet. It appears here once the referring clinician releases your package.</p></section>`;
  return items.map((p) => `<section class="wl${p.stale ? " is-stale" : ""}" aria-labelledby="wl-${p.rev_id}">${glanceHtml(p)}${S.wlMore ? fullDetailsHtml(p) : ""}</section>`).join("");
}
function fullDetailsHtml(p) {
  const d = S.data;
  return `<div class="wl-full">
    <p class="meta">Transfer case <span class="mono">${esc(d.case.id)}</span>. Policy ${esc(d.case.policy.name.replace(/_/g, " "))}, version ${d.case.policy.version}.</p>
    ${stepsHtml()}
    ${attsHtml()}
    <section class="wl-pkg">
    <header class="wl-head"><div><h2 class="sec-h">${esc(ROLE_LABEL[p.recipient_role])} package</h2>
      <p class="meta">Version ${p.version_no}${p.diff && p.diff.length ? `, replaces version ${p.version_no - 1}` : ""}. Content hash <span class="mono" title="${esc(p.content_hash)}">${esc(hash(p.content_hash, 10))}</span></p></div>${deliveryPill(p.delivery)}</header>
    ${p.stale ? `<div class="note n-warn"><p class="note-h">Under reassessment: ${esc(p.stale_reason)}</p><p>Last known values are shown below. Direct communication required. Use the existing escalation process.</p></div>` : ""}
    ${diffHtml(p.diff, `Changes since version ${p.version_no - 1}`)}${excHtml(p.exceptions)}
    <div class="wl-actions"><p class="hint">Acknowledging records that you have seen this exact version. It is not clinical acceptance or transfer of care.</p>
      <div class="btn-row"><button class="btn ghost" data-a="receipt" data-rev="${p.rev_id}">Receipt</button>
      ${!p.delivery.opened_at ? `<button class="btn" data-a="open" data-rev="${p.rev_id}">Mark opened</button>` : ""}
      </div></div>
    <h3 class="sec-h sm wl-fields-h">Package contents</h3>
    ${fieldsHtml(p.content)}
  </section></div>`;
}

// ---------- receipt and audit ----------
function receiptChoices() {
  if (isRef()) return sortPk(S.data.packages.packages).filter((p) => p.released).map((p) => ({ rev: p.released.rev_id, label: `${ROLE_LABEL[p.recipient_role]}, version ${p.released.version_no}` }));
  return myCasePackages().map((p) => ({ rev: p.rev_id, label: `${ROLE_LABEL[p.recipient_role]}, version ${p.version_no}` }));
}
function receiptAcks(r) {
  if (isRef()) { const p = S.data.packages.packages.find((x) => x.released && x.released.rev_id === r.package_rev); return p ? p.released.deliveries.map((x) => ({ ...x, name: who(x.user_id) })) : null; }
  const p = myCasePackages().find((x) => x.rev_id === r.package_rev); return p ? [{ ...p.delivery, name: shortName(S.me.name) }] : null;
}
export function receiptHtml() {
  const r = S.receipt, ch = receiptChoices();
  const picker = ch.length ? `<div class="rc-pick" role="group" aria-label="Choose a receipt">${ch.map((c) => `<button class="btn sm ${S.receiptRev === c.rev ? "on" : "ghost"}" data-a="receipt" data-rev="${c.rev}" aria-pressed="${S.receiptRev === c.rev}">${esc(c.label)}</button>`).join("")}</div>` : "";
  if (!r) return `<section class="pane receipt" aria-labelledby="rc-h"><h2 id="rc-h" class="sec-h">Evidence receipt</h2>
    <p class="quiet">${ch.length ? "Choose a released package to see where each value came from, who reviewed it and which checks ran." : "No package has been released yet, so there is no receipt to show."}</p>${picker}</section>`;
  const acks = receiptAcks(r);
  return `<section class="pane receipt" aria-labelledby="rc-h">
    <div class="pane-head"><h2 id="rc-h" class="sec-h">Evidence receipt</h2>${picker}</div>
    <p class="rc-title">${esc(ROLE_LABEL[r.recipient_role])} package, version ${r.version_no}. ${pill(r.status, /current/i.test(r.status) ? "ok" : /stale|superseded/i.test(r.status) ? "warn" : "muted")}</p>
    <dl class="kv">
      <div><dt>Release</dt><dd>${r.release ? `Released by ${esc(who(r.release.actor))} at ${esc(when(r.release.at))} <span class="mono">${esc(r.release.ref)}</span>` : "Not released"}</dd></div>
      <div><dt>Supersedes</dt><dd>${r.supersedes ? `<span class="mono">${esc(r.supersedes)}</span>` : "Nothing, first version"}</dd></div>
      <div><dt>Acknowledgements</dt><dd>${acks && acks.length ? acks.map((x) => `<div>${esc(x.name)}: ${x.acknowledged_at ? `acknowledged this version at ${esc(hhmm(x.acknowledged_at))}` : esc(x.label || "not acknowledged")}${x.overdue ? ", overdue" : ""}</div>`).join("") : "Not shown to your role"}</dd></div>
      <div><dt>Missing</dt><dd>${esc(r.missing.map(PROP_LABEL).join(", ") || "None")}</dd></div>
      <div><dt>Exceptions</dt><dd>${esc(r.exceptions.map((e) => (EXC_LABEL[e.kind] || e.kind) + ", " + PROP_LABEL(e.property)).join("; ") || "None")}</dd></div>
      <div><dt>Template</dt><dd>${esc(r.template.name.replace(/_/g, " "))}, version ${r.template.version} <span class="mono">${esc(hash(r.template.sha256, 12))}</span></dd></div>
      <div><dt>Policy</dt><dd>${esc(r.policy.name.replace(/_/g, " "))}, version ${r.policy.version} <span class="mono">${esc(hash(r.policy.sha256, 12))}</span></dd></div>
      <div><dt>Content hash</dt><dd class="mono wrap">${esc(r.content_hash)}</dd></div>
      <div><dt>Fingerprint</dt><dd class="mono wrap">${esc(r.fingerprint)}</dd></div>
    </dl>
    <h3 class="sec-h sm">Where each value came from</h3>
    <ol class="lineage">${r.blocks.map((b) => `<li class="lin">
      <div class="lin-head"><span class="lin-prop">${esc(PROP_LABEL(b.property))}${itemTxt(b)}</span>${pill(stateText(b.state), stateKind(b.state))}</div>
      ${b.quoted_span ? `<blockquote class="passage">${esc(b.quoted_span)}</blockquote><p class="sub">Source <span class="mono">${esc(b.source_id)}</span>, characters ${b.span[0]} to ${b.span[1]}, SHA-256 <span class="mono">${esc(hash(b.source_sha256, 12))}</span></p>` : `<p class="passage manual">Manual entry, no source passage.</p>`}
      <p class="sub">${esc(b.origin)}. Reviewed by ${esc(who(b.reviewed_by) || "nobody yet")}${b.reviewed_at ? ` at ${esc(when(b.reviewed_at))}` : ""}.${b.supersedes_rev ? ` Supersedes <span class="mono">${esc(b.supersedes_rev)}</span>.` : ""} <span class="mono">${esc(b.rev_id)}</span></p>
      ${b.checks.checks && b.checks.checks.length ? `<ul class="checks" aria-label="Checks performed">${b.checks.checks.map((c) => `<li class="${c.passed ? "c-ok" : "c-bad"}">${c.passed ? ICON.check : ICON.cross}<span>${esc(CHECK_LABEL[c.name] || c.name.replace(/_/g, " "))}: ${c.passed ? "passed" : "failed"}</span></li>`).join("")}</ul>
        <p class="sub">Overall: ${b.checks.passed ? "Text found in source" : "Text not found in source"}. Not a check of meaning.</p>` : (b.checks.note ? `<p class="sub">${esc(b.checks.note)}</p>` : "")}
    </li>`).join("")}</ol>
    <p class="rc-foot">${esc(r.footer)}</p></section>`;
}
const ACTION_TEXT = (a) => cap(String(a).replace(/[._]/g, " "));
export function auditHtml() {
  if (!S.acts.has("view_audit")) return "";
  const rows = S.audit || [];
  return `<section class="pane audit" aria-labelledby="au-h"><div class="pane-head"><h2 id="au-h" class="sec-h">Audit trail</h2>
      <div class="btn-row"><button class="btn ghost sm" data-a="load-audit">${S.audit ? "Refresh audit" : "Load audit"}</button><button class="btn sm" data-a="verify">Verify hash chain</button></div></div>
    ${S.verify ? (S.verify.ok ? `<div class="note n-ok"><p class="note-h">${ICON.check} Hash chain intact over ${S.verify.checked} events</p><p>The log has not been altered since each event was written. This does not show that the information is true.</p></div>`
      : `<div class="note n-bad"><p class="note-h">Hash chain broken at event ${S.verify.broken_at}</p><p>${esc(S.verify.reason)}</p></div>`) : ""}
    <p class="hint">Identifiers and actions only, oldest first. No clinical text is written to the audit log.${rows.length ? ` ${rows.length} events.` : ""}</p>
    ${rows.length ? `<ol class="timeline">${rows.map((a) => `<li><span class="t-time">${esc(hhmm(a.ts))}</span><span class="t-dot" aria-hidden="true"></span><span class="t-body"><span class="t-act">${esc(ACTION_TEXT(a.action))}</span>
      <span class="t-meta">${esc(who(a.actor))}${a.object_ref ? ` <span class="mono">${esc(a.object_ref)}</span>` : ""}${a.detail && a.detail.demo_control ? " (demo control)" : ""}</span></span></li>`).join("")}</ol>` : `<p class="quiet">Loading the audit trail.</p>`}</section>`;
}
