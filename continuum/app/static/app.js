// CONTINUUM Transfer interface. Plain ES modules, no build step, no network beyond this server.
// Refreshes every 2 seconds by polling. NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY.
import { S, $, $$, esc, ROLE_LABEL, PROP_LABEL, shortName, when, pill, ICON, csrfHeaders } from "./js/util.js";
import * as V from "./js/views.js";
import { blastHtml, afterBlastRender } from "./js/blast.js";
import { intelHtml, intelBoot, intelBind, intelRefreshSuggestions } from "./js/intel.js";

export async function api(path, opts = {}) {
  const method = opts.method || "GET";
  const res = await fetch(path, { method, headers: csrfHeaders(method, { "content-type": "application/json" }), credentials: "same-origin",
    body: opts.body ? JSON.stringify(opts.body) : undefined, signal: opts.signal });
  let data = null;
  try { data = await res.json(); } catch { data = null; }
  if (!res.ok) {
    const err = new Error((data && (Array.isArray(data.detail) ? data.detail.join("; ") : data.detail)) || res.statusText);
    err.status = res.status; err.code = data && data.error;
    if (res.status === 429) rateLimited(res.headers.get("Retry-After"));
    if (res.status === 401 && err.code === "guest_sandbox_required" && !opts.quiet) sandboxExpired();
    throw err;
  }
  return data;
}
function rateLimited(after) {
  const secs = Math.max(1, Math.min(120, parseInt(after, 10) || 5));
  S.backoffUntil = Date.now() + secs * 1000;
  const n = $("#slow"); n.hidden = false;
  clearTimeout(rateLimited.h); rateLimited.h = setTimeout(() => (n.hidden = true), secs * 1000);
}
let expiredShown = false;
function sandboxExpired() {
  if (expiredShown) return;
  expiredShown = true; S.me = null;
  if (S.guest) S.guest.has_sandbox = false;
  renderGuestWelcome("Your sandbox expired. Start a new one.");
}

// ---------- guest sandbox: harmless when guest mode is off or the routes are missing ----------
async function guestStatus() {
  try { return await api("/api/guest/status", { quiet: true }); } catch { return null; }
}
const isGuest = () => !!(S.guest && S.guest.guest_mode);
const noStaged = () => { try { return sessionStorage.getItem("continuum-no-staged") === "1"; } catch { return false; } };
function renderGuestWelcome(message) {
  document.body.classList.add("is-login");
  const g = S.guest || {};
  $("#root").innerHTML = `<main id="workspace" class="login guest" tabindex="-1">
    <div class="login-intro">
      <p class="wordmark">CONTINUUM <span>Transfer</span></p>
      <h1>CONTINUUM Transfer guest sandbox</h1>
      ${message ? `<p class="note n-warn guest-msg" role="alert">${esc(message)}</p>` : ""}
      ${g.notice ? `<p class="lede">${esc(g.notice)}</p>` : ""}
      <ul class="guest-lines"><li>Synthetic data only. Do not enter real patient information.</li><li>You will act in simulated clinical roles. Nothing here reaches a real service.</li></ul>
    </div>
    <section class="login-accounts guest-start" aria-label="Start a sandbox">
      <button class="btn primary lg" id="g-start">Start a private sandbox</button>
      ${noStaged() ? "" : `<button class="btn lg" id="g-staged">Start from the staged demo</button>`}
      <p class="hint">Each sandbox is private to this browser and expires on its own.</p>
    </section></main>`;
  const start = async (staged) => {
    try { await api("/api/guest/start", { method: "POST", body: { staged }, quiet: true }); }
    catch (e) {
      if (staged && (e.status === 422 || e.status === 404)) { try { sessionStorage.setItem("continuum-no-staged", "1"); } catch { /* ignore */ } try { await api("/api/guest/start", { method: "POST", body: { staged: false }, quiet: true }); } catch (e2) { return toast(e2.message, true); } }
      else return toast(`${e.status || ""} ${e.message}`.trim(), true);
    }
    expiredShown = false;
    S.guest = (await guestStatus()) || S.guest;
    renderLogin();
  };
  $("#g-start").onclick = () => start(false);
  const st = $("#g-staged"); if (st) st.onclick = () => start(true);
}
function guestChipHtml() {
  if (!isGuest() || !S.guest.has_sandbox) return "";
  const m = S.guest.minutes_left;
  return `<span class="guest-chip">Guest sandbox, expires in ${m == null ? "?" : Math.max(0, Math.round(m))} min</span><button class="btn ghost sm" id="g-end">End sandbox</button>`;
}
async function endSandbox() {
  try { await api("/api/guest/end", { method: "POST", quiet: true }); } catch (e) { if (e.status !== 401) return toast(e.message, true); }
  S.me = null; if (S.guest) S.guest.has_sandbox = false;
  renderGuestWelcome();
}
function paintGuestChip() {
  const host = $("#guest"); if (!host) return;
  const html = guestChipHtml();
  if (host.dataset.html !== html) { host.innerHTML = html; host.dataset.html = html; const b = $("#g-end"); if (b) b.onclick = endSandbox; }
}

export function toast(msg, err = false) {
  const t = $("#toast"); t.textContent = msg; t.className = "toast" + (err ? " err" : ""); t.hidden = false;
  clearTimeout(toast.h); toast.h = setTimeout(() => (t.hidden = true), err ? 7000 : 4000);
}
async function act(fn, ok) {
  try { const r = await fn(); if (ok) toast(typeof ok === "function" ? ok(r) : ok); await refresh(true); return r; }
  catch (e) { toast(`${e.status || ""} ${e.message}`.trim(), true); return null; }
}
function dialog(title, help, fields, okLabel = "Confirm") {
  return new Promise((resolve) => {
    const d = $("#dlg"); $("#dlg-title").textContent = title; $("#dlg-help").textContent = help || ""; $("#dlg-ok").textContent = okLabel;
    $("#dlg-body").innerHTML = fields.map((f) => f.type === "checkbox"
      ? `<label class="check" for="f-${f.name}"><input type="checkbox" id="f-${f.name}" name="${f.name}" ${f.value ? "checked" : ""}><span>${esc(f.label)}</span></label>`
      : `<label class="field" for="f-${f.name}">${esc(f.label)}</label>` + (f.type === "textarea"
        ? `<textarea id="f-${f.name}" name="${f.name}">${esc(f.value || "")}</textarea>`
        : `<input id="f-${f.name}" name="${f.name}" value="${esc(f.value || "")}" autocomplete="off">`)).join("");
    const opener = document.activeElement;
    d.onclose = () => {
      if (opener && document.contains(opener)) opener.focus();
      if (d.returnValue !== "ok") return resolve(null);
      const out = {}; fields.forEach((f) => { const el = $(`#f-${f.name}`); out[f.name] = f.type === "checkbox" ? el.checked : el.value; }); resolve(out);
    };
    d.returnValue = ""; d.showModal();
    const first = $("#dlg-body input, #dlg-body textarea"); if (first) { first.focus(); if (first.select) first.select(); }
  });
}

// ---------- presentation mode: display only, never touches application state ----------
function applyPresent(on) {
  document.documentElement.classList.toggle("present", on);
  try { localStorage.setItem("continuum-present", on ? "1" : "0"); } catch { /* storage unavailable */ }
  const b = $("#present"); if (b) b.setAttribute("aria-pressed", String(on));
}

// ---------- session ----------
async function boot() {
  try { applyPresent(localStorage.getItem("continuum-present") === "1"); } catch { /* ignore */ }
  S.guest = await guestStatus();
  if (isGuest() && !S.guest.has_sandbox) return renderGuestWelcome();
  try { S.me = await api("/api/me", { quiet: true }); } catch (e) { S.me = null; if (e.code === "guest_sandbox_required") return renderGuestWelcome(); }
  if (!S.me) return renderLogin();
  const cases = await api("/api/cases");
  S.caseId = cases.length ? cases[0].id : null;
  renderShell();
  paintGuestChip();
  intelBoot();
  await refresh(true);
  setInterval(() => refresh(false), 2000);
}

async function renderLogin() {
  const accts = await api("/api/demo-accounts");
  document.body.classList.add("is-login");
  $("#root").innerHTML = `<main id="workspace" class="login" tabindex="-1">
    <div class="login-intro">
      <p class="wordmark">CONTINUUM <span>Transfer</span></p>
      <h1>Capture once. Review once. Every recipient sees the version they acknowledged.</h1>
      <p class="lede">A synthetic prototype for rural patient transfer handover. Choose a demo participant to see the case through their eyes. Each account sees only what its role permits.</p>
    </div>
    <section class="login-accounts" aria-labelledby="acct-h">
      <h2 id="acct-h">${isGuest() ? "Simulated roles" : "Sign in with a demo account"}</h2>
      <p class="muted small">${esc(accts.label)}</p>
      <ul class="acct-list">${accts.accounts.map((a) => `<li><button class="acct" data-uid="${esc(a.id)}">
        <span class="acct-name">${esc(shortName(a.name))}</span>
        <span class="acct-org">${esc(a.org)}</span>
        <span class="acct-role">${a.demo_role ? esc(ROLE_LABEL[a.demo_role]) : "Not on the demo case"}</span></button></li>`).join("")}</ul>
    </section></main>`;
  $$(".acct").forEach((b) => b.onclick = async () => { await api("/api/login", { method: "POST", body: { user_id: b.dataset.uid } }); location.reload(); });
}

function renderShell() {
  const demo = S.me.demo_mode ? `<section class="demo" aria-labelledby="demo-h">
      <h2 id="demo-h" class="rail-h">Demo controls</h2>
      <p class="rail-note">Synthetic demo only. Each control performs the real operation and is marked as a demo control in the audit.</p>
      <button class="btn demo-btn" id="dack" title="Performs the real open and acknowledge operations as each recipient">Demo: recipients open and acknowledge</button>
      <button class="btn demo-btn" id="dack2" title="As above, but the retrieval team does not acknowledge">Demo: acknowledge, skip retrieval</button>
      <button class="btn demo-btn" id="adv" title="Advances the simulated clock">Demo: advance clock 20 min</button>
      <button class="btn demo-btn ghost" id="reset">${isGuest() ? "Reset my sandbox" : "Demo: reset data"}</button>
    </section>` : "";
  $("#root").innerHTML = `<div class="shell">
    <header class="topbar">
      <div class="brand"><span class="wordmark">CONTINUUM</span><span class="brand-sub">Transfer</span></div>
      <div class="topmeta" id="topmeta"></div>
      <div class="topactions">
        <span id="guest" class="guest-slot"></span>
        <span id="intel-mode" class="intel-chip" aria-live="polite"></span>
        <button class="btn ghost sm" id="present" aria-pressed="false" title="Larger type and less chrome for screen sharing. Changes nothing in the case.">Presentation view</button>
        <button class="btn ghost sm drawer-toggle" id="drawer" aria-expanded="false" aria-controls="side">Attention and Intelligence</button>
        <button class="btn ghost sm" id="logout">Sign out</button>
      </div>
    </header>
    <nav class="rail" aria-label="Views">
      <div id="tabs" class="tabs" role="tablist" aria-orientation="vertical"></div>
      ${demo}
      <div class="rail-foot"><p id="usage" class="rail-note"></p>
        <p class="rail-note">Synthetic demonstration. No treatment advice, diagnosis, triage or risk scoring. Does not dispatch transfers or record clinical acceptance on its own.</p></div>
    </nav>
    <main id="workspace" class="workspace" tabindex="-1"><div id="casehead" class="casehead"></div><div id="view" class="view"></div></main>
    <aside id="side" class="side" tabindex="-1" aria-label="Attention and CONTINUUM Intelligence"><div class="drawer-bar"><button class="btn ghost sm" id="drawer-close">Close panel</button></div><div id="attention"></div><div id="intel"></div></aside>
  </div>`;
  $("#logout").onclick = async () => { await api("/api/logout", { method: "POST" }); location.reload(); };
  $("#present").onclick = () => applyPresent(!document.documentElement.classList.contains("present"));
  applyPresent(document.documentElement.classList.contains("present"));
  $("#drawer").onclick = () => setDrawer(!S.drawer);
  $("#drawer-close").onclick = () => { setDrawer(false); $("#drawer").focus(); };
  if (S.me.demo_mode) {
    const dack = (skip) => act(() => api("/api/demo/recipients-ack", { method: "POST", body: { case_id: S.caseId, skip } }), (r) => `${r.acknowledged.length} acknowledgements recorded as the recipients (demo control)`);
    $("#dack").onclick = () => dack([]);
    $("#dack2").onclick = () => dack(["retrieval"]);
    $("#adv").onclick = () => act(() => api("/api/demo/clock/advance", { method: "POST", body: { minutes: 20 } }), (r) => `Simulated clock now ${when(r.now)} (demo control)`);
    $("#reset").onclick = async () => { if (confirm(isGuest() ? "Reset your sandbox to its starting state?" : "Reset the synthetic demo data?")) { await api("/api/demo/reset", { method: "POST" }); location.reload(); } };
  }
}
function setDrawer(open) {
  S.drawer = open; document.body.classList.toggle("drawer-open", open);
  const b = $("#drawer"); if (b) b.setAttribute("aria-expanded", String(open));
  if (open) { const s = $("#side"); if (s) s.focus?.(); }
}

// ---------- polling ----------
export async function refresh(force) {
  if (!S.me) return;
  if (!force && Date.now() < S.backoffUntil) return;
  if (!S.caseId) { $("#view").innerHTML = `<section class="empty"><h2>No case is shared with this account</h2><p class="muted">Sign in as one of the four participants on the demo case to continue.</p></section>`; return; }
  try {
    const c = S.caseId;
    const caseView = await api(`/api/cases/${c}`);
    const roles = caseView.my_roles, acts = new Set(caseView.my_actions);
    const jobs = { case: Promise.resolve(caseView), packages: api(`/api/cases/${c}/packages`), worklist: api("/api/worklist"), tasks: api(`/api/cases/${c}/tasks`), me: api("/api/me") };
    if (acts.has("view_blocks")) jobs.blocks = api(`/api/cases/${c}/blocks`);
    if (acts.has("view_sources")) jobs.sources = api(`/api/cases/${c}/sources`);
    if (acts.has("view_graph")) jobs.changes = api(`/api/cases/${c}/changes`);
    if (isGuest()) jobs.guest = guestStatus();
    const keys = Object.keys(jobs), vals = await Promise.all(Object.values(jobs));
    const d = {}; keys.forEach((k, i) => (d[k] = vals[i]));
    if (acts.has("view_graph")) {
      const cid = S.changeId || (d.changes.length && d.changes[0].id);
      const [g, b] = await Promise.all([api(`/api/cases/${c}/graph${cid ? `?change=${cid}` : ""}`), cid ? api(`/api/cases/${c}/blast?change=${cid}`).catch(() => null) : null]);
      d.graph = g; d.blast = b;
    }
    $("#offline").hidden = true;
    if (d.guest) { S.guest = d.guest; paintGuestChip(); }
    const firstLoad = !S.data.case;
    S.data = d; S.roles = roles; S.acts = acts;
    render(force);
    if (firstLoad || force) intelRefreshSuggestions();
  } catch (e) {
    if (e.code === "guest_sandbox_required" || !S.me) return;
    if (e.status === 401) return location.reload();
    if (e.status === 429) return;
    $("#offline").hidden = false;
  }
}

function section(id, html, force) {
  const el = document.getElementById(id);
  if (!el) return false;
  if (force || S.rendered[id] !== html) {
    const active = document.activeElement, key = active && el.contains(active) ? active.dataset.focusKey : null;
    el.innerHTML = html; S.rendered[id] = html; bind(el);
    if (key) { const again = el.querySelector(`[data-focus-key="${CSS.escape(key)}"]`); if (again) again.focus({ preventScroll: true }); }
    return true;
  }
  return false;
}

const isRef = () => S.roles.includes("referrer");
function tabsFor() {
  if (isRef()) return [["work", "Capture and review", ICON.capture], ["packages", "Packages and release", ICON.packages], ["blast", "Blast radius", ICON.blast], ["trail", "Receipt and audit", ICON.trail]];
  return [["work", "Worklist", ICON.list], ...(S.acts.has("view_graph") ? [["blast", "Blast radius", ICON.blast]] : []), ["trail", S.acts.has("view_audit") ? "Receipt and audit" : "Receipt", ICON.trail]];
}

export function render(force) {
  const d = S.data;
  if (!d.case) return;
  const tabs = tabsFor();
  if (!tabs.some(([k]) => k === S.tab)) S.tab = "work";
  // Display only: lets the stylesheet give the retrieval and receiving teams a quieter layout.
  const recipient = !isRef() && !S.roles.includes("coordinator");
  document.documentElement.toggleAttribute("data-recipient", recipient);
  section("topmeta", V.topmetaHtml(), force);
  const u = d.me.usage;
  $("#usage").textContent = isRef() ? (u.calls ? `Live AI usage: ${u.calls} calls, ${u.input_tokens + u.output_tokens} tokens, USD ${u.cost_usd.toFixed(4)}` : "Live AI usage: no live calls made") : "";
  section("tabs", tabs.map(([k, l, ic]) => `<button role="tab" id="tab-${k}" class="tab" aria-selected="${S.tab === k}" aria-controls="view" data-tab="${k}" data-focus-key="tab-${k}">${ic}<span>${esc(l)}</span>${V.tabCount(k)}</button>`).join(""), force);
  section("casehead", V.caseheadHtml(), force);
  section("attention", V.attentionHtml(), force);
  section("intel", intelHtml(), force);
  const view = $("#view");
  const layouts = {
    work: isRef() ? `<div id="v-capture"></div><div class="review-grid"><div id="v-source"></div><div id="v-cands"></div></div><div id="v-reviewed"></div>`
      : `<div id="v-worklist"></div><div class="two-col"><div id="v-tasks"></div><div id="v-overdue"></div></div>`,
    packages: `<div id="v-pkgs"></div><div class="two-col"><div id="v-overdue"></div><div id="v-tasks"></div></div>`,
    blast: `<div id="v-blast"></div>`,
    trail: `<div id="v-receipt"></div><div id="v-audit"></div>`,
  };
  if (view.dataset.tab !== S.tab) {
    view.innerHTML = layouts[S.tab]; view.dataset.tab = S.tab; view.setAttribute("aria-labelledby", `tab-${S.tab}`);
    for (const k of Object.keys(S.rendered)) if (k.startsWith("v-")) delete S.rendered[k];
    view.classList.remove("enter"); void view.offsetWidth; view.classList.add("enter");
    if (S.tab === "trail" && S.acts.has("view_audit") && !S.audit) loadAudit();
  }
  if (S.tab === "work" && isRef()) { section("v-capture", V.captureHtml(), false); section("v-source", V.sourceHtml(), force); section("v-cands", V.candsHtml(), force); section("v-reviewed", V.reviewedHtml(), force); }
  if (S.tab === "work" && !isRef()) { section("v-worklist", V.worklistHtml(), force); section("v-tasks", V.tasksHtml(), force); section("v-overdue", S.roles.includes("coordinator") ? V.overdueHtml() : "", force); }
  if (S.tab === "packages") { section("v-pkgs", V.packagesHtml(), force); section("v-overdue", V.overdueHtml(), force); section("v-tasks", V.tasksHtml(), force); }
  if (S.tab === "blast") { if (section("v-blast", blastHtml(), force)) afterBlastRender(); }
  if (S.tab === "trail") { section("v-receipt", V.receiptHtml(), force); section("v-audit", V.auditHtml(), force); }
}

export function goTab(tab, opts = {}) {
  S.tab = tab; if (opts.change) S.changeId = opts.change;
  if (S.drawer && window.matchMedia("(max-width: 899px)").matches) setDrawer(false);
  render(true);
  if (opts.focus) requestAnimationFrame(() => { const el = document.querySelector(opts.focus); if (el) { el.scrollIntoView({ block: "center", behavior: "smooth" }); el.focus?.({ preventScroll: true }); } });
  else $("#workspace").scrollTo?.({ top: 0 });
  if (opts.change) refresh(true);
}

// ---------- candidate keyboard review ----------
function candEls() { return $$("#v-cands [data-sel]"); }
function selectCand(rev, focus = true) {
  S.selCand = rev;
  section("v-source", V.sourceHtml(), true); section("v-cands", V.candsHtml(), true);
  const el = document.querySelector(`#v-cands [data-sel="${CSS.escape(rev)}"]`);
  if (el && focus) el.focus({ preventScroll: false });
  const m = document.querySelector("#v-source mark.focus");
  if (m) { const box = m.closest(".source-text"); if (box) box.scrollTo({ top: Math.max(0, m.offsetTop - box.clientHeight / 3), behavior: "smooth" }); }
}
function candKeys(e) {
  const els = candEls(); if (!els.length) return;
  const cur = e.target.closest?.("[data-sel]");
  const i = cur ? els.indexOf(cur) : -1;
  const k = e.key;
  if (["ArrowDown", "j", "J"].includes(k) || ["ArrowUp", "k", "K"].includes(k)) {
    if (e.target.matches("input, textarea")) return;
    e.preventDefault();
    const n = ["ArrowDown", "j", "J"].includes(k) ? Math.min(els.length - 1, i + 1) : Math.max(0, i - 1);
    selectCand(els[n].dataset.sel);
  } else if (k === "Enter" && cur && e.target === cur) {
    // Enter acts on the focused candidate only. There is no path that confirms several clinical values.
    e.preventDefault();
    const btn = cur.querySelector("[data-primary]");
    if (btn && !btn.disabled) btn.click();
    else toast("Text not found in source. Enter a manual value or reject this candidate.", true);
  }
}

// ---------- actions ----------
const ver = () => S.data.case.version;
function bind(root) {
  $$("[data-tab]", root).forEach((b) => b.onclick = () => goTab(b.dataset.tab));
  if (root.id === "tabs") root.onkeydown = (e) => {
    const t = $$("[data-tab]", root), i = t.indexOf(document.activeElement);
    if (i < 0) return;
    if (["ArrowDown", "ArrowRight"].includes(e.key)) { e.preventDefault(); t[(i + 1) % t.length].focus(); }
    if (["ArrowUp", "ArrowLeft"].includes(e.key)) { e.preventDefault(); t[(i - 1 + t.length) % t.length].focus(); }
  };
  $$("[data-sel]", root).forEach((el) => { el.onclick = (e) => { if (!e.target.closest("button")) selectCand(el.dataset.sel); }; });
  if (root.id === "v-cands") root.onkeydown = candKeys;
  const chg = $("#chg", root); if (chg) chg.onchange = () => { S.changeId = chg.value; refresh(true); };
  $$("[data-a]", root).forEach((b) => b.onclick = (e) => { e.stopPropagation(); handle(b.dataset.a, b.dataset, b); });
  if (root.id === "intel") intelBind(root);
  $$(".gl-swipe", root).forEach(bindSwipe);
}
// Phone acknowledge: drag up past a threshold, or press Enter or Space. Same operation as the button.
function bindSwipe(el) {
  const need = 72; let y0 = null, dy = 0;
  const go = () => { if (navigator.vibrate) { try { navigator.vibrate(20); } catch (_) {} } handle("ack", el.dataset, el); };
  const reset = () => { el.classList.remove("dragging"); el.style.setProperty("--dy", "0px"); el.style.setProperty("--p", "0"); y0 = null; dy = 0; };
  el.onpointerdown = (e) => { y0 = e.clientY; el.classList.add("dragging"); el.setPointerCapture(e.pointerId); };
  el.onpointermove = (e) => {
    if (y0 === null) return;
    dy = Math.max(0, Math.min(y0 - e.clientY, need + 16));
    el.style.setProperty("--dy", `${-dy}px`); el.style.setProperty("--p", String(Math.min(dy / need, 1)));
  };
  el.onpointerup = () => { const ok = dy >= need; reset(); if (ok) go(); };
  el.onpointercancel = reset;
  el.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } };
}
async function loadAudit() {
  try { S.audit = await api(`/api/cases/${S.caseId}/audit`); render(true); } catch (e) { toast(e.message, true); }
}
export async function openReceipt(rev) {
  try { S.receipt = await api(`/api/packages/${rev}/receipt`); S.receiptRev = rev; goTab("trail"); } catch (e) { toast(e.message, true); }
}
export async function handle(a, ds) {
  const c = S.caseId;
  if (a === "goto") return goTab(ds.tab, { focus: ds.focus, change: ds.change });
  if (a === "load-summary") { const r = await api("/api/demo/summary-text"); $("#cap").value = r.text; $("#cap").focus(); return; }
  if (a === "capture") {
    const text = $("#cap").value;
    const src = await act(() => api(`/api/cases/${c}/sources`, { method: "POST", body: { text } }));
    if (!src) return;
    const r = await act(() => api(`/api/cases/${c}/sources/${src.source_id}/propose`, { method: "POST" }));
    if (r) {
      const failed = r.status === "degraded" && !r.extractor && !(r.candidates && r.candidates.length);
      const note = r.degraded && !failed ? ` Note: ${r.degraded}` : "";
      toast(failed ? (r.message || r.degraded || "Extraction unavailable. Enter values manually.") : `${(r.candidates || []).length} candidates proposed by ${r.origin_label || r.origin}. Review each one.${note}`, failed);
    }
    return;
  }
  if (a === "accept-all") return act(() => api(`/api/cases/${c}/blocks/accept-supported`, { method: "POST", body: { expected_version: ver() } }), (r) => `${r.accepted.length} administrative values accepted. ${r.needs_individual_confirmation.length} need individual confirmation.`);
  if (a === "confirm") return act(() => api(`/api/blocks/${ds.rev}/review`, { method: "POST", body: { decision: "accept", confirm_meaning: true, expected_version: ver() } }), "Value confirmed");
  if (a === "accept" || a === "reject") return act(() => api(`/api/blocks/${ds.rev}/review`, { method: "POST", body: { decision: a, expected_version: ver() } }), a === "accept" ? "Reviewed" : "Rejected");
  if (a === "edit") {
    const v = await dialog("Enter a manual value", "Recorded as a manual entry with your identity. Type the value exactly as it should be recorded.", [{ name: "value", label: "Value" }, { name: "unit", label: "Unit (optional)" }], "Record manual value");
    if (v) return act(() => api(`/api/blocks/${ds.rev}/review`, { method: "POST", body: { decision: "replace", value_text: v.value, unit_text: v.unit, expected_version: ver() } }), "Manual value recorded");
    return;
  }
  if (a === "add-manual") {
    const v = await dialog("Add a value manually", "Manual values are recorded as reviewed by you.", [{ name: "property", label: "Property (for example allergy)", value: "allergy" }, { name: "item", label: "Item (optional, for example a medication name)" }, { name: "value", label: "Value" }, { name: "unit", label: "Unit (optional)" }], "Add value");
    if (v) return act(() => api(`/api/cases/${c}/blocks`, { method: "POST", body: { property: v.property.trim(), item: v.item.trim(), value_text: v.value, unit_text: v.unit, expected_version: ver() } }), "Added");
    return;
  }
  if (a === "correct") {
    const b = (S.data.blocks || []).find((x) => x.rev_id === ds.rev);
    const v = await dialog(`Correct ${PROP_LABEL(b.property)}${b.item ? ` (${b.item})` : ""}`, "A correction is a new revision that points at the one it replaces. Only packages that hold this information are marked stale.", [{ name: "value", label: "Corrected value", value: b.value_text }, { name: "unit", label: "Unit", value: b.unit_text }, { name: "reviewed", label: "Submit as reviewed (you hold reviewer permission)", type: "checkbox", value: true }], "Record correction");
    if (!v) return;
    const r = await act(() => api(`/api/blocks/${ds.rev}/correct`, { method: "POST", body: { value_text: v.value, unit_text: v.unit, submit_reviewed: v.reviewed, expected_version: ver() } }));
    if (r) { toast(r.direct_contact ? r.direct_contact.notice : "Correction recorded."); goTab("blast", { change: r.change_id }); }
    return;
  }
  if (a === "dispute") {
    const v = await dialog("Raise a dispute", "The warning reaches affected recipients on their next refresh, with no approval. The last known value stays visible.", [{ name: "reason", label: "Reason", type: "textarea" }], "Raise dispute");
    if (!v) return;
    const r = await act(() => api(`/api/blocks/${ds.rev}/dispute`, { method: "POST", body: { reason: v.reason } }));
    if (r && r.direct_contact) toast(r.direct_contact.notice);
    return;
  }
  if (a === "release") {
    const items = $$("[data-pick]").filter((x) => x.checked).map((x) => ({ package_rev: x.dataset.pick, content_hash: x.dataset.hash }));
    if (!items.length) return toast("Tick at least one draft", true);
    return act(() => api(`/api/cases/${c}/release`, { method: "POST", body: { items, idempotency_key: "ui-" + items.map((i) => i.package_rev).join("-") } }), (r) => `${r.released.length} packages released. ${r.status_text}.`);
  }
  if (a === "redeliver") return act(() => api(`/api/packages/${ds.rev}/redeliver`, { method: "POST", body: { user_id: ds.user } }), "Delivery retried");
  if (a === "open") return act(() => api(`/api/packages/${ds.rev}/open`, { method: "POST" }), "Recorded as opened");
  if (a === "ack") return act(() => api(`/api/packages/${ds.rev}/ack`, { method: "POST", body: { content_hash: ds.hash, idempotency_key: "ui-ack-" + ds.rev } }), "Acknowledged this version");
  if (a === "receipt") return openReceipt(ds.rev);
  if (a === "load-audit") return loadAudit();
  if (a === "verify") { try { S.verify = await api(`/api/cases/${c}/audit/verify`); render(true); } catch (e) { toast(e.message, true); } return; }
  if (a === "toggle-history") { S.showHistory = !S.showHistory; return render(true); }
  if (a === "toggle-more") { S.wlMore = !S.wlMore; return render(true); }
  if (a === "task") return act(() => api(`/api/tasks/${ds.id}/${ds.op}`, { method: "POST" }), "Task updated");
  if (a === "new-task") {
    const v = await dialog("Assign a task", "The task stays with you until someone accepts it.", [{ name: "title", label: "Task" }, { name: "role", label: "For role (referrer, coordinator, retrieval or receiving)", value: "coordinator" }], "Assign task");
    if (v) return act(() => api(`/api/cases/${c}/tasks`, { method: "POST", body: { title: v.title, owner_role: v.role.trim() } }), "Task assigned");
    return;
  }
  if (a === "attest") {
    const label = ds.kind === "clinical_acceptance" ? "clinical acceptance" : "transfer of care";
    const v = await dialog(`Record explicit attestation of ${label}`, "This records your explicit statement only. It is never derived from acknowledgement or task status.", [{ name: "note", label: "Note (optional)" }], "Record attestation");
    if (v) return act(() => api(`/api/cases/${c}/attest`, { method: "POST", body: { kind: ds.kind, note: v.note } }), "Attestation recorded");
  }
}

window.addEventListener("keydown", (e) => { if (e.key === "Escape" && S.drawer) setDrawer(false); });
boot();
