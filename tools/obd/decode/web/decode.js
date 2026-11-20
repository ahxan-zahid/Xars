// Decoder & learning page. Talks only to /api/decode/* (read-only). Deep links: #codes/P0171, #raw/41 0C 1A F8,
// #reading/RPM, #learn/trims, #analyse/<log file>, #glossary/term. Add ?car=<folder> before the # to pick the car.
"use strict";

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const store = {
  get(k, d) { try { const v = localStorage.getItem("decode." + k); return v === null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem("decode." + k, JSON.stringify(v)); } catch { /* private mode: fine */ } },
};

async function api(path, params = {}) {
  const q = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== ""));
  const r = await fetch(`/api/decode/${path}${q.toString() ? "?" + q : ""}`);
  const data = await r.json().catch(() => ({ error: `HTTP ${r.status}` }));
  if (!r.ok && !data.error) data.error = `HTTP ${r.status}`;
  return data;
}
const car = () => $("#car").value;

// ------------------------------------------------------------------ tabs & routing
function show(tab) {
  $$(".sections button").forEach((b) => b.classList.toggle("on", b.dataset.tab === tab));
  $$(".tab").forEach((s) => s.classList.toggle("on", s.id === "tab-" + tab));
  const sec = $("#tab-" + tab);
  if (sec) { $("#page-title").textContent = sec.dataset.title; document.title = sec.dataset.title + " · Garage"; }
  if (tab === "readings" && !$("#read-out").childElementCount) loadReadings();
  if (tab === "learn" && !$("#learn-list").childElementCount) loadLessons();
  if (tab === "glossary" && !$("#gl-out").childElementCount) loadGlossary();
  if (tab === "analyse") loadLogs();
}
function go(tab, arg) {
  const h = "#" + tab + (arg ? "/" + encodeURIComponent(arg) : "");
  if (location.hash !== h) history.pushState(null, "", h);
  route();
}
function route() {
  const [tab, ...rest] = (location.hash.slice(1) || "codes").split("/");
  const arg = decodeURIComponent(rest.join("/"));
  show(tab || "codes");
  if (tab === "codes" && arg) { $("#code-in").value = arg; lookupCodes(arg); }
  if (tab === "raw" && arg) { $("#raw-in").value = arg; decodeRaw(arg); }
  if (tab === "reading" && arg) { show("readings"); openReading(arg); }
  if (tab === "learn" && arg) openLesson(arg);
  if (tab === "glossary" && arg) { $("#gl-filter").value = arg; loadGlossary(); }
  if (tab === "analyse" && arg) runAnalysis(arg);
}
window.addEventListener("popstate", route);
$$(".sections button").forEach((b) => b.addEventListener("click", () => go(b.dataset.tab)));

// Links inside rendered content: <button class="link" data-go="codes" data-arg="P0171">
document.addEventListener("click", (e) => {
  const t = e.target.closest("[data-go]");
  if (t) { e.preventDefault(); go(t.dataset.go, t.dataset.arg); }
});
const link = (tab, arg, text) => `<button class="link" data-go="${esc(tab)}" data-arg="${esc(arg)}">${esc(text ?? arg)}</button>`;
const termLinks = (terms) => terms.map((t) => link("glossary", t.split(/\s*[(/]/)[0], t)).join(", ");

// ------------------------------------------------------------------ codes
$("#code-form").addEventListener("submit", (e) => { e.preventDefault(); go("codes", $("#code-in").value.trim()); });

async function lookupCodes(text) {
  const out = $("#code-out");
  const codes = text.toUpperCase().match(/\b[PCBU][0-3][0-9A-F]{3}\b/g);
  if (!codes) {
    const r = await api("dtc/search", { q: text });
    out.innerHTML = r.results?.length
      ? `<div class="card"><h3>Codes matching “${esc(text)}”</h3><div class="table-wrap"><table>${r.results.map((h) =>
          `<tr><td>${link("codes", h.code)}</td><td>${esc(h.title)}</td><td class="sub">${h.guided ? "plain-language guide" : ""}</td></tr>`).join("")}</table></div></div>`
      : `<p class="err">No codes found for “${esc(text)}”. A code looks like P0171.</p>`;
    return;
  }
  const res = await Promise.all([...new Set(codes)].map((c) => api("dtc", { code: c, car: car() })));
  out.innerHTML = res.map(codeCard).join("");
}

function codeCard(d) {
  if (!d.valid) return `<p class="err">${esc(d.error)}</p>`;
  const sev = d.severity || "info";
  return `<article class="card">
    <div class="big-code">${esc(d.code)}</div>
    <h2>${esc(d.title || "No generic title")}</h2>
    ${d.title_source ? `<div class="sub">Title from ${esc(d.title_source)}</div>` : ""}
    <div class="struct">${d.structure.map((s) => `<div><b>${esc(s.char)}</b>${esc(s.means)}</div>`).join("")}</div>
    ${d.note ? `<div class="banner info">${esc(d.note)}</div>` : ""}
    ${d.stop_driving ? `<div class="banner stop">⚠ ${esc(d.stop_driving)}</div>` : ""}
    <div class="banner ${esc(sev)}">${esc(d.severity_text)}</div>
    ${d.meaning ? `<h3>What it means</h3><p>${esc(d.meaning)}</p>` : ""}
    ${d.causes?.length ? `<h3>Likely causes <span class="tag general">general, most common first</span></h3><ol>${d.causes.map((c) => `<li>${esc(c)}</li>`).join("")}</ol>` : ""}
    <h3>Checks, cheapest first</h3><ol>${d.checks.map((c) => `<li>${esc(c)}</li>`).join("")}</ol>
    ${d.diy ? `<h3>DIY and safety</h3><p>${esc(d.diy)}</p>` : ""}
    ${d.watch?.length ? `<h3>Watch these live readings</h3><p>${d.watch.map((w) => link("reading", w)).join(", ")}</p>` : ""}
    ${d.terms?.length ? `<h3>Terms</h3><p>${termLinks(d.terms)}</p>` : ""}
    <p class="sub">${esc(d.confidence || "")} ${esc(d.always)}</p>
  </article>`;
}

// ------------------------------------------------------------------ codes in the car (read / clear, via the live session)
async function post(path, body) {
  const r = await fetch(`/api/decode/${path}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  return r.json().catch(() => ({ error: `HTTP ${r.status}` }));
}
async function ccAvailability() {
  const st = await api("car-codes/available");
  const ok = st.live && (!car() || st.car === car());
  $("#cc-read").disabled = !ok;
  $("#cc-status").textContent = !st.live ? st.why
    : st.car !== car() ? `The live session is for ${st.car}. Pick that car at the top to read its codes.`
    : `Live session connected to ${st.car}. Reading is safe; clearing comes after, with checks and your confirmation.`;
}
$("#cc-read").addEventListener("click", async () => {
  const out = $("#cc-out");
  out.innerHTML = `<p class="sub">Reading…</p>`;
  const r = await post("car-codes/read", { car: car() });
  if (r.error) { out.innerHTML = `<div class="banner soon">${esc(r.error)}</div>`; return; }
  out.innerHTML = snapshotHtml(r.snapshot) + clearHtml(r);
  const word = $("#cc-word"), btn = $("#cc-clear");
  if (word) {
    word.addEventListener("input", () => (btn.disabled = word.value.trim() !== r.guidance.confirm_word));
    btn.addEventListener("click", async () => {
      btn.disabled = true;
      const res = await post("car-codes/clear", { car: car(), confirm: word.value.trim() });
      $("#cc-result").innerHTML = res.error ? `<div class="banner soon">${esc(res.error)}</div>` : resultHtml(res);
    });
  }
});
function snapshotHtml(s) {
  const st = s.status || {};
  const codes = [...s.stored.map((c) => [c, "stored"]), ...s.pending.map((c) => [c, "pending"])];
  return `<div class="stats" style="margin-top:14px">
      <div class="stat"><b class="${st.mil ? "bad" : ""}">${st.mil ? "On" : "Off"}</b><span>check-engine light</span></div>
      <div class="stat"><b>${s.stored.length}</b><span>stored codes</span></div>
      <div class="stat"><b>${s.pending.length}</b><span>pending codes</span></div>
      <div class="stat"><b>${s.distance_since_clear_km ?? "—"}</b><span>km since last clear</span></div>
    </div>
    ${codes.length ? `<div class="table-wrap"><table><tr><th>Code</th><th>Kind</th><th>Meaning</th></tr>${codes.map(([c, k]) => {
      const e = s.codes_explained[c] || {};
      return `<tr><td>${link("codes", c)}</td><td>${k}</td><td>${esc(e.title || "Maker-specific: look up for this model")}
        ${e.stop_driving ? `<div class="banner stop">${esc(e.stop_driving)}</div>` : ""}</td></tr>`;
    }).join("")}</table></div>` : ""}
    ${s.freeze_frame_code ? `<h3>Freeze frame: when ${esc(s.freeze_frame_code)} was set</h3><dl class="kv">${Object.entries(s.freeze_frame).map(([k, v]) =>
      `<dt>${link("reading", k, k)}</dt><dd>${esc(v)}</dd>`).join("")}</dl>` : ""}
    ${st.incomplete?.length ? `<p class="sub">Self-tests not complete: ${esc(st.incomplete.join(", "))}</p>` : ""}`;
}
function clearHtml(r) {
  if (r.blockers.length) {
    return `<h3>Clearing</h3>${r.blockers.map((b) => `<div class="banner info">${esc(b)}</div>`).join("")}`;
  }
  const g = r.guidance;
  return `<h3>Clear these codes?</h3>
    <div class="banner soon"><div><b>Clearing doesn't fix anything.</b> If the fault is still there, the code comes back.
      Everything above is saved to the car's log folder before anything is erased.</div></div>
    <div class="cols">
      <div><div class="label">It erases</div><ul>${g.erases.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>
      <div><div class="label">Makes sense</div><ul>${g.when.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
        <div class="label" style="margin-top:10px">Don't clear</div><ul>${g.when_not.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>
    </div>
    <div class="row" style="margin-top:12px">
      <input id="cc-word" placeholder="Type ${esc(g.confirm_word)} to confirm" autocomplete="off" spellcheck="false" style="max-width:260px">
      <button class="btn danger-outline" id="cc-clear" disabled>Clear codes</button>
    </div>
    <div id="cc-result"></div>`;
}
function resultHtml(res) {
  const cls = res.outcome === "cleared" ? "info" : res.outcome === "blocked" || res.outcome === "not_confirmed" ? "soon" : "stop";
  return `<div class="banner ${cls}"><div><b>${esc(res.outcome.replace("_", " "))}.</b> ${esc(res.message)}</div></div>
    ${res.before_file ? `<p class="sub">Saved before: <code>${esc(res.before_file.split("/").slice(-3).join("/"))}</code><br>
      Saved after: <code>${esc((res.after_file || "").split("/").slice(-3).join("/"))}</code></p>` : ""}
    ${res.next ? `<p class="sub">${esc(res.next)}</p>` : ""}`;
}

// ------------------------------------------------------------------ readings
let READINGS = [];
async function loadReadings() {
  const r = await api("readings", { car: car() });
  READINGS = r.readings || [];
  renderReadings();
}
function readingCard(x) {
  return `<article class="card" id="r-${esc(x.name)}">
    <h2>${esc(x.title)}</h2><div class="sub mono">${esc(x.name)}${x.pid ? ` · PID ${esc(x.pid)}` : ""}${x.unit ? ` · ${esc(x.unit)}` : ""}</div>
    <p>${esc(x.meaning)}</p>
    ${x.tells_you ? `<p><b>Tells you:</b> ${esc(x.tells_you)}</p>` : ""}
    ${x.general_range ? `<p><span class="tag general">general</span> ${esc(x.general_range)}</p>` : ""}
    ${x.car_range ? `<p><span class="tag car">this car</span> ${esc(x.car_range)} <span class="sub">(source: ${esc(x.source)})</span>
      ${/UNVERIFIED/.test(x.source) ? '<span class="tag unv">unverified</span>' : ""}</p>` : ""}
    ${x.car_note ? `<p class="sub">${esc(x.car_note)}</p>` : ""}
    ${x.terms?.length ? `<p class="sub">Terms: ${termLinks(x.terms)}</p>` : ""}
    ${x.lesson ? `<p class="sub">Lesson: ${link("learn", x.lesson, LESSON_TITLES[x.lesson] || x.lesson)}</p>` : ""}
  </article>`;
}
function renderReadings() {
  const f = $("#read-filter").value.toLowerCase();
  const list = READINGS.filter((x) => !f || `${x.name} ${x.title} ${x.meaning}`.toLowerCase().includes(f));
  $("#read-out").innerHTML = list.map(readingCard).join("") || `<p class="sub">No readings match.</p>`;
}
$("#read-filter").addEventListener("input", renderReadings);
async function openReading(name) {
  if (!READINGS.length) await loadReadings();
  $("#read-filter").value = name;
  renderReadings();
}

// ------------------------------------------------------------------ raw
$("#raw-form").addEventListener("submit", (e) => { e.preventDefault(); go("raw", $("#raw-in").value.trim()); });
api("raw/examples").then((r) => {
  $("#raw-examples").innerHTML = (r.examples || []).map((x) =>
    `<button class="chip" data-go="raw" data-arg="${esc(x.hex)}" title="${esc(x.hex)}">${esc(x.label)}</button>`).join("");
});

function valueBlock(d) {
  const v = d.value;
  if (d.name === "STATUS") {
    return `<div class="result-value">${v.mil ? '<span class="bad">Check-engine light ON</span>' : '<span class="ok">Light off</span>'} · ${v.dtc_count} code(s)</div>
      <div class="table-wrap"><table><tr><th>Self-test</th><th>Type</th><th>Status</th></tr>${v.monitors.map((m) =>
        `<tr><td>${esc(m.name)}</td><td class="sub">${esc(m.type)}</td><td class="${m.complete ? "ok" : "warn"}">${m.complete ? "complete" : "not complete"}</td></tr>`).join("")}</table></div>
      <p class="sub">Lesson: ${link("learn", "monitors", "Self-tests (readiness monitors)")}</p>`;
  }
  if (Array.isArray(v) && d.name.endsWith("_DTCS")) {
    return `<div class="result-value">${v.length ? v.map((c) => link("codes", c)).join(" ") : "No codes"}</div>`;
  }
  if (v && v.supported) {
    return `<p>${v.supported.length} PIDs flagged. ${v.more_follow ? "The last one means another bitmap follows." : ""}</p>
      <div class="chips">${v.supported.map((p) => p.name && !p.name.startsWith("next")
        ? `<button class="chip mono" data-go="reading" data-arg="${esc(p.name)}">${esc(p.pid)} ${esc(p.name)}</button>`
        : `<span class="chip mono">${esc(p.pid)} ${esc(p.name || "")}</span>`).join("")}</div>`;
  }
  const shown = typeof v === "object" && v !== null ? JSON.stringify(v) : v;
  return `<div class="result-value">${esc(shown)}<span class="unit">${esc(d.unit || "")}</span></div>
    ${d.sensor_trim !== undefined ? `<p class="sub">Sensor's own trim byte: ${d.sensor_trim === null ? "not used (FF)" : esc(d.sensor_trim) + "%"}</p>` : ""}
    ${d.name && READING_NAMES.has(d.name) ? `<p class="sub">What it means: ${link("reading", d.name)}</p>` : ""}`;
}
async function decodeRaw(text) {
  const d = await api("raw", { hex: text });
  const out = $("#raw-out");
  if (d.error) { out.innerHTML = `<p class="err">${esc(d.error)}</p>`; return; }
  out.innerHTML = `<article class="card">
    <div class="bytes">${(d.roles || []).map((b) => `<div class="byte ${esc(b.role)}"><b>${esc(b.hex)}</b><small>${esc(b.label)}</small></div>`).join("")}</div>
    <p>${esc(d.intro)}</p><p class="sub">${esc(d.framing)}</p>
    <h3>${esc(d.name)}</h3>${valueBlock(d)}
    <h3>The maths</h3><div class="steps">${(d.steps || []).map(esc).join("\n")}</div>
    ${d.leftover ? `<p class="sub">Leftover ${esc(d.leftover)}: ${esc(d.leftover_note)}</p>` : ""}
  </article>`;
}

// ------------------------------------------------------------------ analyse
async function loadLogs() {
  const sel = $("#log-pick");
  if (!car()) { sel.innerHTML = `<option value="">Choose a car at the top first</option>`; return; }
  const r = await api("logs", { car: car() });
  const logs = r.logs || [];
  sel.innerHTML = logs.length ? logs.map((l) => `<option value="${esc(l.file)}">${esc(l.file)} (${l.kb} kB)</option>`).join("")
    : `<option value="">No saved drives for this car yet</option>`;
}
$("#log-go").addEventListener("click", () => { if ($("#log-pick").value) go("analyse", $("#log-pick").value); });
async function runAnalysis(log) {
  await loadLogs();
  if ([...$("#log-pick").options].some((o) => o.value === log)) $("#log-pick").value = log;
  $("#an-out").innerHTML = `<p class="sub">Analysing…</p>`;
  renderAnalysis(await api("analyse", { car: car(), log }));
}
function findingCard(f) {
  return `<article class="card finding v-${esc(f.verdict)}-card">
    <h2><span class="verdict v-${esc(f.verdict)}">${esc(VERDICT[f.verdict] || f.verdict)}</span>${esc(f.title)}</h2>
    ${f.value ? `<div class="value-line">${esc(f.value)}</div>` : ""}
    <p>${esc(f.detail)}</p>
    ${f.alternatives.length ? `<h3>Possible causes, most likely first</h3><ol>${f.alternatives.map((x) => `<li>${esc(x)}</li>`).join("")}</ol>` : ""}
    ${f.next_check ? `<p><b>Next check:</b> ${esc(f.next_check)}</p>` : ""}
    ${f.id === "stalls" ? stallTable(f.evidence.events) : ""}
    <p class="sub">Basis: ${esc(f.basis)}${f.terms.length ? " · Terms: " + termLinks(f.terms) : ""}</p>
  </article>`;
}
const VERDICT = { ok: "Looks normal", info: "Info", unknown: "Inconclusive", check: "Worth checking", fail: "Problem" };
function stallTable(ev) {
  return `<div class="table-wrap"><table><tr><th>At</th><th>Coolant</th><th>Lever</th><th>AC</th><th>Lights + fan</th><th>RPM before (min / typical)</th><th>Was moving</th><th>Notes nearby</th></tr>
    ${ev.map((e) => `<tr><td>${e.minutes_since_start} min</td><td>${e.coolant ?? "—"} °C</td><td>${esc(e.lever ?? "?")}</td>
      <td>${e.ac === null ? "?" : e.ac ? "on" : "off"}</td><td>${e.lights_fan == null ? "?" : e.lights_fan ? "on" : "off"}</td><td>${e.rpm_before_min ?? "—"} / ${e.rpm_before_med ?? "—"}</td>
      <td>${e.was_moving ? "yes" : "no"}</td><td>${esc(e.notes_near.join("; "))}</td></tr>`).join("")}</table></div>`;
}
function renderAnalysis(a) {
  const out = $("#an-out");
  if (a.error) { out.innerHTML = `<p class="err">${esc(a.error)}</p>`; return; }
  const o = a.overview;
  const lever = Object.entries(a.idle_by_lever || {});
  out.innerHTML = `
    <div class="stats">
      ${stat(o.duration_min, "minutes")}${stat(o.distance_km, "km")}${stat(o.idle_min, "min idling")}
      ${stat(o.max_speed ?? "—", "max km/h")}${stat(o.cycle_s ?? "—", "s per cycle")}${stat(o.rows, "rows")}
    </div>
    ${a.safety.map(findingCard).join("")}
    ${charts(a.series, a.marks)}
    ${a.findings.map(findingCard).join("")}
    ${lever.length ? `<article class="card"><h3>Warm idle by lever position (from your notes)</h3><div class="table-wrap"><table>
      <tr><th>Lever</th><th>Typical rpm</th><th>Lowest 5%</th><th>Readings</th></tr>
      ${lever.map(([k, v]) => `<tr><td>${esc(k)}</td><td>${v.median}</td><td>${v.low}</td><td>${v.n}</td></tr>`).join("")}</table></div></article>` : ""}
    <p class="sub">${esc(a.caveat)}</p>`;
}
const stat = (v, l) => `<div class="stat"><b>${esc(v)}</b><span>${esc(l)}</span></div>`;

// Tiny dependency-free SVG line charts.
const SERIES = [
  { title: "Engine speed and road speed", lines: [["RPM", "#8ab8ff", "rpm"], ["SPEED", "#3ddc97", "km/h", 50]] },
  { title: "Coolant temperature", lines: [["COOLANT_TEMP", "#ffb547", "°C"]] },
  { title: "Fuel trims (+ = adding fuel)", lines: [["SHORT_FUEL_TRIM_1", "#8ab8ff", "short %"], ["LONG_FUEL_TRIM_1", "#ff7ad9", "long %"]], zero: true },
];
function charts(s, marks) {
  if (!s || !s.t || s.t.length < 2) return "";
  return SERIES.filter((c) => c.lines.some(([n]) => s[n])).map((c) => {
    const W = 900, H = 150, P = 6;
    const t0 = s.t[0], t1 = s.t[s.t.length - 1];
    const x = (t) => P + (t - t0) / (t1 - t0 || 1) * (W - 2 * P);
    const paths = c.lines.filter(([n]) => s[n]).map(([n, col, unit, scale]) => {
      const vals = s[n].filter((v) => v !== null);
      let lo = Math.min(...vals), hi = Math.max(...vals);
      if (c.zero) { const m = Math.max(Math.abs(lo), Math.abs(hi), 10); lo = -m; hi = m; }
      if (hi === lo) hi = lo + 1;
      const y = (v) => H - P - (v - lo) / (hi - lo) * (H - 2 * P);
      let d = "", pen = false;
      s[n].forEach((v, i) => {
        if (v === null) { pen = false; return; }
        d += (pen ? "L" : "M") + x(s.t[i]).toFixed(1) + "," + y(v).toFixed(1);
        pen = true;
      });
      return { d, col, label: `${n.replace(/_/g, " ").toLowerCase()} (${unit}, ${Math.round(lo)}–${Math.round(hi)})`, zeroY: c.zero ? y(0) : null };
    });
    const zero = paths[0]?.zeroY != null ? `<line x1="0" x2="${W}" y1="${paths[0].zeroY}" y2="${paths[0].zeroY}" stroke="rgba(255,255,255,.18)" stroke-dasharray="4 4"/>` : "";
    const mk = (marks || []).map((m) => `<g><line x1="${x(m.t)}" x2="${x(m.t)}" y1="0" y2="${H}" stroke="${m.note.includes("STALL") ? "#ff5257" : "rgba(255,255,255,.2)"}"/>
      <title>${esc(m.note)} at ${m.t} s</title></g>`).join("");
    return `<div class="chart-wrap"><h4>${esc(c.title)}</h4>
      <svg class="chart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="${esc(c.title)}">${zero}${mk}
      ${paths.map((p) => `<path d="${p.d}" fill="none" stroke="${p.col}" stroke-width="1.6" vector-effect="non-scaling-stroke"/>`).join("")}</svg>
      <div class="legend">${paths.map((p) => `<span><i style="background:${p.col}"></i>${esc(p.label)}</span>`).join("")}<span>vertical lines = your notes (red = stall)</span></div></div>`;
  }).join("");
}

// ------------------------------------------------------------------ learn
let LESSONS = [];
const LESSON_TITLES = {};
const done = () => store.get("done", {});
async function loadLessons() {
  const r = await api("lessons", { car: car() });
  LESSONS = r.lessons || [];
  LESSONS.forEach((l) => (LESSON_TITLES[l.id] = l.title));
  renderLessonList();
}
function renderLessonList(active) {
  const d = done();
  const n = LESSONS.filter((l) => d[l.id]).length;
  $("#learn-list").innerHTML = `<p class="sub progress">${n} of ${LESSONS.length} lessons done (saved in this browser only)</p>` +
    LESSONS.map((l) => `<button class="lesson-card ${l.id === active ? "active" : ""}" data-go="learn" data-arg="${esc(l.id)}">
      <span>${esc(l.title)} ${d[l.id] ? '<span class="done">✓</span>' : ""}</span><small>${l.minutes} min · ${l.quiz.length} questions</small></button>`).join("");
}
async function openLesson(id) {
  if (!LESSONS.length) await loadLessons();
  const L = LESSONS.find((l) => l.id === id);
  if (!L) return;
  renderLessonList(id);
  $("#lesson").innerHTML = `<article class="card">
    <div class="label">Lesson · ${L.minutes} min</div><h2>${esc(L.title)}</h2>
    ${L.sections.map((s) => `<h3>${esc(s.heading)}</h3><p>${esc(s.text)}</p>`).join("")}
    ${L.on_your_car ? `<h3>On your car</h3><p class="oncar">${esc(L.on_your_car)}</p>` : `<p class="sub">Pick a car at the top to see how this applies to it.</p>`}
    <h3>Try it</h3><div class="chips">${L.try.map((t) =>
      `<button class="chip ${t.kind === "raw" ? "mono" : ""}" data-go="${t.kind === "reading" ? "reading" : t.kind === "code" ? "codes" : "raw"}" data-arg="${esc(t.value)}">${esc(t.value)}</button>`).join("")}</div>
    <h3>Check yourself</h3><div id="lq">${quizHtml(L.quiz, "lq")}</div>
  </article>`;
  bindQuiz($("#lq"), L.quiz, () => { const d = done(); d[id] = true; store.set("done", d); renderLessonList(id); });
  $("#lesson").scrollIntoView({ behavior: "smooth", block: "start" });
}
function quizHtml(qs, key) {
  return qs.map((q, i) => `<div class="quiz" data-i="${i}"><div class="quiz-q">${i + 1}. ${esc(q.q)}</div>
    <div class="quiz-opts">${q.options.map((o, j) => `<button data-q="${i}" data-o="${j}">${esc(o)}</button>`).join("")}</div>
    <div class="why" hidden></div></div>`).join("");
}
function bindQuiz(root, qs, onAllRight) {
  const right = new Set();
  root.addEventListener("click", (e) => {
    const b = e.target.closest("button[data-q]");
    if (!b) return;
    const i = +b.dataset.q, j = +b.dataset.o, q = qs[i];
    const box = root.querySelector(`.quiz[data-i="${i}"]`);
    const ok = j === q.answer;
    b.classList.add(ok ? "right" : "wrong");
    const why = box.querySelector(".why");
    why.hidden = false;
    why.textContent = (ok ? "Right. " : "Not quite. ") + (ok ? q.why : "Try another option.");
    if (ok) { right.add(i); if (right.size === qs.length && onAllRight) onAllRight(); }
  });
}

// ------------------------------------------------------------------ glossary
let GLOSS = [];
async function loadGlossary() {
  if (!GLOSS.length) GLOSS = (await api("glossary")).terms || [];
  const f = $("#gl-filter").value.toLowerCase();
  const list = GLOSS.filter((g) => !f || (g.term + " " + g.definition).toLowerCase().includes(f));
  $("#gl-out").innerHTML = list.map((g) => `<dt>${esc(g.term)}</dt><dd>${esc(g.definition)}</dd>`).join("")
    || `<p class="sub">No terms match.</p>`;
}
$("#gl-filter").addEventListener("input", loadGlossary);
$("#gl-quiz").addEventListener("click", async () => {
  const qs = (await api("quiz", { n: 5 })).questions || [];
  const root = $("#gl-quiz-out");
  root.innerHTML = `<article class="card"><h3 style="margin-top:0">Which term fits?</h3>${quizHtml(qs.map((q) => ({ ...q, why: q.why })), "gq")}</article>`;
  bindQuiz(root, qs.map((q) => ({ ...q, why: "It's " + q.why + "." })));
});

// ------------------------------------------------------------------ start
const READING_NAMES = new Set();
(async function start() {
  const r = await api("cars");
  const sel = $("#car");
  (r.cars || []).forEach((c) => sel.insertAdjacentHTML("beforeend", `<option value="${esc(c.id)}">${esc(c.name)}${c.logs ? ` (${c.logs} drives)` : ""}</option>`));
  const saved = new URLSearchParams(location.search).get("car") ?? store.get("car", null);
  if (saved !== null && [...sel.options].some((o) => o.value === saved)) sel.value = saved;
  else if ((r.cars || []).length === 1) sel.value = r.cars[0].id;
  sel.addEventListener("change", () => {
    store.set("car", sel.value);
    $("#read-out").innerHTML = ""; $("#learn-list").innerHTML = ""; LESSONS = [];
    const tab = $(".sections button.on").dataset.tab;
    show(tab);
    if (tab === "codes" && $("#code-in").value) lookupCodes($("#code-in").value);
    $("#cc-out").innerHTML = "";
    ccAvailability();
  });
  (await api("readings")).readings?.forEach((x) => READING_NAMES.add(x.name));
  api("lessons").then((l) => (l.lessons || []).forEach((x) => (LESSON_TITLES[x.id] = x.title)));
  // Garage / Live links only make sense when this page is served by the dashboard.
  fetch("/api/cars").then((x) => { if (x.ok) $$(".dash-only").forEach((a) => (a.hidden = false)); }).catch(() => {});
  route();
  ccAvailability();
})();
