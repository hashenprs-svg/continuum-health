// CONTINUUM Intelligence panel. Consumes the release 3 HTTP contract. Shows only the mode label the server
// reports. Never blocks the workflow: every request is cancellable and bounded by a 25 second timeout.
// NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY.
import { S, $, esc, csrfHeaders } from "./util.js";

const TIMEOUT_MS = 25000;
const I = S.intel;
const app = () => import("../app.js");

async function getJson(path) {
  const res = await fetch(path, { credentials: "same-origin", headers: csrfHeaders("GET") });
  let data = null; try { data = await res.json(); } catch { data = null; }
  if (!res.ok) { const e = new Error((data && data.detail) || res.statusText); e.status = res.status; throw e; }
  return data;
}

export async function intelBoot() {
  try { I.status = await getJson("/api/intelligence/status"); I.unavailable = false; }
  catch (e) { I.status = null; I.unavailable = e.status === 404; if (!I.unavailable) I.statusError = "Intelligence status could not be loaded. The workflow is unaffected."; }
  paint();
  intelRefreshSuggestions();
}

export async function intelRefreshSuggestions() {
  if (I.unavailable || !S.caseId) return;
  try {
    const s = await getJson(`/api/cases/${S.caseId}/intelligence/suggestions`);
    if (JSON.stringify(s) !== JSON.stringify(I.suggestions)) { I.suggestions = Array.isArray(s) ? s : []; paint(); }
  } catch (e) { if (e.status === 404) { I.unavailable = true; paint(); } }
}

function modeChip() {
  const el = $("#intel-mode"); if (!el) return;
  if (I.unavailable) { el.className = "intel-chip off"; el.textContent = "Intelligence unavailable in this build"; return; }
  if (!I.status) { el.className = "intel-chip off"; el.textContent = "Intelligence status unknown"; return; }
  el.className = "intel-chip" + (I.status.live_enabled ? " live" : "");
  el.innerHTML = `<span class="ic-dot" aria-hidden="true"></span>${esc(I.status.assistant_mode)}`;
  el.title = `Extraction: ${I.status.extraction_mode}${I.status.model ? `. Model ${I.status.model}` : ""}`;
}

function paint() {
  modeChip();
  const host = document.getElementById("intel"); if (!host) return;
  const html = intelHtml();
  if (S.rendered.intel !== html) {
    const key = host.contains(document.activeElement) ? document.activeElement.dataset.focusKey : null;
    host.innerHTML = html; S.rendered.intel = html; intelBind(host);
    if (key) { const again = host.querySelector(`[data-focus-key="${CSS.escape(key)}"]`); if (again) again.focus({ preventScroll: true }); }
  }
}

function answerText(t) {
  const lines = String(t || "").split(/\n/);
  let out = "", list = [];
  const flush = () => { if (list.length) { out += `<ul>${list.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`; list = []; } };
  let para = [];
  const flushP = () => { if (para.length) { out += `<p>${esc(para.join(" "))}</p>`; para = []; } };
  for (const raw of lines) {
    const l = raw.trim();
    if (l.startsWith("- ")) { flushP(); list.push(l.slice(2)); }
    else if (!l) { flushP(); flush(); }
    else { flush(); para.push(l); }
  }
  flushP(); flush();
  return out;
}

export function intelHtml() {
  const head = `<h2 class="side-h intel-h"><span class="intel-mark" aria-hidden="true"></span>CONTINUUM Intelligence</h2>`;
  if (I.unavailable) return `<section class="side-sec intel" aria-labelledby="intel-h">${head.replace("<h2", '<h2 id="intel-h"')}<p class="quiet">Offline workflow assistance is unavailable in this build</p></section>`;
  if (!I.status) return `<section class="side-sec intel">${head}<p class="quiet">${esc(I.statusError || "Checking which assistance mode is available.")}</p></section>`;
  const st = I.status, a = I.answer;
  const sugg = I.suggestions.length ? `<ul class="sugg">${I.suggestions.map((s) => `<li><button class="sugg-btn" data-intent="${esc(s.intent)}" data-focus-key="sg-${esc(s.intent)}" ${I.busy ? "disabled" : ""}>${esc(s.label)}</button></li>`).join("")}</ul>` : "";
  let body = "";
  if (I.busy) body = `<div class="intel-busy" role="status"><span class="busy-bar" aria-hidden="true"></span><span>Preparing an answer from the case. The workflow stays available.</span>
      <button class="btn sm ghost" data-intel="cancel" data-focus-key="intel-cancel">Cancel</button></div>${a && a.answer ? `<div class="intel-answer streaming">${answerText(a.answer)}</div>` : ""}`;
  else if (I.error) body = `<div class="note n-bad"><p class="note-h">${esc(I.error)}</p><p>Nothing in the case was changed. You can continue the workflow or try again.</p><button class="btn sm" data-intel="retry" data-focus-key="intel-retry">Try again</button></div>`;
  else if (a) body = `<article class="intel-answer" aria-label="Answer">
      <p class="ans-mode">${esc(a.mode || st.assistant_mode)}</p>
      ${answerText(a.answer)}
      ${a.facts && a.facts.length ? `<dl class="kv compact">${a.facts.map((f) => `<div><dt>${esc(f.label)}</dt><dd>${esc(f.value)}</dd></div>`).join("")}</dl>` : ""}
      ${a.references && a.references.length ? `<p class="ref-h">Go to</p><ul class="refs">${a.references.map((r, i) => `<li><button class="btn link sm" data-ref="${i}">${esc(r.label)}</button></li>`).join("")}</ul>` : ""}
      ${a.limitation ? `<p class="ans-limit">${esc(a.limitation)}</p>` : ""}
      ${a.fallback_reason ? `<p class="hint">Answered offline: ${esc(a.fallback_reason)}</p>` : ""}
      ${a.usage && (a.usage.input_tokens || a.usage.output_tokens) ? `<p class="hint">${a.usage.input_tokens + a.usage.output_tokens} tokens, USD ${Number(a.usage.cost_usd || 0).toFixed(4)}${a.usage.cost_label ? ` (${esc(a.usage.cost_label)})` : st.budget && !st.budget.pricing_verified ? " (estimated, pricing unverified)" : ""}</p>` : ""}
    </article>`;
  return `<section class="side-sec intel" aria-labelledby="intel-h">${head.replace("<h2", '<h2 id="intel-h"')}
    <p class="intel-mode-line"><span class="k">Assistance</span> ${esc(st.assistant_mode)}<br><span class="k">Extraction</span> ${esc(st.extraction_mode)}</p>
    ${st.extraction_fallback ? `<p class="hint">${esc(st.extraction_fallback)}</p>` : ""}
    ${st.last_error ? `<p class="hint intel-err">${esc(st.last_error)}</p>` : ""}
    ${sugg}
    <form class="ask" data-intel="form"><label class="sr" for="intel-q">Ask about this case</label>
      <input id="intel-q" data-focus-key="intel-q" placeholder="Ask about this case" maxlength="500" autocomplete="off" ${I.busy ? "disabled" : ""}>
      <button class="btn sm" type="submit" ${I.busy ? "disabled" : ""}>Ask</button></form>
    <div class="intel-body" aria-live="polite">${body}</div>
    <p class="hint">Answers explain what your role can already see. They are not clinical advice and cannot change the case.</p></section>`;
}

export function intelBind(root) {
  root.querySelectorAll("[data-intent]").forEach((b) => b.onclick = () => ask({ intent: b.dataset.intent, question: null }));
  const f = root.querySelector('[data-intel="form"]');
  if (f) {
    const q = f.querySelector("input"); q.value = I.question || ""; q.oninput = () => (I.question = q.value);
    f.onsubmit = (e) => { e.preventDefault(); const t = q.value.trim().slice(0, 500); if (t) ask({ intent: null, question: t }); };
  }
  const c = root.querySelector('[data-intel="cancel"]'); if (c) c.onclick = () => { if (I.controller) I.controller.abort("cancel"); };
  const r = root.querySelector('[data-intel="retry"]'); if (r) r.onclick = () => I.last && ask(I.last);
  root.querySelectorAll("[data-ref]").forEach((b) => b.onclick = () => follow(I.answer.references[Number(b.dataset.ref)]));
}

async function follow(ref) {
  const m = await app();
  if (!ref) return;
  if (ref.type === "receipt") {
    const p = (S.data.packages?.packages || []).find((x) => x.package_id === ref.id);
    const rev = p ? p.released?.rev_id : ref.id;
    if (rev) return m.openReceipt(rev);
    return m.goTab(ref.tab || "packages");
  }
  if (ref.type === "change") return m.goTab("blast", { change: ref.id });
  if (ref.type === "block") return m.goTab(ref.tab || "work", { focus: `[data-sel="${ref.id}"]` });
  if (ref.type === "package") {
    const p = (S.data.packages?.packages || []).find((x) => x.package_id === ref.id || x.released?.rev_id === ref.id || x.draft?.rev_id === ref.id);
    return m.goTab(ref.tab || (S.roles.includes("referrer") ? "packages" : "work"), p ? { focus: `#pk-${p.recipient_role}` } : {});
  }
  if (ref.type === "task") return m.goTab(ref.tab || (S.roles.includes("referrer") ? "packages" : "work"), { focus: "#v-tasks" });
  return m.goTab(ref.tab || "work");
}

async function ask(body) {
  if (I.busy) return;
  I.last = body; I.busy = true; I.error = null; I.answer = null;
  const ctl = new AbortController(); I.controller = ctl;
  const timer = setTimeout(() => ctl.abort("timeout"), TIMEOUT_MS);
  paint();
  const payload = JSON.stringify({ intent: body.intent, question: body.question, focus: body.focus || null });
  try {
    let done = false;
    if (I.status && I.status.streaming === true) {
      try {
        const res = await fetch(`/api/cases/${S.caseId}/intelligence/ask/stream`, { method: "POST", headers: csrfHeaders("POST", { "content-type": "application/json" }), credentials: "same-origin", body: payload, signal: ctl.signal });
        if (res.ok && (res.headers.get("content-type") || "").includes("text/event-stream") && res.body) { await readStream(res, ctl); done = !!(I.answer && I.answer.answer); }
      } catch (e) { if (ctl.signal.aborted) throw e; }
      if (!done) I.answer = null;
    }
    if (!done) {
      const r2 = await fetch(`/api/cases/${S.caseId}/intelligence/ask`, { method: "POST", headers: csrfHeaders("POST", { "content-type": "application/json" }), credentials: "same-origin", body: payload, signal: ctl.signal });
      let d = null; try { d = await r2.json(); } catch { /* ignore */ }
      if (r2.status === 404) { I.unavailable = true; return; }
      if (!r2.ok) throw Object.assign(new Error((d && d.detail) || r2.statusText), { status: r2.status });
      I.answer = d;
    }
  } catch (e) {
    I.answer = null;
    if (ctl.signal.aborted) I.error = ctl.signal.reason === "timeout" ? "No answer within 25 seconds, so the request was stopped." : "Request cancelled.";
    else I.error = e.status === 429 ? "Too many requests, retrying shortly. Try again in a moment." : e.status ? `The assistant could not answer (${e.status}): ${e.message}` : "The assistant could not be reached.";
  } finally {
    clearTimeout(timer); I.busy = false; I.controller = null; paint();
  }
}

async function readStream(res, ctl) {
  const reader = res.body.getReader(), dec = new TextDecoder();
  let buf = "";
  I.answer = { mode: null, answer: "", facts: [], references: [], limitation: null, fallback_reason: null, usage: null };
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let i;
    while ((i = buf.indexOf("\n\n")) >= 0) {
      const raw = buf.slice(0, i); buf = buf.slice(i + 2);
      let ev = "message", data = "";
      for (const line of raw.split("\n")) { if (line.startsWith("event:")) ev = line.slice(6).trim(); else if (line.startsWith("data:")) data += line.slice(5).trim(); }
      let d = {}; try { d = data ? JSON.parse(data) : {}; } catch { continue; }
      if (ev === "meta") Object.assign(I.answer, { mode: d.mode, facts: d.facts || [], references: d.references || [] });
      else if (ev === "delta") { I.answer.answer += d.text || ""; paint(); }
      else if (ev === "done") Object.assign(I.answer, { usage: d.usage || null, limitation: d.limitation || null, fallback_reason: d.fallback_reason || null });
    }
    if (ctl.signal.aborted) break;
  }
}
