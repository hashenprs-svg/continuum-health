// Blast radius. Built only from /graph and /blast responses: every node and every line is a recorded
// relationship (a package reads the changed field, or a recipient holds a package). Nothing decorative.
// NON-CLINICAL PROTOTYPE. SYNTHETIC DATA ONLY.
import { S, $, $$, esc, ROLE_LABEL, ROLE_ORDER, PROP_LABEL, hhmm, when, hash, pill, shortName, cap, ICON } from "./util.js";
import { who } from "./views.js";

const KIND = { correction: "Correction", dispute: "Dispute", manual: "Manual addition" };
const joinAnd = (xs) => (xs.length <= 1 ? xs.join("") : xs.slice(0, -1).join(", ") + " and " + xs[xs.length - 1]);
const roleName = (r) => ROLE_LABEL[r] || r;

function model() {
  const g = S.data.graph, b = S.data.blast;
  if (!g || !g.change) return null;
  const slots = g.change.slots.length ? g.change.slots : [];
  const slotText = slots.map((s) => PROP_LABEL(s).toLowerCase()).join(", ") || (KIND[g.change.kind] || g.change.kind).toLowerCase();
  const aff = new Map((b?.affected || []).map((a) => [a.package_id, a]));
  const pk = [...g.packages].sort((x, y) => ROLE_ORDER.indexOf(x.recipient_role) - ROLE_ORDER.indexOf(y.recipient_role)).map((p) => ({
    ...p, reads_changed: p.reads.some((r) => slots.includes(r)), detail: aff.get(p.package_id) || null,
  }));
  let diff = null;
  for (const a of b?.affected || []) { const x = (a.diff || []).find((d) => slots.includes(d.property)); if (x) { diff = x; break; } }
  return { g, b, slots, slotText, pk, diff };
}

function diffLines(diff) {
  if (!diff) return "";
  const fmt = (e) => `${e.value_text} ${e.unit_text}`.trim();
  const before = (diff.before?.entries || []).map(fmt), after = (diff.after?.entries || []).map(fmt);
  const gone = before.filter((v) => !after.includes(v)), added = after.filter((v) => !before.includes(v));
  if (!gone.length && !added.length) return "";
  return `<div class="bx-diff">${gone.map((v) => `<del>${esc(v)}</del>`).join("")}${added.map((v) => `<ins>${esc(v)}</ins>`).join("")}</div>`;
}

function revisionText(p) {
  const a = p.detail;
  if (p.affected && a) {
    const now = p.head_state === "draft" ? `version ${a.new_version} drafted, not yet released` : p.version_no === a.new_version ? `version ${a.new_version} released` : `version ${a.new_version} compiled`;
    return `Version ${a.stale_version} superseded, ${now}`;
  }
  if (p.affected) return `Released version ${p.version_no || "none"}${p.stale ? ", stale" : ""}`;
  return p.version_no ? `Version ${p.version_no}, same revision and content hash` : "Not released";
}

function why(m, sel) {
  const { g, slotText } = m, kind = (KIND[g.change.kind] || g.change.kind).toLowerCase();
  if (!sel || sel.type === "change") {
    const n = m.pk.filter((p) => p.reads_changed).length;
    return { title: `${KIND[g.change.kind] || g.change.kind} to ${slotText}`, rows: [["Recorded", `${when(g.change.at)} UTC`], ["Change", g.change.id], ["Packages that read this field", `${n} of ${m.pk.length}`]],
      text: `The engine looked up which package templates read ${slotText}. ${n === 1 ? "One package does" : `${n} packages do`}; only ${n === 1 ? "it was" : "those were"} recompiled.${g.change.auto_released.length ? " The administrative reissue was released automatically under the named policy." : ""}` };
  }
  const p = m.pk.find((x) => x.package_id === sel.pkg);
  if (!p) return null;
  if (sel.type === "package") {
    const rows = [["Revision", revisionText(p)], ["Released revision", p.released_rev || "none"], ["Content hash", hash(p.content_hash, 16)], ["Engine label", cap(p.label)]];
    const text = p.affected
      ? `The ${roleName(p.recipient_role).toLowerCase()} package reads ${slotText}, which this ${kind} changed. Its earlier version was marked stale and a new version was compiled, so its recipient must acknowledge again.`
      : `The ${roleName(p.recipient_role).toLowerCase()} package does not read ${slotText}. Nothing it holds changed, so it keeps the same revision and content hash, and its acknowledgement stands.`;
    return { title: `${roleName(p.recipient_role)} package`, rows, text };
  }
  const r = p.recipients.find((x) => x.user_id === sel.user);
  if (!r) return null;
  const prev = p.detail ? p.detail.deliveries.find((d) => d.user_id === r.user_id) : null;
  const rows = [["Holds", `${roleName(p.recipient_role)} package, ${revisionText(p).toLowerCase()}`], ["Current status", r.status + (r.overdue ? ", overdue" : "")]];
  if (r.acknowledged_at) rows.push(["Acknowledged", `${when(r.acknowledged_at)} UTC`]);
  if (prev && prev.acknowledged_at) rows.push(["Previous acknowledgement", `Version ${p.detail.stale_version} at ${when(prev.acknowledged_at)} UTC`]);
  const text = p.affected
    ? `${shortName(r.name)} acknowledged an earlier version that contained the old value. ${r.acknowledged_at ? "They have since acknowledged the new version." : "The new version is outstanding until they acknowledge it."}`
    : `${shortName(r.name)} holds a package that does not read ${slotText}, so ${r.acknowledged_at ? "their acknowledgement still refers to the current content" : "nothing about this change needs their attention"}.`;
  return { title: shortName(r.name), rows, text };
}

export function blastHtml() {
  const m = model();
  const ch = S.data.changes || [];
  if (!m) return `<section class="pane empty blast-empty"><h2 class="sec-h">Blast radius</h2><p class="quiet">No correction, dispute or manual addition has been recorded yet. When one is, this view shows which packages it reaches and which it leaves untouched.</p></section>`;
  const { g, pk, slotText } = m;
  const affected = pk.filter((p) => p.affected), calm = pk.filter((p) => !p.affected);
  const kind = KIND[g.change.kind] || g.change.kind;
  const caption = affected.length
    ? `${joinAnd(affected.map((p) => roleName(p.recipient_role)))} ${affected.length > 1 ? "read" : "reads"} ${slotText}, so ${affected.length > 1 ? "their packages" : "its package"} changed.` +
      (calm.length ? ` ${joinAnd(calm.map((p) => roleName(p.recipient_role)))} ${calm.length > 1 ? "do" : "does"} not, so ${calm.length > 1 ? "those versions and acknowledgements stand" : `version ${calm[0].version_no || ""} and its acknowledgement stand`}.` : "")
    : `No package reads ${slotText}, so nothing changed.`;
  const sel = S.blastSel && S.blastSel.change === g.change.id ? S.blastSel : null;
  const isSel = (t, a, b) => sel && sel.type === t && (t === "change" || (sel.pkg === a && (t === "package" || sel.user === b)));
  const w = why(m, sel);
  const opts = ch.length > 1 ? `<label class="chg-pick">Change <select id="chg">${ch.map((c) => `<option value="${c.id}" ${c.id === g.change.id ? "selected" : ""}>${esc(KIND[c.kind] || c.kind)} at ${esc(hhmm(c.at))}, ${esc(c.id)}</option>`).join("")}</select></label>` : "";
  const cells = pk.map((p, i) => {
    const st = p.affected ? "affected" : "calm";
    return `<button class="bx-node bx-pkg is-${st}${isSel("package", p.package_id) ? " sel" : ""}" style="grid-row:${i + 1}" id="bx-p-${p.package_id}" data-bsel="package" data-pkg="${p.package_id}" aria-pressed="${!!isSel("package", p.package_id)}">
        <span class="bx-link ${p.reads_changed ? "on" : ""}">${p.reads_changed ? `Reads ${esc(slotText)}` : `Does not read ${esc(slotText)}`}</span>
        <span class="bx-title">${esc(roleName(p.recipient_role))}</span>
        ${pill(cap(p.label), p.affected ? "warn" : "ok")}
        <span class="bx-rev">${esc(revisionText(p))}</span>
        <span class="bx-hash">Hash <span class="mono">${esc(hash(p.content_hash, 10))}</span></span></button>
      <div class="bx-recips" style="grid-row:${i + 1}">${p.recipients.map((r) => {
        const prev = p.detail ? p.detail.deliveries.find((d) => d.user_id === r.user_id) : null;
        const k = r.acknowledged_at ? "ok" : r.overdue ? "bad" : "gold";
        return `<button class="bx-node bx-rec${isSel("recipient", p.package_id, r.user_id) ? " sel" : ""}" id="bx-r-${p.package_id}-${r.user_id}" data-bsel="recipient" data-pkg="${p.package_id}" data-user="${r.user_id}" aria-pressed="${!!isSel("recipient", p.package_id, r.user_id)}">
          <span class="bx-title sm">${esc(shortName(r.name))}</span>${pill(r.status + (r.overdue ? ", overdue" : ""), k)}
          ${prev && prev.acknowledged_at && p.affected ? `<span class="bx-prev">Previously acknowledged version ${p.detail.stale_version} at ${esc(hhmm(prev.acknowledged_at))}</span>` : ""}</button>`;
      }).join("") || `<p class="quiet">No recipient yet</p>`}</div>`;
  }).join("");
  return `<section class="blast" aria-labelledby="bx-h">
    <div class="bx-head"><div><h2 id="bx-h" class="sec-h">Blast radius</h2><p class="bx-caption" id="bx-caption">${esc(caption)}</p></div>${opts}</div>
    <div class="bx-stage" id="bx-stage" data-change="${g.change.id}">
      <svg class="bx-wires" id="bx-wires" aria-hidden="true"></svg>
      <div class="bx-grid" style="grid-template-rows:repeat(${pk.length}, auto)">
        <button class="bx-node bx-change${isSel("change") ? " sel" : ""}" id="bx-change" style="grid-row:1 / span ${pk.length}" data-bsel="change" aria-pressed="${!!isSel("change")}">
          <span class="bx-k">${esc(kind)} at ${esc(hhmm(g.change.at))}</span>
          <span class="bx-title lg">${esc(cap(slotText))}</span>
          ${diffLines(m.diff)}
          ${(() => { const c = (S.data.changes || []).find((x) => x.id === g.change.id); return c ? `<span class="bx-sub">Recorded by ${esc(who(c.actor))}</span>` : ""; })()}</button>
        ${cells}
      </div>
    </div>
    <div class="bx-legend"><span><i class="lg-amber" aria-hidden="true"></i>Dependency on the changed field</span><span><i class="lg-grey" aria-hidden="true"></i>Recipient holds this package</span><span>No line from the change: the package does not read that field</span></div>
    <div class="bx-inspect" aria-live="polite"><h3 class="sec-h sm">${esc(w.title)}</h3><p class="bx-why">${esc(w.text)}</p>
      <dl class="kv compact">${w.rows.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${/^(chg|pr|pkg)_/.test(v) || /^[0-9a-f]{16}$/.test(v) ? `<span class="mono">${esc(v)}</span>` : esc(v)}</dd></div>`).join("")}</dl>
      <p class="hint">Select any node to inspect it. Drawn from the engine's recorded change and dependency graph.</p></div>
  </section>`;
}

function drawWires(animate) {
  const stage = $("#bx-stage"), svg = $("#bx-wires");
  if (!stage || !svg) return;
  const m = model(); if (!m) return;
  const box = stage.getBoundingClientRect();
  const size = `${Math.round(box.width)}x${Math.round(box.height)}`;
  if (!animate && stage.dataset.size === size && svg.childElementCount) return;
  stage.dataset.size = size;
  if (!animate) stage.classList.remove("animate");
  svg.setAttribute("width", box.width); svg.setAttribute("height", box.height); svg.setAttribute("viewBox", `0 0 ${box.width} ${box.height}`);
  const at = (el, side) => { const r = el.getBoundingClientRect(); return [side === "r" ? r.right - box.left : r.left - box.left, r.top - box.top + r.height / 2]; };
  const curve = ([x1, y1], [x2, y2]) => { const dx = Math.max(24, (x2 - x1) * 0.5); return `M${x1},${y1} C${x1 + dx},${y1} ${x2 - dx},${y2} ${x2},${y2}`; };
  const ch = $("#bx-change");
  let out = "";
  for (const p of m.pk) {
    const pe = document.getElementById(`bx-p-${p.package_id}`);
    if (!pe) continue;
    if (p.reads_changed || p.affected) out += `<path class="w w-dep${p.affected ? " w-aff" : ""}" d="${curve(at(ch, "r"), at(pe, "l"))}"/>`;
    for (const r of p.recipients) {
      const re = document.getElementById(`bx-r-${p.package_id}-${r.user_id}`);
      if (re) out += `<path class="w w-hold${p.affected ? " w-aff" : ""}" d="${curve(at(pe, "r"), at(re, "l"))}"/>`;
    }
  }
  svg.innerHTML = out;
  if (animate) {
    stage.classList.remove("animate");
    $$("path.w-aff", svg).forEach((p, i) => { const L = p.getTotalLength(); p.style.setProperty("--len", L); p.style.setProperty("--delay", `${p.classList.contains("w-hold") ? 450 : 0}ms`); });
    void stage.offsetWidth; stage.classList.add("animate");
  }
}

let ro = null;
export function afterBlastRender() {
  const stage = $("#bx-stage");
  $$("[data-bsel]").forEach((b) => b.onclick = () => {
    const g = S.data.graph;
    S.blastSel = { change: g.change.id, type: b.dataset.bsel, pkg: b.dataset.pkg, user: b.dataset.user };
    const host = document.getElementById("v-blast"); const html = blastHtml();
    host.innerHTML = html; S.rendered["v-blast"] = html; afterBlastRender();
    const again = document.querySelector(`[data-bsel="${b.dataset.bsel}"]${b.dataset.pkg ? `[data-pkg="${b.dataset.pkg}"]` : ""}${b.dataset.user ? `[data-user="${b.dataset.user}"]` : ""}`);
    if (again) again.focus({ preventScroll: true });
  });
  const chg = $("#chg"); if (chg) chg.onchange = () => { S.changeId = chg.value; import("../app.js").then((m) => m.refresh(true)); };
  if (!stage) return;
  // Animate affected paths once, when a change id arrives that this browser tab has not yet shown.
  let seen = null; try { seen = sessionStorage.getItem("continuum-blast-seen"); } catch { /* ignore */ }
  const id = stage.dataset.change, animate = seen !== id;
  try { sessionStorage.setItem("continuum-blast-seen", id); } catch { /* ignore */ }
  requestAnimationFrame(() => drawWires(animate));
  if (ro) ro.disconnect();
  if (window.ResizeObserver) { ro = new ResizeObserver(() => requestAnimationFrame(() => drawWires(false))); ro.observe(stage); }
}
