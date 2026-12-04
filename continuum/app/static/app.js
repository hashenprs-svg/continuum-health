// CONTINUUM Transfer interface. Plain ES module, no build step, no network beyond this server.
// Refreshes every 2 seconds by polling. NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY.

const S = { me: null, caseId: null, tab: "work", data: {}, rendered: {}, selCand: null, receipt: null, changeId: null, audit: null, verify: null };
const $ = (sel) => document.querySelector(sel);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const ROLE_LABEL = { referrer: "Referring clinician", coordinator: "Transfer coordinator", retrieval: "Retrieval team", receiving: "Receiving team" };
const PROP_LABEL = (p) => p.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());

async function api(path, opts = {}) {
  const res = await fetch(path, { method: opts.method || "GET", headers: { "content-type": "application/json" }, credentials: "same-origin",
    body: opts.body ? JSON.stringify(opts.body) : undefined });
  let data = null;
  try { data = await res.json(); } catch { data = null; }
  if (!res.ok) { const err = new Error((data && (Array.isArray(data.detail) ? data.detail.join("; ") : data.detail)) || res.statusText); err.status = res.status; throw err; }
  return data;
}
function toast(msg, err = false) {
  const t = $("#toast"); t.textContent = msg; t.className = "toast" + (err ? " err" : ""); t.hidden = false;
  clearTimeout(toast.h); toast.h = setTimeout(() => (t.hidden = true), err ? 7000 : 3500);
}
async function act(fn, ok) {
  try { const r = await fn(); if (ok) toast(typeof ok === "function" ? ok(r) : ok); await refresh(true); return r; }
  catch (e) { toast(`${e.status || ""} ${e.message}`.trim(), true); return null; }
}
function dialog(title, help, fields) {
  return new Promise((resolve) => {
    const d = $("#dlg"); $("#dlg-title").textContent = title; $("#dlg-help").textContent = help || "";
    $("#dlg-body").innerHTML = fields.map((f) => `<label for="f-${f.name}">${esc(f.label)}</label>` +
      (f.type === "textarea" ? `<textarea id="f-${f.name}" name="${f.name}">${esc(f.value || "")}</textarea>`
        : f.type === "checkbox" ? `<input type="checkbox" id="f-${f.name}" name="${f.name}" ${f.value ? "checked" : ""} style="width:auto">`
        : `<input id="f-${f.name}" name="${f.name}" value="${esc(f.value || "")}">`)).join("");
    d.onclose = () => {
      if (d.returnValue !== "ok") return resolve(null);
      const out = {}; fields.forEach((f) => { const el = $(`#f-${f.name}`); out[f.name] = f.type === "checkbox" ? el.checked : el.value; }); resolve(out);
    };
    d.returnValue = ""; d.showModal();
  });
}
const badge = (text, kind) => `<span class="badge b-${kind}">${esc(text)}</span>`;
function stateBadge(s) {
  return badge({ candidate: "Candidate, awaiting review", reviewed: "Reviewed", rejected: "Rejected", disputed: "Disputed", superseded: "Superseded" }[s] || s,
    { candidate: "info", reviewed: "ok", rejected: "muted", disputed: "warn", superseded: "muted" }[s] || "muted");
}
function deliveryBadge(d) {
  if (!d) return badge("Not released to this recipient", "muted");
  const kind = d.failed_at ? "bad" : d.acknowledged_at ? "ok" : d.overdue ? "bad" : d.opened_at ? "info" : "gold";
  return badge(d.label + (d.overdue ? ". Acknowledgement overdue" : ""), kind);
}

// ---------- session ----------
async function boot() {
  try { S.me = await api("/api/me"); } catch { S.me = null; }
  if (!S.me) return renderLogin();
  const cases = await api("/api/cases");
  S.caseId = cases.length ? cases[0].id : null;
  renderSession();
  await refresh(true);
  setInterval(() => refresh(false), 2000);
}
async function renderLogin() {
  $("#session").innerHTML = "";
  const accts = await api("/api/demo-accounts");
  $("#app").innerHTML = `<section class="login panel accent"><h2>Sign in with a demo account</h2>
    <p class="muted">${esc(accts.label)}</p>
    ${accts.accounts.map((a) => `<button class="acct" data-uid="${esc(a.id)}"><span><strong>${esc(a.name)}</strong><br><span class="muted small">${esc(a.org)}</span></span>
      ${badge(a.demo_role ? ROLE_LABEL[a.demo_role] : "Not on the demo case", a.demo_role ? "gold" : "muted")}</button>`).join("")}</section>`;
  document.querySelectorAll(".acct").forEach((b) => b.onclick = async () => { await api("/api/login", { method: "POST", body: { user_id: b.dataset.uid } }); location.reload(); });
}
function renderSession() {
  const demo = S.me.demo_mode ? `<button id="dack" title="Demo control: performs the real open and acknowledge operations as each recipient">Demo: recipients open and acknowledge</button><button id="dack2" class="ghost" title="Demo control: as above, retrieval does not acknowledge">Demo: acknowledge, skip retrieval</button><button id="adv" title="Demo mode: advance the simulated clock">Advance clock 20 min</button><button id="reset" class="ghost">Reset demo</button>` : "";
  $("#session").innerHTML = `<span>${esc(S.me.name)} <span class="muted">(${esc(S.me.org)})</span></span><span id="clock" class="badge b-muted">Simulated time</span>
    <span class="small muted">Refreshes every 2 seconds</span>${demo}<button id="logout" class="ghost">Sign out</button>`;
  $("#logout").onclick = async () => { await api("/api/logout", { method: "POST" }); location.reload(); };
  if (S.me.demo_mode) {
    const dack = (skip) => act(() => api("/api/demo/recipients-ack", { method: "POST", body: { case_id: S.caseId, skip } }), (r) => `${r.acknowledged.length} acknowledgements recorded as the recipients (demo control)`);
    $("#dack").onclick = () => dack([]);
    $("#dack2").onclick = () => dack(["retrieval"]);
    $("#adv").onclick = () => act(() => api("/api/demo/clock/advance", { method: "POST", body: { minutes: 20 } }), (r) => `Simulated clock now ${r.now}`);
    $("#reset").onclick = async () => { if (confirm("Reset the synthetic demo data?")) { await api("/api/demo/reset", { method: "POST" }); location.reload(); } };
  }
}

// ---------- polling ----------
async function refresh(force) {
  if (!S.me || !S.caseId) { if (S.me && !S.caseId) $("#app").innerHTML = `<p class="muted">No case is shared with this account.</p>`; return; }
  try {
    const c = S.caseId;
    const caseView = await api(`/api/cases/${c}`);
    const roles = caseView.my_roles, acts = new Set(caseView.my_actions);
    const jobs = { case: Promise.resolve(caseView), packages: api(`/api/cases/${c}/packages`), worklist: api("/api/worklist"), tasks: api(`/api/cases/${c}/tasks`) };
    if (acts.has("view_blocks")) jobs.blocks = api(`/api/cases/${c}/blocks`);
    if (acts.has("view_sources")) jobs.sources = api(`/api/cases/${c}/sources`);
    if (acts.has("view_graph")) { jobs.changes = api(`/api/cases/${c}/changes`); }
    const keys = Object.keys(jobs), vals = await Promise.all(Object.values(jobs));
    const d = {}; keys.forEach((k, i) => (d[k] = vals[i]));
    if (acts.has("view_graph")) {
      const cid = S.changeId || (d.changes[0] && d.changes[0].id);
      d.graph = await api(`/api/cases/${c}/graph${cid ? `?change=${cid}` : ""}`);
    }
    d.me = await api("/api/me");
    $("#offline").hidden = true;
    S.data = d; S.roles = roles; S.acts = acts;
    render(force);
  } catch (e) {
    if (e.status === 401) return location.reload();
    $("#offline").hidden = false;
  }
}

function section(id, html, force) {
  const el = document.getElementById(id);
  if (!el) return;
  if (force || S.rendered[id] !== html) { el.innerHTML = html; S.rendered[id] = html; bind(el); }
}

function render(force) {
  const d = S.data;
  $("#clock").textContent = `Simulated time ${d.case.now.replace("T", " ").replace("Z", " UTC")}`;
  const u = d.me.usage;
  $("#usage").textContent = S.roles.includes("referrer") ? (u.calls ? `Live AI usage: ${u.calls} calls, ${u.input_tokens + u.output_tokens} tokens, USD ${u.cost_usd.toFixed(4)} (assumed prices)` : "Live AI usage: no live calls made") : "";
  const isRef = S.roles.includes("referrer");
  const tabs = isRef ? [["work", "Capture and review"], ["packages", "Packages and release"], ["blast", "Blast radius"], ["trail", "Receipt and audit"]]
    : [["work", "Worklist"], ...(S.acts.has("view_graph") ? [["blast", "Blast radius"]] : []), ...(S.acts.has("view_audit") ? [["trail", "Receipt and audit"]] : [["trail", "Receipt"]])];
  if (!document.getElementById("shell") || force === "shell") {
    $("#app").innerHTML = `<div id="shell"><div class="spread"><div><h2>${esc(d.case.subject_label)}</h2>
      <p class="muted small">Case ${esc(d.case.id)}. Your role: ${esc(S.roles.map((r) => ROLE_LABEL[r] || r).join(", "))}. Policy ${esc(d.case.policy.name)} version ${d.case.policy.version}.</p></div>
      <div id="attest"></div></div><nav class="tabs" role="tablist" id="tabs"></nav><div id="view"></div></div>`;
    S.rendered = {};
  }
  section("tabs", tabs.map(([k, l]) => `<button role="tab" aria-selected="${S.tab === k}" data-tab="${k}">${esc(l)}</button>`).join(""), force);
  section("attest", attestHtml(), force);
  const layout = { work: isRef ? `<div id="v-capture"></div><div class="grid g2" style="margin-top:1.2rem"><div id="v-source"></div><div id="v-cands"></div></div><div id="v-reviewed" style="margin-top:1.2rem"></div>`
      : `<div class="grid g2"><div id="v-worklist"></div><div><div id="v-tasks"></div><div id="v-overdue" style="margin-top:1.2rem"></div></div></div>`,
    packages: `<div id="v-missing"></div><div id="v-pkgs" class="grid g3" style="margin-top:1.2rem"></div><div class="grid g2" style="margin-top:1.2rem"><div id="v-overdue"></div><div id="v-tasks"></div></div>`,
    blast: `<div id="v-blast"></div>`, trail: S.acts.has("view_audit") ? `<div class="grid g2"><div id="v-receipt"></div><div id="v-audit"></div></div>` : `<div id="v-receipt"></div><div id="v-audit"></div>` }[S.tab];
  const view = $("#view");
  if (view.dataset.tab !== S.tab || force === "shell") { view.innerHTML = layout; view.dataset.tab = S.tab; S.rendered = { tabs: S.rendered.tabs, attest: S.rendered.attest }; }
  if (S.tab === "work" && isRef) { section("v-capture", captureHtml(), false); section("v-source", sourceHtml(), force); section("v-cands", candsHtml(), force); section("v-reviewed", reviewedHtml(), force); }
  if (S.tab === "work" && !isRef) { section("v-worklist", worklistHtml(), force); section("v-tasks", tasksHtml(), force); section("v-overdue", S.roles.includes("coordinator") ? overdueHtml() : "", force); }
  if (S.tab === "packages") { section("v-missing", missingHtml(), force); section("v-pkgs", packagesHtml(), force); section("v-overdue", overdueHtml(), force); section("v-tasks", tasksHtml(), force); }
  if (S.tab === "blast") section("v-blast", blastHtml(), force);
  if (S.tab === "trail") { section("v-receipt", receiptHtml(), force); section("v-audit", auditHtml(), force); }
}

// ---------- referrer ----------
function captureHtml() {
  return `<section class="panel accent"><div class="spread"><h2>Capture once</h2>${S.me.demo_mode ? `<button data-a="load-summary" class="ghost">Load synthetic summary</button>` : ""}</div>
    <label for="cap">Dictated or typed summary (synthetic data only)</label><textarea id="cap" placeholder="Paste or dictate the synthetic summary here"></textarea>
    <div class="row end" style="margin-top:0.6rem"><span class="small muted">Extraction only proposes candidates. Nothing is reviewed or released without you.</span><button class="primary" data-a="capture">Capture and propose</button></div></section>`;
}
function currentSource() { const s = S.data.sources || []; return s.length ? s[s.length - 1] : null; }
function sourceHtml() {
  const src = currentSource();
  if (!src) return `<section class="panel"><h2>Source</h2><p class="muted">No source captured yet.</p></section>`;
  const cands = (S.data.blocks || []).filter((b) => b.source_id === src.id && b.span_start != null && b.span_start >= 0 && b.state !== "rejected");
  const spans = cands.map((b) => [b.span_start, b.span_end, b.rev_id]).sort((a, b) => a[0] - b[0]);
  let html = "", pos = 0;
  for (const [s, e, id] of spans) { if (s < pos) continue; html += esc(src.content.slice(pos, s)) + `<mark class="${id === S.selCand ? "focus" : ""}">${esc(src.content.slice(s, e))}</mark>`; pos = e; }
  html += esc(src.content.slice(pos));
  return `<section class="panel"><h2>Source <small>${esc(src.id)}, SHA-256 ${esc(src.sha256.slice(0, 16))}...</small></h2><div class="source">${html}</div>
    <p class="small muted">Highlighted text supports a candidate. The hash proves these bytes were stored, nothing more.</p></section>`;
}
function checkBadge(b) {
  if (b.method === "manual") return badge("Manual entry by " + (b.created_by || ""), "info");
  return b.checks.passed ? badge("Text found in source", "ok") : badge("Text not found in source", "bad");
}
function candsHtml() {
  const cands = (S.data.blocks || []).filter((b) => b.state === "candidate")
    .sort((x, y) => Number(x.checks.passed || x.method === "manual") - Number(y.checks.passed || y.method === "manual"));
  const allow = new Set(S.data.case.bulk_accept_allowlist || []);
  const bulkable = cands.filter((b) => b.method !== "manual" && b.checks.passed && allow.has(b.property)).length;
  return `<section class="panel"><div class="spread"><h2>Candidates <small>${cands.length} awaiting review</small></h2>
    <button class="primary" data-a="accept-all" ${bulkable ? "" : "disabled"}>Accept low risk administrative fields only (${bulkable})</button></div>
    <p class="small muted">"Text found in source" means the value appears in the quoted span. It does not mean the value is correct: negation, timing and attribution still need your review.
    Clinical and identity values are confirmed one at a time. Bulk acceptance covers only: ${esc([...allow].map(PROP_LABEL).join(", ") || "none")}.</p>
    <div class="candlist">${cands.map((b) => `<div class="cand ${b.rev_id === S.selCand ? "sel" : ""}" tabindex="0" data-sel="${b.rev_id}">
      <div class="spread"><strong>${esc(PROP_LABEL(b.property))}${b.item ? ` <span class="muted">(${esc(b.item)})</span>` : ""}</strong>${checkBadge(b)}</div>
      <div class="val">${esc(b.value_text)} ${esc(b.unit_text)}</div>
      <div class="row small muted"><span>Origin: ${esc(b.origin)}</span>${b.supersedes_rev ? `<span>Proposed correction of ${esc(b.supersedes_rev)}</span>` : ""}</div>
      ${!b.checks.passed && b.method !== "manual" ? `<div class="small" style="color:var(--bad)">Failed: ${esc(b.checks.checks.filter((c) => !c.passed).map((c) => c.name.replace(/_/g, " ")).join(", "))}</div>` : ""}
      ${allow.has(b.property) ? "" : `<div class="small muted">Confirm the meaning, not just the words: check negation, timing and attribution.</div>`}
      <div class="row end">${allow.has(b.property)
        ? `<button data-a="accept" data-rev="${b.rev_id}" ${b.checks.passed || b.method === "manual" ? "" : "disabled"}>Accept</button>`
        : `<button class="primary" data-a="confirm" data-rev="${b.rev_id}" ${b.checks.passed || b.method === "manual" ? "" : "disabled"}>Confirm value</button>`}
      <button data-a="edit" data-rev="${b.rev_id}">Enter manual value</button><button data-a="reject" data-rev="${b.rev_id}" class="danger">Reject</button></div></div>`).join("") || `<p class="muted">No candidates awaiting review.</p>`}</div>
    <div class="sep"></div><button data-a="add-manual">Add a value manually</button></section>`;
}
function reviewedHtml() {
  const rows = (S.data.blocks || []).filter((b) => ["reviewed", "disputed"].includes(b.state));
  return `<section class="panel"><h2>Reviewed information <small>${rows.length} blocks. Dispute or correct any block.</small></h2>
    <table><thead><tr><th>Property</th><th>Value (verbatim)</th><th>State</th><th>Origin</th><th>Reviewed</th><th></th></tr></thead><tbody>
    ${rows.map((b) => `<tr><td>${esc(PROP_LABEL(b.property))}${b.item ? ` <span class="muted">(${esc(b.item)})</span>` : ""}</td><td>${esc(b.value_text)} ${esc(b.unit_text)}</td>
      <td>${stateBadge(b.state)}${b.disputes.length ? `<div class="small muted">${esc(b.disputes[b.disputes.length - 1].by_user)}: ${esc(b.disputes[b.disputes.length - 1].reason)}</div>` : ""}</td>
      <td class="small">${esc(b.origin)}</td><td class="small muted">${esc(b.reviewed_by || "")}</td>
      <td class="row"><button data-a="correct" data-rev="${b.rev_id}">Correct</button>${b.state === "reviewed" ? `<button data-a="dispute" data-rev="${b.rev_id}" class="ghost">Dispute</button>` : ""}</td></tr>`).join("")}
    </tbody></table></section>`;
}
function missingHtml() {
  const m = S.data.packages.consolidated_missing;
  return `<section class="panel accent"><h2>Consolidated missing information</h2>${m.length ? `<table><tbody>${m.map((x) => `<tr><td><strong>${esc(PROP_LABEL(x.property))}</strong></td><td>Needed by ${esc(x.roles.map((r) => ROLE_LABEL[r]).join(" and "))}</td></tr>`).join("")}</tbody></table>`
    : `<p class="muted">Nothing required is missing from the current drafts.</p>`}</section>`;
}
function fieldsTable(content) {
  return `<table class="fields"><tbody>${content.fields.map((f) => `<tr><td>${esc(PROP_LABEL(f.property))}${f.consequence === "administrative" ? ` <span class="small muted">(admin)</span>` : ""}</td><td>${f.entries.length
    ? f.entries.map((e) => `<div>${e.item ? `<span class="muted">${esc(e.item)}:</span> ` : ""}${esc(e.value_text)} ${esc(e.unit_text)}${e.state === "disputed" ? " " + badge("Disputed, last known value", "warn") : ""}
      ${S.acts.has("dispute") && e.state === "reviewed" && !S.roles.includes("referrer") ? `<button class="mini" data-a="dispute" data-rev="${e.rev_id}" aria-label="Dispute ${esc(PROP_LABEL(f.property))} ${esc(e.item)}">Dispute</button>` : ""}</div>`).join("")
    : (content.missing.includes(f.property) ? badge("Missing, required", "bad") : `<span class="muted">Not provided</span>`)}</td></tr>`).join("")}</tbody></table>
    ${content.withheld_by_policy && content.withheld_by_policy.length ? `<p class="small muted">Withheld by policy: ${esc(content.withheld_by_policy.join(", "))}</p>` : ""}`;
}
function diffHtml(diff) {
  if (!diff || !diff.length) return "";
  const fmt = (e) => `${e.item ? e.item + ": " : ""}${e.value_text} ${e.unit_text}`.trim() + (e.state === "disputed" ? " (disputed)" : "");
  const line = (x) => {
    const b = x.before ? x.before.entries.map(fmt) : [], a = x.after ? x.after.entries.map(fmt) : [];
    const gone = b.filter((v) => !a.includes(v)), added = a.filter((v) => !b.includes(v));
    const del = gone.length ? gone.join("; ") : (x.before && x.before.missing ? "missing" : "");
    const add = added.length ? added.join("; ") : (x.after && x.after.withheld ? "withheld by policy" : x.after && x.after.missing ? "missing" : (x.after && x.after.exceptions.length ? x.after.exceptions.join(", ") : ""));
    return `<div>${esc(PROP_LABEL(x.property))}: ${del ? `<span class="diff-del">${esc(del)}</span> to ` : ""}<span class="diff-add">${esc(add || "unchanged value, status changed")}</span></div>`;
  };
  return `<div class="warnbox small"><strong>Changed since the previous released version</strong>${diff.map(line).join("")}</div>`;
}
function excHtml(ex) {
  if (!ex || !ex.length) return "";
  const L = { disputed_input: "Disputed input", expired_input: "Expired input", unsupported_candidate: "Unsupported candidate waiting", conflicting_values: "Conflicting reviewed values", review_out_of_scope: "Review not valid in this context" };
  return `<div class="badbox small">${ex.map((e) => `<div>${esc(L[e.kind] || e.kind)}: ${esc(PROP_LABEL(e.property))}${e.item ? ` (${esc(e.item)})` : ""}</div>`).join("")}</div>`;
}
function packagesHtml() {
  const ORDER = ["coordinator", "retrieval", "receiving"];
  const pk = [...S.data.packages.packages].sort((a, b) => ORDER.indexOf(a.recipient_role) - ORDER.indexOf(b.recipient_role));
  const releasable = pk.filter((p) => p.draft && !p.draft.release_blockers.length);
  const cards = pk.map((p) => {
    const r = p.released, d = p.draft;
    return `<section class="panel"><div class="spread"><h3>${esc(ROLE_LABEL[p.recipient_role])}</h3>${r ? badge(`Released v${r.version_no}`, r.stale ? "warn" : "ok") : badge("Not released", "muted")}</div>
      ${r ? `${r.stale ? `<div class="warnbox small"><strong>Stale:</strong> ${esc(r.stale_reason)}. Direct communication required. Use the existing escalation process.</div>` : ""}
        <div class="small">${r.deliveries.map((x) => `<div class="row">${esc(x.user_id)} ${deliveryBadge(x)}${x.failed_at ? `<button class="small" data-a="redeliver" data-rev="${r.rev_id}" data-user="${x.user_id}">Retry delivery</button>` : ""}</div>`).join("")}</div>
        <div class="row small" style="margin-top:0.4rem"><button class="ghost" data-a="receipt" data-rev="${r.rev_id}">Receipt v${r.version_no}</button><span class="mono">${esc(r.content_hash.slice(0, 12))}</span></div>` : ""}
      ${d ? `<div class="sep"></div><div class="spread"><strong>Draft v${d.version_no}</strong>${d.release_blockers.length ? badge("Cannot be released yet", "bad") : badge("Ready for release", "gold")}</div>
        ${d.release_blockers.length ? `<div class="small muted">${esc(d.release_blockers.join("; "))}</div>` : ""}
        ${d.missing.length ? `<div class="small">Missing: ${d.missing.map((m) => badge(PROP_LABEL(m), "bad")).join(" ")}</div>` : ""}
        ${excHtml(d.exceptions)}${diffHtml(d.diff_from_released)}
        <details><summary class="small">Preview draft content</summary>${fieldsTable(d.content)}</details>
        <label class="row small"><input type="checkbox" style="width:auto" data-pick="${d.rev_id}" data-hash="${d.content_hash}" ${d.release_blockers.length ? "disabled" : "checked"}> Include in release</label>`
        : `<p class="small muted">No pending draft. The released version is current.</p>`}</section>`;
  }).join("");
  return cards + `<section class="panel accent"><h3>Release</h3><p class="small">One action releases every ticked draft, bound to its content hash. Recipients then see it as "Available in worklist". Release does not mean opened, acknowledged or accepted.</p>
    <button class="primary" data-a="release" ${releasable.length ? "" : "disabled"}>Release ticked drafts</button></section>`;
}
function overdueHtml() {
  const o = S.data.worklist.overdue;
  return `<section class="panel"><h2>Outstanding acknowledgements</h2>${o.length ? o.map((x) => `<div class="badbox small">${esc(x.label)}. Due ${esc(x.due_at)}. Recipient ${esc(x.user_id)}.</div>`).join("")
    : `<p class="muted small">No acknowledgement is overdue.</p>`}</section>`;
}
function tasksHtml() {
  const me = S.me.id;
  const t = S.data.tasks.filter((x) => !x.completed_at && (S.roles.includes("referrer") || x.owner_user_id === me || x.assigned_by === me || (!x.owner_user_id && S.roles.includes(x.owner_role))));
  return `<section class="panel"><div class="spread"><h2>Tasks</h2><button class="ghost" data-a="new-task">Assign a task</button></div>
    <p class="small muted">A task nobody has accepted stays with the person or rule that assigned it. CONTINUUM never assigns clinical responsibility.</p>
    ${t.map((x) => {
      const mine = x.owner_user_id === me || (!x.owner_user_id && S.roles.includes(x.owner_role));
      return `<div class="cand"><div class="spread"><strong>${esc(x.title)}</strong>${badge(x.status, x.accepted_at ? "info" : x.declined_at ? "warn" : "gold")}</div>
      <div class="small muted">For ${esc(x.owner_user_id || ROLE_LABEL[x.owner_role] || x.owner_role)}. Origin: ${esc(x.origin)}. Assigned ${esc(x.assigned_at)}.</div>
      ${mine ? `<div class="row end">${!x.accepted_at && !x.declined_at ? `<button data-a="task" data-op="accept" data-id="${x.id}">Accept task</button><button class="ghost" data-a="task" data-op="decline" data-id="${x.id}">Decline</button>` : ""}
        ${x.accepted_at ? `<button data-a="task" data-op="complete" data-id="${x.id}">Mark task completed</button>` : ""}</div>` : ""}</div>`;
    }).join("") || `<p class="muted small">No open tasks.</p>`}</section>`;
}
function attestHtml() {
  const a = S.data.case.attestations;
  const can = S.acts.has("attest");
  const line = (k, label) => `<div class="small"><strong>${label}:</strong> ${a[k].recorded ? badge(a[k].label, "ok") : `<span class="muted">${esc(a[k].label)}</span>`}
    ${can && !a[k].recorded ? `<button class="ghost small" data-a="attest" data-kind="${k}">Record explicit attestation</button>` : ""}</div>`;
  return `<div class="panel" style="padding:0.6rem 0.9rem">${line("clinical_acceptance", "Clinical acceptance")}${line("transfer_of_care", "Transfer of care")}</div>`;
}

// ---------- recipients ----------
function worklistHtml() {
  const items = S.data.worklist.packages.filter((p) => p.case_id === S.caseId);
  if (!items.length) return `<section class="panel"><h2>Worklist</h2><p class="muted">Nothing is available in your worklist for this case yet.</p></section>`;
  return items.map((p) => `<section class="panel accent"><div class="spread"><h2>${esc(ROLE_LABEL[p.recipient_role])} package <small>version ${p.version_no}</small></h2>${deliveryBadge(p.delivery)}</div>
    ${p.stale ? `<div class="warnbox"><strong>Under reassessment:</strong> ${esc(p.stale_reason)}. Last known values are shown below.<br>Direct communication required. Use the existing escalation process.</div>` : ""}
    ${diffHtml(p.diff)}${excHtml(p.exceptions)}${fieldsTable(p.content)}
    <div class="row end" style="margin-top:0.8rem"><span class="small muted mono">hash ${esc(p.content_hash.slice(0, 12))}</span>
      <button class="ghost" data-a="receipt" data-rev="${p.rev_id}">Receipt</button>
      ${!p.delivery.opened_at ? `<button data-a="open" data-rev="${p.rev_id}">Mark opened</button>` : ""}
      ${!p.delivery.acknowledged_at ? `<button class="primary" data-a="ack" data-rev="${p.rev_id}" data-hash="${p.content_hash}" ${p.stale ? "disabled title='A corrected version is being prepared'" : ""}>Acknowledge version ${p.version_no}</button>` : badge(`Acknowledged version ${p.version_no} at ${p.delivery.acknowledged_at}`, "ok")}
    </div></section>`).join("");
}

// ---------- blast radius ----------
function blastHtml() {
  const g = S.data.graph, ch = S.data.changes || [];
  if (!g || !g.change) return `<section class="panel"><h2>Blast radius</h2><p class="muted">No correction, dispute or addition recorded yet.</p></section>`;
  const W = 1080, rowH = 120, H = Math.max(260, g.packages.length * rowH + 40), xL = 30, xM = 400, xR = 760;
  const yOf = (i) => 40 + i * rowH;
  let svg = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Blast radius of the selected change">`;
  const slot = g.change.slots.join(", ") || g.change.kind;
  const cy = H / 2 - 30;
  svg += `<rect x="${xL}" y="${cy}" width="250" height="60" rx="8" fill="#12224a" stroke="#c9a45c" stroke-width="2"/><text x="${xL + 12}" y="${cy + 24}" class="t-serif">Changed: ${esc(PROP_LABEL(slot))}</text><text x="${xL + 12}" y="${cy + 44}" class="t-muted">${esc(g.change.kind)} at ${esc(g.change.at)}</text>`;
  g.packages.forEach((p, i) => {
    const y = yOf(i), reads = p.reads.some((r) => g.change.slots.includes(r));
    const col = p.affected ? "#e0a84f" : "#4b5d86";
    if (reads || p.affected) svg += `<path d="M${xL + 250},${cy + 30} C${xL + 320},${cy + 30} ${xM - 70},${y + 35} ${xM},${y + 35}" stroke="${col}" stroke-width="${p.affected ? 3 : 1.5}" fill="none"/>`;
    svg += `<rect x="${xM}" y="${y}" width="290" height="80" rx="8" fill="${p.affected ? "#2a2410" : "#0b1730"}" stroke="${col}" stroke-width="${p.affected ? 2.5 : 1}"/>
      <text x="${xM + 12}" y="${y + 22}" class="t-serif">${esc(ROLE_LABEL[p.recipient_role])} package</text>
      <text x="${xM + 12}" y="${y + 42}">${p.version_no ? `Released v${p.version_no}` : "Not released"}${p.stale ? ", stale" : ""}${p.head_state === "draft" ? `, draft v${p.head_version} pending` : ""}</text>
      <text x="${xM + 12}" y="${y + 62}" class="t-muted">${esc(p.label.replace(/^./, (c) => c.toUpperCase()))}</text>`;
    p.recipients.forEach((r, k) => {
      const ry = y + k * 40;
      const rc = r.acknowledged_at ? "#6fbf8e" : r.overdue ? "#e27a6f" : "#c9a45c";
      svg += `<path d="M${xM + 290},${y + 40} L${xR},${ry + 20}" stroke="${col}" stroke-width="1.5" fill="none"/>
        <rect x="${xR}" y="${ry}" width="290" height="40" rx="6" fill="#0b1730" stroke="${rc}"/><text x="${xR + 10}" y="${ry + 17}">${esc(r.name)}</text>
        <text x="${xR + 10}" y="${ry + 33}" class="t-muted">${esc(r.status)}${r.overdue ? ", overdue" : ""}</text>`;
    });
  });
  svg += `</svg>`;
  const opts = ch.map((c) => `<option value="${c.id}" ${c.id === g.change.id ? "selected" : ""}>${esc(c.kind)} ${esc(c.at)} (${esc(c.id)})</option>`).join("");
  return `<section class="panel accent"><div class="spread"><h2>Blast radius</h2><label class="row small">Change <select id="chg" style="width:auto">${opts}</select></label></div>
    <p class="small muted">Drawn from the engine's recorded change and dependency graph. Amber: affected by this change. Grey: not affected, same revision and hash. ${g.change.auto_released.length ? "Administrative reissue released automatically under the named policy." : ""}</p>
    <div class="svgwrap">${svg}</div></section>`;
}

// ---------- receipt and audit ----------
function receiptHtml() {
  const r = S.receipt;
  if (!r) return `<section class="panel"><h2>Evidence receipt</h2><p class="muted">Choose "Receipt" on any package to view its lineage.</p></section>`;
  return `<section class="panel accent"><h2>Evidence receipt <small>${esc(ROLE_LABEL[r.recipient_role])} v${r.version_no}</small></h2>
    <dl class="kv"><dt>Package</dt><dd class="mono">${esc(r.package_id)} / ${esc(r.package_rev)}</dd><dt>Status</dt><dd>${esc(r.status)}</dd>
    <dt>Content hash</dt><dd class="mono">${esc(r.content_hash)}</dd><dt>Fingerprint</dt><dd class="mono">${esc(r.fingerprint)}</dd><dt>Created</dt><dd>${esc(r.created_at)}</dd>
    <dt>Template</dt><dd>${esc(r.template.name)} v${r.template.version} <span class="mono">${esc(r.template.sha256.slice(0, 16))}</span></dd>
    <dt>Policy</dt><dd>${esc(r.policy.name)} v${r.policy.version} <span class="mono">${esc(r.policy.sha256.slice(0, 16))}</span></dd>
    <dt>Release</dt><dd>${r.release ? `${esc(r.release.ref)} by ${esc(r.release.actor)} at ${esc(r.release.at)}` : "Not released"}</dd><dt>Supersedes</dt><dd class="mono">${esc(r.supersedes || "none")}</dd>
    <dt>Missing</dt><dd>${esc(r.missing.join(", ") || "none")}</dd><dt>Exceptions</dt><dd>${esc(r.exceptions.map((e) => e.kind + " " + e.property).join(", ") || "none")}</dd></dl>
    <div class="sep"></div><table><thead><tr><th>Block</th><th>Origin and review</th><th>Source span</th><th>Checks</th></tr></thead><tbody>
    ${r.blocks.map((b) => `<tr><td>${esc(PROP_LABEL(b.property))}${b.item ? ` (${esc(b.item)})` : ""}<div class="mono">${esc(b.rev_id)}</div></td>
      <td class="small">${esc(b.origin)}, ${esc(b.state)}<br>${esc(b.reviewed_by || "")} ${esc(b.reviewed_at || "")}${b.supersedes_rev ? `<div class="muted">Supersedes <span class="mono">${esc(b.supersedes_rev)}</span></div>` : ""}</td>
      <td class="small">${b.quoted_span ? `"${esc(b.quoted_span)}"<div class="mono">${esc(b.source_id)} [${b.span[0]}, ${b.span[1]}] ${esc((b.source_sha256 || "").slice(0, 12))}</div>` : "Manual entry, no source span"}</td>
      <td class="small">${b.checks.checks && b.checks.checks.length ? (b.checks.passed ? "Text found in source" : "Text not found in source") + `<div class="muted">${esc(b.checks.checks.map((c) => c.name.replace(/_/g, " ") + (c.passed ? " passed" : " failed")).join(", "))}</div>` : esc(b.checks.note || "")}</td></tr>`).join("")}
    </tbody></table><p class="small" style="color:var(--gold-soft);margin-top:0.8rem">${esc(r.footer)}</p></section>`;
}
function auditHtml() {
  if (!S.acts.has("view_audit")) return "";
  const rows = S.audit || [];
  return `<section class="panel"><div class="spread"><h2>Audit trail</h2><div class="row"><button data-a="load-audit">Load audit</button><button data-a="verify">Verify hash chain</button></div></div>
    ${S.verify ? (S.verify.ok ? `<div class="okbox small">Hash chain intact over ${S.verify.checked} events.</div>` : `<div class="badbox small">Hash chain broken at event ${S.verify.broken_at}: ${esc(S.verify.reason)}</div>`) : ""}
    <p class="small muted">Identifiers and actions only. No clinical text is written to the audit log.</p>
    <div style="max-height:520px;overflow:auto"><table><thead><tr><th>#</th><th>Time</th><th>Actor</th><th>Action</th><th>Object</th></tr></thead><tbody>
    ${rows.map((a) => `<tr><td>${a.id}</td><td class="small">${esc(a.ts)}</td><td class="small">${esc(a.actor)}</td><td>${esc(a.action)}</td><td class="mono">${esc(a.object_ref || "")}</td></tr>`).join("")}</tbody></table></div></section>`;
}

// ---------- actions ----------
const ver = () => S.data.case.version;
function bind(root) {
  root.querySelectorAll("[data-tab]").forEach((b) => b.onclick = () => { S.tab = b.dataset.tab; render(true); });
  root.querySelectorAll("[data-sel]").forEach((el) => { const f = () => { S.selCand = el.dataset.sel; render(true); }; el.onclick = (e) => { if (e.target.tagName !== "BUTTON") f(); }; el.onkeydown = (e) => { if (e.key === "Enter" && e.target === el) f(); }; });
  const chg = root.querySelector("#chg"); if (chg) chg.onchange = () => { S.changeId = chg.value; refresh(true); };
  root.querySelectorAll("[data-a]").forEach((b) => b.onclick = () => handle(b.dataset.a, b.dataset));
}
async function handle(a, ds) {
  const c = S.caseId;
  if (a === "load-summary") { const r = await api("/api/demo/summary-text"); $("#cap").value = r.text; return; }
  if (a === "capture") {
    const text = $("#cap").value;
    const src = await act(() => api(`/api/cases/${c}/sources`, { method: "POST", body: { text } }));
    if (!src) return;
    const r = await act(() => api(`/api/cases/${c}/sources/${src.source_id}/propose`, { method: "POST" }));
    if (r) toast(r.status === "degraded" && !r.extractor ? r.message : `${r.candidates.length} candidates proposed by ${r.origin}. Review each one.`, r.status === "degraded");
    $("#cap").value = ""; return;
  }
  if (a === "accept-all") return act(() => api(`/api/cases/${c}/blocks/accept-supported`, { method: "POST", body: { expected_version: ver() } }), (r) => `${r.accepted.length} administrative values accepted. ${r.needs_individual_confirmation.length} need individual confirmation.`);
  if (a === "confirm") return act(() => api(`/api/blocks/${ds.rev}/review`, { method: "POST", body: { decision: "accept", confirm_meaning: true, expected_version: ver() } }), "Value confirmed");
  if (a === "accept" || a === "reject") return act(() => api(`/api/blocks/${ds.rev}/review`, { method: "POST", body: { decision: a, expected_version: ver() } }), a === "accept" ? "Reviewed" : "Rejected");
  if (a === "edit") {
    const v = await dialog("Enter a manual value", "Recorded as a manual entry with your identity. Type the value exactly as it should be recorded.", [{ name: "value", label: "Value" }, { name: "unit", label: "Unit (optional)" }]);
    if (v) return act(() => api(`/api/blocks/${ds.rev}/review`, { method: "POST", body: { decision: "replace", value_text: v.value, unit_text: v.unit, expected_version: ver() } }), "Manual value recorded");
    return;
  }
  if (a === "add-manual") {
    const v = await dialog("Add a value manually", "Manual values are recorded as reviewed by you.", [{ name: "property", label: "Property (for example allergy)", value: "allergy" }, { name: "item", label: "Item (optional, for example a medication name)" }, { name: "value", label: "Value" }, { name: "unit", label: "Unit (optional)" }]);
    if (v) return act(() => api(`/api/cases/${c}/blocks`, { method: "POST", body: { property: v.property.trim(), item: v.item.trim(), value_text: v.value, unit_text: v.unit, expected_version: ver() } }), "Added");
    return;
  }
  if (a === "correct") {
    const b = (S.data.blocks || []).find((x) => x.rev_id === ds.rev);
    const v = await dialog(`Correct ${PROP_LABEL(b.property)}`, "A correction is a new revision that points at the one it replaces. Only affected packages are marked stale.", [{ name: "value", label: "Corrected value", value: b.value_text }, { name: "unit", label: "Unit", value: b.unit_text }, { name: "reviewed", label: "Submit as reviewed (you hold reviewer permission)", type: "checkbox", value: true }]);
    if (!v) return;
    const r = await act(() => api(`/api/blocks/${ds.rev}/correct`, { method: "POST", body: { value_text: v.value, unit_text: v.unit, submit_reviewed: v.reviewed, expected_version: ver() } }));
    if (r) { toast(r.direct_contact ? r.direct_contact.notice : "Correction recorded."); S.changeId = r.change_id; S.tab = "blast"; render(true); refresh(true); }
    return;
  }
  if (a === "dispute") {
    const v = await dialog("Raise a dispute", "The warning reaches affected recipients at once, with no approval. The last known value stays visible.", [{ name: "reason", label: "Reason", type: "textarea" }]);
    if (!v) return;
    const r = await act(() => api(`/api/blocks/${ds.rev}/dispute`, { method: "POST", body: { reason: v.reason } }));
    if (r && r.direct_contact) toast(r.direct_contact.notice);
    return;
  }
  if (a === "release") {
    const items = [...document.querySelectorAll("[data-pick]")].filter((x) => x.checked).map((x) => ({ package_rev: x.dataset.pick, content_hash: x.dataset.hash }));
    if (!items.length) return toast("Tick at least one draft", true);
    return act(() => api(`/api/cases/${c}/release`, { method: "POST", body: { items, idempotency_key: "ui-" + items.map((i) => i.package_rev).join("-") } }), (r) => `${r.released.length} packages released. ${r.status_text}.`);
  }
  if (a === "redeliver") return act(() => api(`/api/packages/${ds.rev}/redeliver`, { method: "POST", body: { user_id: ds.user } }), "Delivery retried");
  if (a === "open") return act(() => api(`/api/packages/${ds.rev}/open`, { method: "POST" }), "Recorded as opened");
  if (a === "ack") return act(() => api(`/api/packages/${ds.rev}/ack`, { method: "POST", body: { content_hash: ds.hash, idempotency_key: "ui-ack-" + ds.rev } }), "Acknowledged this version");
  if (a === "receipt") { try { S.receipt = await api(`/api/packages/${ds.rev}/receipt`); S.tab = "trail"; render(true); } catch (e) { toast(e.message, true); } return; }
  if (a === "load-audit") { try { S.audit = await api(`/api/cases/${c}/audit`); render(true); } catch (e) { toast(e.message, true); } return; }
  if (a === "verify") { try { S.verify = await api(`/api/cases/${c}/audit/verify`); render(true); } catch (e) { toast(e.message, true); } return; }
  if (a === "task") return act(() => api(`/api/tasks/${ds.id}/${ds.op}`, { method: "POST" }), "Task updated");
  if (a === "new-task") {
    const v = await dialog("Assign a task", "The task stays with you until someone accepts it.", [{ name: "title", label: "Task" }, { name: "role", label: "For role (referrer, coordinator, retrieval or receiving)", value: "coordinator" }]);
    if (v) return act(() => api(`/api/cases/${c}/tasks`, { method: "POST", body: { title: v.title, owner_role: v.role.trim() } }), "Task assigned");
    return;
  }
  if (a === "attest") {
    const label = ds.kind === "clinical_acceptance" ? "clinical acceptance" : "transfer of care";
    const v = await dialog(`Record explicit attestation of ${label}`, "This records your explicit statement only. It is never derived from acknowledgement or task status.", [{ name: "note", label: "Note (optional)" }]);
    if (v) return act(() => api(`/api/cases/${c}/attest`, { method: "POST", body: { kind: ds.kind, note: v.note } }), "Attestation recorded");
  }
}

boot();
