'use strict';
/* Garage telemetry: garage, car history, session charts, and the live cluster.
   Talks to server.py: JSON under /api, live readings over Server-Sent Events at /events. */

const STALE_S = 20;      // a live reading older than this is dimmed
const HISTORY_S = 1800;  // keep 30 min for the live trend chart
const MAIN_READINGS = ['RPM', 'SPEED', 'THROTTLE_POS', 'ENGINE_LOAD', 'COOLANT_TEMP', 'INTAKE_PRESSURE', 'TIMING_ADVANCE',
  'SHORT_FUEL_TRIM_1', 'LONG_FUEL_TRIM_1', 'O2_B1S1', 'INTAKE_TEMP', 'ELM_VOLTAGE', 'CONTROL_MODULE_VOLTAGE'];

// How each main reading is shown. dec = decimals; min/max = range of its little bar.
const READINGS = {
  SPEED:             { dec: 0, min: 0, max: 140 },
  THROTTLE_POS:      { dec: 0, min: 0, max: 100 },
  ENGINE_LOAD:       { dec: 0, min: 0, max: 100 },
  COOLANT_TEMP:      { dec: 0 },
  VOLTAGE:           { dec: 1 },
  INTAKE_PRESSURE:   { dec: 0, min: 0, max: 110 },
  TIMING_ADVANCE:    { dec: 1, min: -10, max: 45 },
  SHORT_FUEL_TRIM_1: { dec: 1, trim: true },
  LONG_FUEL_TRIM_1:  { dec: 1, trim: true },
  O2_B1S1:           { dec: 2 },
  INTAKE_TEMP:       { dec: 0, min: -10, max: 70 },
};

// Names and units for any reading (python-OBD names). Used by "everything else" and history charts.
const NAMES = {
  RPM: ['Engine speed', 'r/min'], SPEED: ['Speed', 'km/h'], THROTTLE_POS: ['Throttle', '%'], ENGINE_LOAD: ['Engine load', '%'],
  COOLANT_TEMP: ['Coolant', '°C'], INTAKE_PRESSURE: ['Intake pressure', 'kPa'], TIMING_ADVANCE: ['Ignition timing', '°'],
  SHORT_FUEL_TRIM_1: ['Short-term trim', '%'], LONG_FUEL_TRIM_1: ['Long-term trim', '%'], O2_B1S1: ['O2 sensor 1', 'V'],
  O2_B1S2: ['O2 sensor 2', 'V'], INTAKE_TEMP: ['Intake air', '°C'], ELM_VOLTAGE: ['Battery (adapter)', 'V'],
  CONTROL_MODULE_VOLTAGE: ['ECU voltage', 'V'], MAF: ['Air flow (MAF)', 'g/s'], FUEL_RATE: ['Fuel rate', 'L/h'],
  BAROMETRIC_PRESSURE: ['Outside air pressure', 'kPa'], AMBIANT_AIR_TEMP: ['Outside air', '°C'], FUEL_LEVEL: ['Fuel level', '%'],
  RUN_TIME: ['Engine run time', 's'], ABSOLUTE_LOAD: ['Absolute load', '%'], RELATIVE_THROTTLE_POS: ['Relative throttle', '%'],
  COMMANDED_EQUIV_RATIO: ['Commanded air-fuel ratio', 'λ'], FUEL_STATUS: ['Fuel system', ''],
  DISTANCE_SINCE_DTC_CLEAR: ['Distance since codes cleared', 'km'], DISTANCE_W_MIL: ['Distance with warning light', 'km'],
};
function nameOf(k) {
  if (NAMES[k]) return NAMES[k][0];
  const s = k.toLowerCase().replace(/_/g, ' ');
  return s.charAt(0).toUpperCase() + s.slice(1);
}
function unitOf(k) {
  if (NAMES[k]) return NAMES[k][1];
  if (/TEMP/.test(k)) return '°C';
  if (/PRESSURE/.test(k)) return 'kPa';
  if (/(POS|LOAD|TRIM|LEVEL)/.test(k)) return '%';
  if (/^O2_.*(VOLTAGE)?$/.test(k) && !/CURRENT/.test(k)) return 'V';
  if (/DISTANCE/.test(k)) return 'km';
  return '';
}

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const enc = encodeURIComponent;

// ------------------------------------------------------------------ api

async function api(method, url, body) {
  const opt = { method, headers: {} };
  if (body !== undefined) { opt.headers['Content-Type'] = 'application/json'; opt.body = JSON.stringify(body); }
  const r = await fetch(url, opt);
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || `Request failed (${r.status})`);
  return data;
}

// ------------------------------------------------------------------ format helpers

function fmtClock(s) {
  s = Math.max(0, Math.floor(s));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60;
  return (h ? h + ':' + String(m).padStart(2, '0') : String(m)) + ':' + String(sec).padStart(2, '0');
}
function fmtDur(s) {
  if (s == null) return '—';
  s = Math.round(s);
  if (s < 60) return s + ' s';
  const h = Math.floor(s / 3600), m = Math.round((s % 3600) / 60);
  return h ? `${h} h ${String(m).padStart(2, '0')} min` : `${m} min`;
}
function fmtDate(iso, withYear = true) {
  if (!iso) return '—';
  const d = new Date(iso);
  if (isNaN(d)) return iso;
  return d.toLocaleString('en-GB', { day: 'numeric', month: 'short', ...(withYear ? { year: 'numeric' } : {}), hour: '2-digit', minute: '2-digit' });
}
const n0 = (v, unit = '') => (v == null ? '—' : Math.round(v).toLocaleString('en-GB') + unit);
const n1 = (v, unit = '') => (v == null ? '—' : (Math.round(v * 10) / 10).toLocaleString('en-GB') + unit);

// ================================================================== LIVE STATE

const L = {
  meta: { status: 'idle' },
  car: null,
  vals: {}, text: {}, shown: {},
  now: 0, rxAt: performance.now(),
  hist: [], o2: [], marks: [],
  win: 60, online: false, alertsKey: '',
  tachMax: 8000, idle: null, lever: [],
};

function nowEst() {
  if (!['live', 'demo', 'replay', 'nodata'].includes(L.meta.status) || !L.online) return L.now;
  return L.now + ((performance.now() - L.rxAt) / 1000) * (L.meta.speed || 1);
}
function getVal(name) {
  if (name === 'VOLTAGE') return L.vals.ELM_VOLTAGE || L.vals.CONTROL_MODULE_VOLTAGE;
  return L.vals[name];
}
function isSupported(name) {
  const sup = L.meta.supported;
  if (!sup) return true;
  if (name === 'VOLTAGE') return sup.includes('ELM_VOLTAGE') || sup.includes('CONTROL_MODULE_VOLTAGE');
  return sup.includes(name);
}
const sessionActive = () => !['idle', 'ended'].includes(L.meta.status);

function connectStream() {
  const es = new EventSource('/events');
  es.addEventListener('reset', (e) => onReset(JSON.parse(e.data)));
  es.addEventListener('meta', (e) => onMeta(JSON.parse(e.data)));
  es.addEventListener('frame', (e) => onFrame(JSON.parse(e.data)));
  es.addEventListener('mark', (e) => onMark(JSON.parse(e.data)));
  es.onopen = () => { L.online = true; renderStatus(); };
  es.onerror = () => { L.online = false; renderStatus(); };
}

function onReset(m) {
  Object.assign(L, { vals: {}, text: {}, shown: {}, now: 0, hist: [], o2: [], marks: [], alertsKey: '', stallAt: null });
  const car = (m.session && m.session.car) || null;
  const carKey = car ? JSON.stringify([car.id, car.tach_max_rpm, car.idle_rpm_spec, car.lever]) : '';
  L.car = car;
  if (carKey !== L.carKey) { L.carKey = carKey; applyCar(car); }
  renderMarks();
  onMeta(m);
}

function onMeta(m) {
  L.meta = m;
  document.body.classList.toggle('no-session', m.status === 'idle');
  $('#protocol').textContent = m.protocol || '—';
  const lf = m.logfile || (m.status === 'demo' ? 'Not saved' : '—');
  $('#logfile').textContent = lf;
  $('#logfile').title = m.logfile || '';
  const s = m.session || {};
  const kinds = { live: 'Live', demo: 'Demo', replay: 'Replay' };
  $('#live-kind').textContent = kinds[s.kind] || 'Live';
  $('#live-car').textContent = s.car ? s.car.name : (s.kind === 'demo' ? 'Demo car' : '—');
  renderStatus();
  renderMore();
  if (current.view === 'live') showLiveBody();
  if (current.view === 'garage') renderGarageLiveFlags();
}

function onFrame(f) {
  const e = f.elapsed;
  L.now = Math.max(L.now, e);
  if (e >= L.now - 0.01) L.rxAt = performance.now();
  for (const [k, v] of Object.entries(f.values)) {
    if (typeof v === 'number') { if (!L.vals[k] || e >= L.vals[k].at) L.vals[k] = { v, at: e }; }
    else if (v !== '' && v != null) L.text[k] = { v: String(v), at: e };
  }
  if ('RPM' in f.values || 'SPEED' in f.values) {
    const point = { e, rpm: f.values.RPM ?? L.vals.RPM?.v, speed: f.values.SPEED ?? L.vals.SPEED?.v };
    const last = L.hist[L.hist.length - 1];
    if (!last || e > last.e) L.hist.push(point);
    else {  // arrived out of order: slot it in by time instead of dropping it
      let i = L.hist.length - 1;
      while (i >= 0 && L.hist[i].e > e) i--;
      if (i < 0 || L.hist[i].e !== e) L.hist.splice(i + 1, 0, point);
    }
  }
  if (typeof f.values.O2_B1S1 === 'number') L.o2.push({ e, v: f.values.O2_B1S1 });
  while (L.hist.length && L.hist[0].e < L.now - HISTORY_S) L.hist.shift();
  while (L.o2.length && L.o2[0].e < L.now - 120) L.o2.shift();
}

function onMark(m) {
  if (L.marks.some((x) => x.elapsed === m.elapsed && x.note === m.note)) return;
  L.marks.push(m);
  L.marks.sort((a, b) => a.elapsed - b.elapsed);
  if (L.marks.length > 300) L.marks.shift();
  if (m.auto && m.note === 'STALL?' && L.meta.status !== 'replay') {
    L.stallAt = { elapsed: m.elapsed, clock: m.clock, until: performance.now() + 15000 };
  }
  renderMarks();
}

async function sendMark(note) {
  try { await api('POST', '/mark', { note }); } catch (_) { /* status pill already shows the server is gone */ }
}

// ------------------------------------------------------------------ status pill

const STATUS = {
  idle: 'No session', starting: 'Starting', connecting: 'Connecting', live: 'Live', nodata: 'No data',
  demo: 'Demo', replay: 'Replay', ended: 'Replay ended',
};
function renderStatus() {
  const el = $('#status');
  let state = L.meta.status || 'idle';
  let label = STATUS[state] || state;
  const s = L.meta.session || {};
  let detail = L.meta.detail || '';
  if (s.car && ['live', 'demo', 'connecting', 'nodata', 'starting'].includes(state)) detail = s.car.name + (detail ? ' · ' + detail : '');
  if (state === 'idle') detail = '';
  if (!L.online) { state = 'offline'; label = 'Offline'; detail = 'Dashboard server stopped. Is server.py running?'; }
  el.dataset.state = state;
  $('#status-label').textContent = label;
  $('#status-detail').textContent = detail;
  el.title = detail;
  const dot = $('#live-dot');
  dot.className = 'tab-dot' + (state === 'live' || state === 'nodata' || state === 'connecting' ? ' live' : state === 'demo' ? ' demo' : state === 'replay' ? ' replay' : '');
  const waiting = !L.online || ['connecting', 'nodata', 'starting'].includes(state);
  $('#tach').classList.toggle('waiting', waiting);
  $('#tach-overlay').textContent = !L.online ? 'Server offline' : state === 'nodata' ? 'Car not answering' : 'Waiting for the car';
}

// ------------------------------------------------------------------ tachometer

const C = 220, R = 182;
const SVGNS = 'http://www.w3.org/2000/svg';
const polar = (r, deg) => { const a = (deg * Math.PI) / 180; return [C + r * Math.sin(a), C - r * Math.cos(a)]; };
const rpmDeg = (rpm) => -135 + 270 * clamp(rpm / L.tachMax, 0, 1);
function arc(r, a0, a1) {
  const [x0, y0] = polar(r, a0), [x1, y1] = polar(r, a1);
  return `M${x0.toFixed(2)} ${y0.toFixed(2)} A${r} ${r} 0 ${a1 - a0 > 180 ? 1 : 0} 1 ${x1.toFixed(2)} ${y1.toFixed(2)}`;
}
function svg(tag, attrs, parent) {
  const n = document.createElementNS(SVGNS, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  if (parent) parent.appendChild(n);
  return n;
}

const tach = {};
function buildTach() {
  const root = $('#tach-svg');
  root.innerHTML = '';
  const defs = svg('defs', {}, root);
  const g = svg('linearGradient', { id: 'tg', gradientUnits: 'userSpaceOnUse', x1: 40, y1: 400, x2: 420, y2: 60 }, defs);
  svg('stop', { offset: '0', 'stop-color': css('--accent-deep') }, g);
  svg('stop', { offset: '0.6', 'stop-color': css('--accent') }, g);
  svg('stop', { offset: '1', 'stop-color': '#ffffff' }, g);
  const f = svg('filter', { id: 'glow', x: '-20%', y: '-20%', width: '140%', height: '140%' }, defs);
  svg('feGaussianBlur', { stdDeviation: 5, result: 'b' }, f);
  const merge = svg('feMerge', {}, f);
  svg('feMergeNode', { in: 'b' }, merge);
  svg('feMergeNode', { in: 'SourceGraphic' }, merge);
  const rg = svg('radialGradient', { id: 'face', cx: '50%', cy: '42%', r: '55%' }, defs);
  svg('stop', { offset: '0', 'stop-color': 'rgba(255,255,255,0.045)' }, rg);
  svg('stop', { offset: '1', 'stop-color': 'rgba(255,255,255,0)' }, rg);

  svg('circle', { cx: C, cy: C, r: 214, fill: 'url(#face)', stroke: 'rgba(255,255,255,0.06)', 'stroke-width': 1 }, root);
  svg('path', { d: arc(150, -135, 135), fill: 'none', stroke: 'rgba(255,255,255,0.05)', 'stroke-width': 1, 'stroke-dasharray': '1 5' }, root);

  const major = L.tachMax > 10000 ? 2000 : 1000;
  for (let rpm = 0; rpm <= L.tachMax; rpm += major / 4) {
    const isMajor = rpm % major === 0;
    const d = rpmDeg(rpm);
    const [x0, y0] = polar(R + 9, d), [x1, y1] = polar(R + (isMajor ? 22 : 15), d);
    svg('line', { x1: x0, y1: y0, x2: x1, y2: y1, class: 'tick' + (isMajor ? ' major' : '') }, root);
    if (isMajor) {
      const [lx, ly] = polar(R - 24, d);
      svg('text', { x: lx, y: ly, class: 'tick-label' }, root).textContent = rpm / 1000;
    }
  }
  const [ux, uy] = polar(R - 24, 180);
  svg('text', { x: ux, y: uy + 2, class: 'tick-label unit-label' }, root).textContent = '× 1000';

  svg('path', { d: arc(R, -135, 135), fill: 'none', stroke: 'rgba(255,255,255,0.07)', 'stroke-width': 5, 'stroke-linecap': 'round' }, root);
  tach.arc = svg('path', {
    d: arc(R, -135, 135), fill: 'none', stroke: 'url(#tg)', 'stroke-width': 5, 'stroke-linecap': 'round',
    pathLength: 1000, 'stroke-dasharray': '0 1000', filter: 'url(#glow)',
  }, root);

  if (L.idle) {
    const di = rpmDeg(L.idle);
    const [ix0, iy0] = polar(R - 9, di), [ix1, iy1] = polar(R + 9, di);
    svg('line', { x1: ix0, y1: iy0, x2: ix1, y2: iy1, stroke: css('--idle'), 'stroke-width': 2, 'stroke-linecap': 'round' }, root);
  }
  tach.tip = svg('g', {}, root);
  svg('line', { x1: C, y1: C - R - 13, x2: C, y2: C - R + 13, stroke: '#fff', 'stroke-width': 2.5, 'stroke-linecap': 'round', filter: 'url(#glow)' }, tach.tip);
}

function drawTach(rpm) {
  const frac = clamp((rpm || 0) / L.tachMax, 0, 1);
  tach.arc.setAttribute('stroke-dasharray', `${(frac * 1000).toFixed(1)} 1000`);
  tach.tip.setAttribute('transform', `rotate(${rpmDeg(rpm || 0).toFixed(2)} ${C} ${C})`);
  tach.tip.style.opacity = rpm == null ? 0 : 1;
}

// The car decides the rev scale, the idle mark and the lever buttons.
function applyCar(car) {
  L.tachMax = (car && car.tach_max_rpm) || 8000;
  L.idle = (car && car.idle_rpm_spec) || null;
  L.lever = (car && car.lever && car.lever.length ? car.lever : ['P', 'R', 'N', 'D']).map(String);
  buildTach();
  $('#idle-legend').hidden = !L.idle;
  $('#idle-key').hidden = !L.idle;
  $('#idle-spec').textContent = L.idle || '—';
  const lever = $('#lever');
  lever.innerHTML = L.lever.map((p) => `<button data-note="${esc(p)}">${esc(p)}</button>`).join('');
  $('#kbd-hint').textContent = 'Keys ' + L.lever.join(' ') + ' · A';
  const plate = $('#live-plate');
  plate.hidden = !(car && car.registration);
  plate.textContent = (car && car.registration) || '';
}

// ------------------------------------------------------------------ live readouts

function setText(el, txt) { if (el && el.textContent !== txt) el.textContent = txt; }

function fmtReading(name, v) {
  const r = READINGS[name] || { dec: 0 };
  const s = v.toFixed(r.dec);
  return r.trim && v > 0 ? '+' + s : s;
}
function ageText(age) {
  if (age < 3) return 'now';
  if (age < 60) return Math.round(age) + ' s ago';
  return Math.round(age / 60) + ' min ago';
}
function engineRunning() {
  const rpm = L.vals.RPM;
  return !!rpm && rpm.v > 400 && nowEst() - rpm.at < 5;
}

function renderReadout(box, t, dt) {
  const name = box.dataset.key;
  const r = READINGS[name] || {};
  const cur = getVal(name);
  const num = $('[data-num]', box), fill = $('[data-fill]', box), ageEl = $('[data-age]', box);

  if (!isSupported(name)) {
    box.classList.add('unsupported');
    box.classList.remove('stale-box', 'warnval', 'alarmval');
    setText(num, 'Not available');
    setText(ageEl, '');
    if (fill) fill.style.width = '0';
    if (name === 'VOLTAGE') setText($('#volt-caption'), '');
    return;
  }
  box.classList.remove('unsupported');
  if (!cur) { setText(num, '—'); setText(ageEl, ''); if (fill) fill.style.width = '0'; return; }

  // Ease toward the newest value so the instruments sweep instead of jumping.
  const prev = L.shown[name];
  const shown = prev == null ? cur.v : prev + (cur.v - prev) * (1 - Math.exp(-dt / 0.18));
  L.shown[name] = shown;
  setText(num, fmtReading(name, Math.abs(shown - cur.v) < Math.pow(10, -(r.dec || 0)) / 2 ? cur.v : shown));

  const age = t - cur.at;
  const stale = age > STALE_S;
  box.classList.toggle('stale-box', stale);
  if (ageEl) {
    setText(ageEl, stale ? `No reading for ${ageText(age).replace(' ago', '')}` : ageText(age));
    ageEl.classList.toggle('stale', stale);
  }
  if (fill && r.trim) {
    const p = clamp(shown / 25, -1, 1) * 50;
    fill.style.left = (p >= 0 ? 50 : 50 + p) + '%';
    fill.style.width = Math.abs(p) + '%';
  } else if (fill && r.max != null) {
    fill.style.width = clamp((shown - r.min) / (r.max - r.min), 0, 1) * 100 + '%';
  }

  let level = '';
  if (r.trim && Math.abs(cur.v) > 10) level = 'warnval';
  if (name === 'COOLANT_TEMP') level = cur.v >= 105 ? 'alarmval' : cur.v >= 100 ? 'warnval' : '';
  if (name === 'VOLTAGE' && engineRunning() && (cur.v < 12.8 || cur.v > 15)) level = 'warnval';
  box.classList.toggle('warnval', level === 'warnval');
  box.classList.toggle('alarmval', level === 'alarmval');

  if (name === 'COOLANT_TEMP') {
    const mark = $('[data-mark]', box);
    mark.style.display = 'block';
    mark.style.left = clamp((shown - 40) / 80, 0, 1) * 100 + '%';
  }
  if (name === 'VOLTAGE') {
    setText($('#volt-caption'), engineRunning()
      ? (cur.v < 12.8 ? 'Low for a running engine' : cur.v > 15 ? 'High for a running engine' : 'Engine running: charging')
      : 'Engine off');
  }
}

// Every other reading the car supports ("log everything" mode), in a compact grid.
function renderMore() {
  const sup = (L.meta.supported || []).filter((k) => !MAIN_READINGS.includes(k));
  $('#more-panel').hidden = !sup.length;
  const grid = $('#more-grid');
  if (grid.dataset.keys !== sup.join()) {
    grid.dataset.keys = sup.join();
    grid.innerHTML = sup.map((k) => `<div class="more-item" data-more="${esc(k)}"><div class="k" title="${esc(k)}"><span class="sdot" data-dot="${esc(k)}"></span>${esc(nameOf(k))}</div><div class="v">—</div></div>`).join('');
  }
}
function tickMore(t) {
  for (const el of $$('[data-more]')) {
    const k = el.dataset.more;
    const cur = L.vals[k] || L.text[k];
    if (!cur) continue;
    const v = typeof cur.v === 'number' ? `${Math.abs(cur.v) >= 100 ? Math.round(cur.v) : Math.round(cur.v * 100) / 100}<small>${esc(unitOf(k))}</small>` : esc(cur.v);
    const div = $('.v', el);
    if (div.innerHTML !== v) div.innerHTML = v;
    el.classList.toggle('stale', t - cur.at > 60);
  }
}

// ------------------------------------------------------------------ status lights
// One light per reading: is the car actually sending it?
//   ok    green          a value arrived recently
//   wait  pulsing grey   connected, first value not here yet (slow readings take turns)
//   stale amber          the car lists it as supported, but no value lately (or ever)
//   na    red outline    this car doesn't provide it
const DOT_TEXT = {
  ok: 'Receiving data',
  wait: 'Waiting for the first reading',
  stale: 'Supported, but no data coming in',
  na: 'Not available from this car',
};

function addDots() {
  $$('#view-live [data-key]').forEach((box) => {
    const label = $('.label', box);
    if (label && !$('.sdot', label)) label.insertAdjacentHTML('afterbegin', `<span class="sdot" data-dot="${box.dataset.key}"></span>`);
  });
  const tl = $('.tach-center .label');
  if (!$('.sdot', tl)) tl.insertAdjacentHTML('afterbegin', '<span class="sdot" data-dot="RPM"></span>');
}

function readingState(name, t, staleAfter) {
  if (!isSupported(name)) return 'na';
  const cur = name === 'VOLTAGE' ? getVal(name) : (L.vals[name] || L.text[name]);
  if (!cur) return t > 45 ? 'stale' : 'wait';  // 45 s is plenty for every reading to have had its turn
  return t - cur.at > staleAfter ? 'stale' : 'ok';
}

function renderDots(t) {
  const counts = { ok: 0, wait: 0, stale: 0, na: 0 };
  for (const el of $$('#view-live [data-dot]')) {
    const more = el.closest('[data-more]');
    const st = readingState(el.dataset.dot, t, more ? 90 : STALE_S);  // "everything else" refreshes slowly
    counts[st]++;
    if (el.dataset.st !== st) {
      el.dataset.st = st;
      const what = more ? nameOf(el.dataset.dot) : (el.parentElement.textContent || '').trim();
      el.title = `${what}: ${DOT_TEXT[st]}`;
    }
  }
  const parts = [['ok', 'receiving'], ['wait', 'waiting'], ['stale', 'no data'], ['na', 'not available']]
    .filter(([k]) => counts[k])
    .map(([k, label]) => `<span class="health-item"><span class="sdot" data-st="${k}"></span><b class="num">${counts[k]}</b> ${label}</span>`);
  const html = parts.join('');
  const box = $('#health');
  if (box.innerHTML !== html) box.innerHTML = html;
}

// ------------------------------------------------------------------ alerts

function renderAlerts() {
  const t = nowEst();
  const list = [];
  const fresh = (x) => x && t - x.at < 60;
  const carName = L.car ? esc(L.car.name) : 'this car';
  const cool = L.vals.COOLANT_TEMP;
  if (fresh(cool) && cool.v >= 105) {
    list.push(['alarm', `<b>Coolant ${cool.v.toFixed(0)} °C: overheating.</b> Pull over safely and switch the engine off. Don't open the radiator cap while it's hot.`]);
  } else if (fresh(cool) && cool.v >= 100) {
    list.push(['warn', `<b>Coolant ${cool.v.toFixed(0)} °C, running warm.</b> Keep an eye on it; ease off and stop if it keeps climbing.`]);
  }
  const volt = getVal('VOLTAGE');
  if (fresh(volt) && engineRunning() && volt.v < 12.8) {
    list.push(['warn', `<b>Battery ${volt.v.toFixed(1)} V with the engine running.</b> The alternator may not be charging. Have it checked.`]);
  } else if (fresh(volt) && engineRunning() && volt.v > 15) {
    list.push(['warn', `<b>Battery ${volt.v.toFixed(1)} V, higher than normal charging.</b> Have the charging system checked.`]);
  }
  if (L.stallAt && performance.now() < L.stallAt.until) {
    list.push(['alarm', `<b>Possible stall at ${L.stallAt.clock}</b> (session ${fmtClock(L.stallAt.elapsed)}): RPM fell to zero. Mark which lever position it was in.`]);
  }
  const id = L.meta.identity;
  if (id && L.meta.status !== 'replay') {
    const m = id.vin_match || '';
    if (m === 'different') list.push(['warn', `<b>The car's VIN (${esc(id.vin_masked)}) doesn't match the one saved for ${carName}.</b> Wrong car picked? This session is being saved under ${carName}.`]);
    else if (m.startsWith('other:')) list.push(['warn', `<b>This VIN (${esc(id.vin_masked)}) belongs to ${esc(m.slice(6))}.</b> Wrong car picked? This session is being saved under ${carName}.`]);
    else if (m === 'unsaved') list.push(['info', `<span class="grow">The car reports VIN <b>${esc(id.vin_masked)}</b>. Save it to ${carName} so future sessions can check they have the right car (kept private).</span><button class="btn" data-action="save-vin">Save VIN</button>`]);
    else if (m === 'this') list.push(['info', `VIN matches ${carName} (${esc(id.vin_masked)}).`]);
    else if (id.vin_supported === false) list.push(['info', `This car doesn't report its VIN over OBD, so the dashboard can't confirm it's ${carName}. Common on older cars.`]);
  }

  const key = JSON.stringify(list);
  if (key === L.alertsKey) return;
  L.alertsKey = key;
  $('#alerts').innerHTML = list.map(([cls, html]) => `<div class="alert ${cls}">${html}</div>`).join('');
}

// ------------------------------------------------------------------ marks

function renderMarks() {
  const ol = $('#mark-list');
  ol.innerHTML = '';
  for (const m of L.marks.slice(-12).reverse()) ol.appendChild(markItem(m));
  const last = (pred) => [...L.marks].reverse().find((m) => pred(m.note));
  const lev = last((n) => L.lever.includes(n));
  $$('#lever button').forEach((b) => b.classList.toggle('on', !!lev && b.dataset.note === lev.note));
  for (const id of ['t-ac', 't-load']) {
    const b = document.getElementById(id);
    const m = last((n) => n === b.dataset.on || n === b.dataset.off);
    b.classList.toggle('on', !!m && m.note === b.dataset.on);
  }
}
function markItem(m) {
  const li = document.createElement('li');
  if (m.auto) li.className = 'auto';
  const when = document.createElement('span');
  when.className = 'when';
  when.textContent = fmtClock(m.elapsed || 0);
  const what = document.createElement('span');
  what.textContent = m.note;
  li.append(when, what);
  return li;
}

// ------------------------------------------------------------------ canvas helpers

function setupCanvas(canvas) {
  const dpr = window.devicePixelRatio || 1;
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
  }
  const ctx = canvas.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  return [ctx, w, h];
}
function roundRect(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
}
// Mark flags along the top, packed into two lanes so labels never overlap.
function drawMarks(ctx, marks, x, t0, t1, top, bottom, labels) {
  ctx.font = `600 10.5px ${css('--sans')}`;
  ctx.textAlign = 'left';
  const laneEnd = [-Infinity, -Infinity];
  for (const m of marks) {
    if (m.elapsed == null || m.elapsed < t0 || m.elapsed > t1 + 1) continue;
    const mx = Math.round(x(m.elapsed)) + 0.5;
    const lane = labels ? laneEnd.findIndex((end) => mx > end + 4) : -1;
    const y0 = lane < 0 ? top : 4 + lane * 19;
    ctx.strokeStyle = m.auto ? 'rgba(255,82,87,0.7)' : 'rgba(255,255,255,0.18)';
    ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(mx, lane < 0 ? top : y0 + 8); ctx.lineTo(mx, bottom); ctx.stroke();
    if (lane < 0) continue;
    const tw = ctx.measureText(m.note).width;
    laneEnd[lane] = mx + tw + 14;
    ctx.fillStyle = m.auto ? 'rgba(255,82,87,0.22)' : 'rgba(30,34,40,0.95)';
    roundRect(ctx, mx, y0, tw + 14, 16, 8); ctx.fill();
    ctx.strokeStyle = m.auto ? 'rgba(255,82,87,0.5)' : 'rgba(255,255,255,0.12)';
    ctx.stroke();
    ctx.fillStyle = m.auto ? '#ffb3b5' : css('--text');
    ctx.fillText(m.note, mx + 7, y0 + 11.5);
  }
}

// ------------------------------------------------------------------ live trend chart

let hoverX = null;
function drawLiveChart() {
  const canvas = $('#chart');
  const [ctx, w, h] = setupCanvas(canvas);
  const pad = { l: 44, r: 40, t: 44, b: 22 };
  const pw = w - pad.l - pad.r, ph = h - pad.t - pad.b;
  const tEnd = nowEst(), tStart = tEnd - L.win;
  const pts = L.hist.filter((p) => p.e >= tStart - 2);

  const maxRpm = Math.max(0, ...pts.map((p) => p.rpm || 0));
  const rpmTop = Math.max(2000, Math.ceil((maxRpm * 1.08) / 1000) * 1000);
  const maxSpd = Math.max(0, ...pts.map((p) => p.speed || 0));
  const spdTop = Math.max(60, Math.ceil((maxSpd * 1.08) / 20) * 20);
  const x = (e) => pad.l + ((e - tStart) / L.win) * pw;
  const yR = (v) => pad.t + ph - (v / rpmTop) * ph;
  const yS = (v) => pad.t + ph - (v / spdTop) * ph;

  ctx.font = `500 10.5px ${css('--sans')}`;
  ctx.textBaseline = 'middle';
  const step = rpmTop <= 3000 ? 500 : 1000;
  for (let v = 0; v <= rpmTop; v += step) {
    ctx.strokeStyle = v === 0 ? 'rgba(255,255,255,0.12)' : 'rgba(255,255,255,0.045)';
    ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(pad.l, Math.round(yR(v)) + 0.5); ctx.lineTo(w - pad.r, Math.round(yR(v)) + 0.5); ctx.stroke();
    ctx.fillStyle = css('--text-3');
    ctx.textAlign = 'right';
    ctx.fillText(v >= 1000 ? (v / 1000) + 'k' : String(v), pad.l - 10, yR(v));
  }
  ctx.textAlign = 'left';
  for (let i = 0; i <= 3; i++) {
    const v = (spdTop / 3) * i;
    ctx.fillText(Math.round(v) + (i === 3 ? ' km/h' : ''), w - pad.r + 8, yS(v));
  }
  ctx.textAlign = 'center';
  ctx.textBaseline = 'alphabetic';
  for (let i = 0; i <= 4; i++) {
    const ago = L.win - (L.win / 4) * i;
    ctx.fillText(ago === 0 ? 'now' : ago >= 60 ? `−${ago / 60} min` : `−${ago} s`, pad.l + (pw / 4) * i, h - 5);
  }
  if (L.idle) {
    ctx.save();
    ctx.setLineDash([3, 4]);
    ctx.strokeStyle = css('--idle');
    ctx.globalAlpha = 0.55;
    ctx.beginPath(); ctx.moveTo(pad.l, yR(L.idle)); ctx.lineTo(w - pad.r, yR(L.idle)); ctx.stroke();
    ctx.restore();
  }

  ctx.save();
  ctx.beginPath(); ctx.rect(pad.l, 0, pw, h); ctx.clip();
  drawMarks(ctx, L.marks, x, tStart, tEnd, pad.t - 4, pad.t + ph, true);

  const segs = (key) => {
    const out = []; let cur = [];
    for (const p of pts) {
      if (p[key] == null) continue;
      if (cur.length && p.e - cur[cur.length - 1].e > 5) { out.push(cur); cur = []; }
      cur.push(p);
    }
    if (cur.length) out.push(cur);
    return out;
  };
  const accent = css('--accent');
  for (const s of segs('rpm')) {
    const grad = ctx.createLinearGradient(0, pad.t, 0, pad.t + ph);
    grad.addColorStop(0, 'rgba(110,165,255,0.28)');
    grad.addColorStop(1, 'rgba(110,165,255,0)');
    ctx.beginPath();
    ctx.moveTo(x(s[0].e), yR(0));
    for (const p of s) ctx.lineTo(x(p.e), yR(p.rpm));
    ctx.lineTo(x(s[s.length - 1].e), yR(0));
    ctx.fillStyle = grad; ctx.fill();
    ctx.beginPath();
    s.forEach((p, i) => (i ? ctx.lineTo(x(p.e), yR(p.rpm)) : ctx.moveTo(x(p.e), yR(p.rpm))));
    ctx.strokeStyle = accent; ctx.lineWidth = 1.6; ctx.lineJoin = 'round';
    ctx.shadowColor = css('--accent-glow'); ctx.shadowBlur = 8;
    ctx.stroke();
    ctx.shadowBlur = 0;
  }
  for (const s of segs('speed')) {
    ctx.beginPath();
    s.forEach((p, i) => (i ? ctx.lineTo(x(p.e), yS(p.speed)) : ctx.moveTo(x(p.e), yS(p.speed))));
    ctx.strokeStyle = 'rgba(255,255,255,0.55)'; ctx.lineWidth = 1.2;
    ctx.stroke();
  }

  const tip = $('#tip');
  if (hoverX != null && hoverX >= pad.l && hoverX <= w - pad.r && pts.length) {
    const te = tStart + ((hoverX - pad.l) / pw) * L.win;
    let best = pts[0];
    for (const p of pts) if (Math.abs(p.e - te) < Math.abs(best.e - te)) best = p;
    const bx = x(best.e);
    ctx.strokeStyle = 'rgba(255,255,255,0.35)'; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(bx, pad.t); ctx.lineTo(bx, pad.t + ph); ctx.stroke();
    if (best.rpm != null) { ctx.fillStyle = accent; ctx.beginPath(); ctx.arc(bx, yR(best.rpm), 3.5, 0, Math.PI * 2); ctx.fill(); }
    if (best.speed != null) { ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(bx, yS(best.speed), 3, 0, Math.PI * 2); ctx.fill(); }
    tip.style.display = 'block';
    tip.innerHTML = `<div class="t">${fmtClock(best.e)}</div>${best.rpm != null ? Math.round(best.rpm) + ' r/min' : '—'}<br>${best.speed != null ? Math.round(best.speed) + ' km/h' : '—'}`;
    const tw = tip.offsetWidth;
    tip.style.left = (bx + 12 + tw > w ? bx - 12 - tw : bx + 12) + 'px';
  } else {
    tip.style.display = 'none';
  }
  ctx.restore();

  const recent = L.hist.filter((p) => p.e >= tEnd - 60 && p.rpm != null);
  setText($('#rpm-min'), recent.length ? String(Math.round(Math.min(...recent.map((p) => p.rpm)))) : '—');
}

function drawSpark() {
  const canvas = $('#o2-spark');
  const [ctx, w, h] = setupCanvas(canvas);
  const t = nowEst(), span = 120;
  ctx.strokeStyle = 'rgba(255,255,255,0.08)';
  ctx.setLineDash([2, 3]);
  const mid = h - (0.45 / 1.1) * h;
  ctx.beginPath(); ctx.moveTo(0, mid); ctx.lineTo(w, mid); ctx.stroke();
  ctx.setLineDash([]);
  const pts = L.o2.filter((p) => p.e >= t - span);
  if (pts.length < 2) return;
  ctx.beginPath();
  pts.forEach((p, i) => {
    const px = ((p.e - (t - span)) / span) * w, py = h - clamp(p.v / 1.1, 0, 1) * (h - 2) - 1;
    i ? ctx.lineTo(px, py) : ctx.moveTo(px, py);
  });
  ctx.strokeStyle = css('--accent'); ctx.lineWidth = 1.3; ctx.stroke();
}

function showLiveBody() {
  const idle = L.meta.status === 'idle';
  $('#live-empty').hidden = !idle;
  $('#live-body').hidden = idle;
}

// ================================================================== ROUTER + VIEWS

const current = { view: null, car: null, session: null };

function route() {
  const parts = location.hash.replace(/^#\/?/, '').split('/').filter(Boolean).map(decodeURIComponent);
  let view = 'garage';
  if (parts[0] === 'live') view = 'live';
  else if (parts[0] === 'car' && parts[1] && parts[2] === 's' && parts[3]) view = 'session';
  else if (parts[0] === 'car' && parts[1]) view = 'car';
  current.view = view;
  for (const v of ['garage', 'car', 'session', 'live']) $('#view-' + v).hidden = v !== view;
  document.body.classList.toggle('on-live', view === 'live');
  $$('.tabs a').forEach((a) => a.classList.toggle('on', a.dataset.tab === (view === 'live' ? 'live' : 'garage')));
  window.scrollTo(0, 0);
  if (view === 'garage') showGarage();
  if (view === 'car') showCar(parts[1]);
  if (view === 'session') showSession(parts[1], parts[3]);
  if (view === 'live') { showLiveBody(); L.alertsKey = ''; keepAwake(); }
}

// ------------------------------------------------------------------ garage

async function showGarage() {
  let cars;
  try { cars = await api('GET', '/api/cars'); } catch (e) { $('#car-cards').innerHTML = `<p class="empty">${esc(e.message)}</p>`; return; }
  current.cars = cars;
  const total = cars.reduce((a, c) => a + c.session_count, 0);
  $('#garage-sub').textContent = `${cars.length} ${cars.length === 1 ? 'car' : 'cars'} · ${total} ${total === 1 ? 'session' : 'sessions'} logged`;
  $('#car-cards').innerHTML = cars.map((c) => {
    const specs = [c.year, c.engine, c.transmission, c.fuel].filter(Boolean).join(' · ');
    return `<article class="car-card" data-car="${esc(c.id)}">
      <span class="live-flag" data-live-flag="${esc(c.id)}" hidden>Live</span>
      <div><div class="label">${esc(c.make || 'Car')}</div><div class="name">${esc(c.name)}</div></div>
      <div class="specs">${esc(specs) || '<span class="muted">Details not filled in yet</span>'}</div>
      <div>${c.registration ? `<span class="plate">${esc(c.registration)}</span>` : ''}</div>
      <div class="stats">
        <div><span class="label">Sessions</span><b>${c.session_count}</b></div>
        <div><span class="label">Logged</span><b>${c.logged_s ? fmtDur(c.logged_s) : '—'}</b></div>
        <div><span class="label">Last</span><b>${c.last_session ? fmtDate(c.last_session, false).split(',')[0] : '—'}</b></div>
      </div>
    </article>`;
  }).join('') + `<button class="add-card" data-action="add-car"><span class="plus">+</span><span>Add a car</span></button>`;
  renderGarageLiveFlags();
}
function renderGarageLiveFlags() {
  const s = L.meta.session;
  $$('[data-live-flag]').forEach((el) => {
    el.hidden = !(s && s.car && s.car.id === el.dataset.liveFlag && sessionActive() && s.kind === 'live');
  });
}

// ------------------------------------------------------------------ car page

const SPEC_FIELDS = [
  ['make', 'Make'], ['model', 'Model'], ['year', 'Year'], ['model_code', 'Model code'], ['engine', 'Engine'],
  ['fuel', 'Fuel'], ['transmission', 'Transmission'], ['gearbox', 'Gearbox'], ['drive', 'Drive'],
  ['idle_rpm_spec', 'Idle spec'], ['lever', 'Lever'], ['has_ac', 'Air conditioning'], ['fan_on_c', 'Fan switches on'], ['vin', 'VIN'],
];

async function showCar(id) {
  let car;
  try { car = await api('GET', `/api/cars/${enc(id)}`); } catch (e) { $('#car-name').textContent = e.message; return; }
  if (current.view !== 'car') return;
  current.car = car;
  $('#car-make').textContent = [car.make, car.model].filter(Boolean).join(' ') || 'Car';
  $('#car-name').textContent = car.name;
  $('#car-plate').innerHTML = car.registration
    ? `<span class="plate">${esc(car.registration)}</span><span class="badge private" title="Kept in private/car.json, which git ignores">private</span>`
    : `<span class="muted small">No registration saved</span>`;

  const unv = new Set(car.unverified || []);
  const sources = car.sources || {};
  $('#car-specs').innerHTML = SPEC_FIELDS.map(([k, label]) => {
    let v = car[k];
    if (k === 'idle_rpm_spec' && v) v = `${v} r/min`;
    if (k === 'fan_on_c' && v) v = `${v} °C`;
    if (k === 'lever' && Array.isArray(v)) v = v.join(' ');
    if (k === 'has_ac' && v != null) v = v ? 'Yes' : 'No';
    if (k === 'gearbox' && v) v = { cvt: 'CVT' }[v] || v.charAt(0).toUpperCase() + v.slice(1);
    if (k === 'vin' && v) v = '•'.repeat(Math.max(0, v.length - 6)) + v.slice(-6);
    const badge = unv.has(k) ? '<span class="badge unverified">unverified</span>' : k === 'vin' && v ? '<span class="badge private">private</span>' : '';
    const title = sources[k] ? ` title="Source: ${esc(sources[k])}"` : '';
    return `<div class="spec"${title}><div class="label">${label}${badge}</div><div class="v${v == null || v === '' ? ' none' : ''}">${v == null || v === '' ? 'Unknown' : esc(v)}</div></div>`;
  }).join('');

  const ss = car.sessions || [];
  const sum = (k) => ss.reduce((a, s) => a + (s[k] || 0), 0);
  const stalls = sum('stalls');
  $('#car-stats').innerHTML = [
    ['Sessions', ss.length, ''],
    ['Time logged', fmtDur(sum('duration_s')), ''],
    ['Distance logged', ss.some((s) => s.distance_km != null) ? n1(sum('distance_km')) : '—', 'km'],
    ['Stalls flagged', stalls, '', stalls ? 'alarm' : ''],
  ].map(([l, v, u, cls]) => `<div class="stat ${cls || ''}"><div class="label">${l}</div><div class="v">${v}${u && v !== '—' ? `<small>${u}</small>` : ''}</div></div>`).join('');

  $('#hist-count').textContent = ss.length ? `${ss.length} saved` : '';
  $('#hist-empty').hidden = !!ss.length;
  $('#history tbody').innerHTML = ss.map((s) => `<tr data-file="${esc(s.file)}">
    <td>${fmtDate(s.started)}</td>
    <td><span class="tag">${esc(s.label)}</span></td>
    <td class="r">${fmtDur(s.duration_s)}</td>
    <td class="r">${s.distance_km != null ? n1(s.distance_km, ' km') : '—'}</td>
    <td class="r">${n0(s.max_speed, ' km/h')}</td>
    <td class="r">${n0(s.min_running_rpm)}</td>
    <td class="r">${n0(s.max_coolant, ' °C')}</td>
    <td class="r ${s.stalls ? 'stall' : ''}">${s.stalls || '—'}</td>
    <td class="r">${s.mark_count || '—'}</td>
  </tr>`).join('');
}

// ------------------------------------------------------------------ session page

const SESS = { data: null, sel: [], hoverT: null, speed: 1 };
const DEFAULT_SERIES = ['RPM', 'SPEED', 'COOLANT_TEMP', 'THROTTLE_POS', 'SHORT_FUEL_TRIM_1', 'LONG_FUEL_TRIM_1'];

async function showSession(carId, file) {
  $('#sess-back').href = `#/car/${enc(carId)}`;
  $('#sess-title').textContent = 'Loading…';
  $('#sess-charts').innerHTML = '';
  let d;
  try { d = await api('GET', `/api/cars/${enc(carId)}/sessions/${enc(file)}`); } catch (e) { $('#sess-title').textContent = e.message; return; }
  if (current.view !== 'session') return;
  if (!current.cars) current.cars = await api('GET', '/api/cars').catch(() => []);
  if (current.view !== 'session') return;
  const car = (current.cars || []).find((c) => c.id === carId);
  d.carId = carId;
  d.idle = car && car.idle_rpm_spec;
  SESS.data = d;
  $('#sess-back').textContent = `‹ ${car ? car.name : carId}`;
  $('#sess-car').textContent = car ? car.name : carId;
  $('#sess-title').textContent = `${fmtDate(d.started)} · ${d.label}`;
  $('#sess-sub').textContent = [
    d.source === 'dashboard' ? 'Recorded with the dashboard' : 'Recorded with log.py',
    d.protocol, d.odometer_km != null ? `Odometer ${n0(d.odometer_km)} km` : null, `${d.rows.toLocaleString('en-GB')} rows`,
  ].filter(Boolean).join(' · ');
  $('#sess-download').href = `/files/cars/${enc(carId)}/${enc(file)}`;
  $('#sess-analyse').href = `/decode/?car=${enc(carId)}#analyse/${enc(file)}`;
  $('#sess-stats').innerHTML = [
    ['Duration', fmtDur(d.duration_s), ''],
    ['Distance', n1(d.distance_km), 'km', '', 'Worked out from the speed readings'],
    ['Top speed', n0(d.max_speed), 'km/h'],
    ['Lowest running RPM', n0(d.min_running_rpm), 'r/min', '', 'Lowest RPM while the engine was running (above 300)'],
    ['Highest RPM', n0(d.max_rpm), 'r/min'],
    ['Max coolant', n0(d.max_coolant), '°C'],
    ['Stalls flagged', d.stalls || 0, '', d.stalls ? 'alarm' : ''],
  ].map(([l, v, u, cls, tip]) => `<div class="stat ${cls || ''}"${tip ? ` title="${tip}"` : ''}><div class="label">${l}</div><div class="v">${v}${u && v !== '—' ? `<small>${u}</small>` : ''}</div></div>`).join('');

  const avail = Object.keys(d.series).filter((k) => k !== 'elapsed');
  avail.sort((a, b) => (MAIN_READINGS.indexOf(a) + 1 || 99) - (MAIN_READINGS.indexOf(b) + 1 || 99));
  SESS.sel = DEFAULT_SERIES.filter((k) => avail.includes(k)).slice(0, 4);
  if (!SESS.sel.length) SESS.sel = avail.slice(0, 3);
  $('#sess-series').innerHTML = avail.map((k) => `<button class="chip${SESS.sel.includes(k) ? ' on' : ''}" data-series="${esc(k)}">${esc(nameOf(k))}</button>`).join('');
  buildSessionCharts();

  const ol = $('#sess-marks');
  ol.innerHTML = '';
  d.marks.forEach((m) => ol.appendChild(markItem(m)));
  if (!d.marks.length) ol.innerHTML = '<li class="muted">No marks in this session.</li>';
  $('#sess-info').textContent = d.info || 'No details file for this session.';
}

function buildSessionCharts() {
  const box = $('#sess-charts');
  box.innerHTML = SESS.sel.map((k, i) => `<div class="mini${i === SESS.sel.length - 1 ? ' axis' : ''}" data-k="${esc(k)}">
    <canvas></canvas><span class="mini-label">${esc(nameOf(k))}${unitOf(k) ? ' · ' + esc(unitOf(k)) : ''}</span><span class="mini-val"></span></div>`).join('');
  drawSessionCharts();
}

function drawSessionCharts() {
  const d = SESS.data;
  if (!d) return;
  const xs = d.series.elapsed;
  const t0 = xs.length ? xs[0] : 0, t1 = xs.length ? xs[xs.length - 1] : 1;
  const span = Math.max(1, t1 - t0);
  const minis = $$('#sess-charts .mini');
  minis.forEach((el, idx) => {
    const k = el.dataset.k;
    const ys = d.series[k] || [];
    const canvas = $('canvas', el);
    const [ctx, w, h] = setupCanvas(canvas);
    const isAxis = idx === minis.length - 1;
    const pad = { l: 0, r: 0, t: idx === 0 ? 44 : 26, b: isAxis ? 24 : 6 };
    const pw = w - pad.l - pad.r, ph = h - pad.t - pad.b;
    const x = (e) => pad.l + ((e - t0) / span) * pw;
    let lo = Infinity, hi = -Infinity;
    ys.forEach((v) => { if (v != null) { lo = Math.min(lo, v); hi = Math.max(hi, v); } });
    if (!isFinite(lo)) { lo = 0; hi = 1; }
    if (hi - lo < 1e-6) { hi += 1; lo -= 1; }
    const y = (v) => pad.t + ph - ((v - lo) / (hi - lo)) * ph;

    ctx.font = `500 10px ${css('--sans')}`;
    ctx.fillStyle = css('--text-3');
    ctx.textAlign = 'right';
    ctx.textBaseline = 'middle';
    ctx.strokeStyle = 'rgba(255,255,255,0.05)';
    for (const v of [lo, hi]) {
      ctx.beginPath(); ctx.moveTo(0, Math.round(y(v)) + 0.5); ctx.lineTo(w, Math.round(y(v)) + 0.5); ctx.stroke();
    }
    ctx.fillText(Math.round(hi * 10) / 10, w - 2, y(hi) - 8);
    ctx.fillText(Math.round(lo * 10) / 10, w - 2, y(lo) - 8);  // both labels sit above their line
    if (k === 'RPM' && d.idle) {
      ctx.save(); ctx.setLineDash([3, 4]); ctx.strokeStyle = css('--idle'); ctx.globalAlpha = 0.5;
      ctx.beginPath(); ctx.moveTo(0, y(d.idle)); ctx.lineTo(w, y(d.idle)); ctx.stroke(); ctx.restore();
    }
    drawMarks(ctx, d.marks, x, t0, t1, pad.t, pad.t + ph, idx === 0);

    ctx.beginPath();
    let started = false, lastE = null;
    ys.forEach((v, i) => {
      if (v == null) return;
      const e = xs[i];
      if (!started || (lastE != null && e - lastE > 30)) { ctx.moveTo(x(e), y(v)); started = true; } else ctx.lineTo(x(e), y(v));
      lastE = e;
    });
    ctx.strokeStyle = idx === 0 ? css('--accent') : 'rgba(238,241,245,0.75)';
    ctx.lineWidth = 1.3; ctx.lineJoin = 'round';
    if (idx === 0) { ctx.shadowColor = css('--accent-glow'); ctx.shadowBlur = 6; }
    ctx.stroke();
    ctx.shadowBlur = 0;

    if (isAxis) {
      ctx.fillStyle = css('--text-3');
      ctx.textBaseline = 'alphabetic';
      for (let i = 0; i <= 4; i++) {
        ctx.textAlign = i === 0 ? 'left' : i === 4 ? 'right' : 'center';
        ctx.fillText(fmtClock(t0 + (span / 4) * i), pad.l + (pw / 4) * i, h - 6);
      }
    }
    const val = $('.mini-val', el);
    if (SESS.hoverT != null) {
      // nearest non-empty value to the hover time
      let bi = -1, bd = Infinity;
      xs.forEach((e, i) => { if (ys[i] != null && Math.abs(e - SESS.hoverT) < bd) { bd = Math.abs(e - SESS.hoverT); bi = i; } });
      const hx = x(SESS.hoverT);
      ctx.strokeStyle = 'rgba(255,255,255,0.35)'; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(hx, pad.t - 4); ctx.lineTo(hx, pad.t + ph); ctx.stroke();
      if (bi >= 0) {
        ctx.fillStyle = idx === 0 ? css('--accent') : '#fff';
        ctx.beginPath(); ctx.arc(x(xs[bi]), y(ys[bi]), 3, 0, Math.PI * 2); ctx.fill();
        val.textContent = `${Math.round(ys[bi] * 100) / 100} ${unitOf(k)} · ${fmtClock(xs[bi])}`;
      } else val.textContent = '';
    } else val.textContent = '';
  });
}

// ------------------------------------------------------------------ start-session dialog

const START = { car: null, kind: 'live', port: null };

async function openStart(carId) {
  const dlg = $('#dlg-start');
  $('#start-error').textContent = '';
  let cars = current.cars;
  try { cars = await api('GET', '/api/cars'); current.cars = cars; } catch (_) {}
  cars = cars || [];
  START.car = carId || START.car || (cars.length === 1 ? cars[0].id : null);
  if (!cars.some((c) => c.id === START.car)) START.car = cars.length === 1 ? cars[0].id : null;
  $('#start-cars').innerHTML = cars.map((c) => `<button type="button" data-pick-car="${esc(c.id)}" class="${c.id === START.car ? 'on' : ''}">
      <span class="t">${esc(c.name)}</span><span class="s">${esc([c.registration, c.year].filter(Boolean).join(' · ') || c.make || '')}</span></button>`).join('')
    || '<span class="pick ports-empty">No cars yet. Add one first.</span>';
  setStartKind(START.kind);
  const s = L.meta.session;
  const rep = $('#start-replace');
  rep.hidden = !sessionActive();
  const saved = s && s.kind === 'live' ? ' Its log is saved first.' : '';
  rep.textContent = sessionActive() ? `This ends the current session (${STATUS[L.meta.status] || L.meta.status}${s && s.car ? ' · ' + s.car.name : ''}).${saved}` : '';
  loadPorts();
  if (!dlg.open) dlg.showModal();
}
function setStartKind(kind) {
  START.kind = kind;
  $$('#start-kind button').forEach((b) => b.classList.toggle('on', b.dataset.kind === kind));
  $('#start-live').hidden = kind !== 'live';
}
async function loadPorts() {
  const box = $('#start-ports');
  box.innerHTML = '<span class="ports-empty">Looking for adapters…</span>';
  let ports = [];
  try { ports = await api('GET', '/api/ports'); } catch (_) {}
  const likely = ports.filter((p) => p.likely);
  if (!START.port || !ports.some((p) => p.path === START.port)) START.port = likely.length === 1 ? likely[0].path : null;
  box.innerHTML = ports.map((p) => `<button type="button" data-pick-port="${esc(p.path)}" class="${p.path === START.port ? 'on' : ''}">
      <span class="t">${esc((p.label || p.path).replace('/dev/', ''))}</span><span class="s">${p.likely ? 'Looks like an OBD adapter' : 'Serial port'}</span></button>`).join('')
    || '<span class="ports-empty">No serial ports found. Pair the Bluetooth adapter in System Settings (PIN usually 1234 or 0000), or type a Wi-Fi address below.</span>';
}
async function submitStart(e) {
  e.preventDefault();
  if (e.submitter && e.submitter.value === 'cancel') return $('#dlg-start').close();
  const err = $('#start-error');
  err.textContent = '';
  if (START.kind === 'live' && !START.car) { err.textContent = 'Pick the car you are connecting to.'; return; }
  const body = { kind: START.kind, car: START.car };
  if (START.kind === 'live') {
    body.port = $('#start-port-custom').value.trim() || START.port;
    if (!body.port) { err.textContent = 'Choose the adapter port, or type one.'; return; }
    body.label = $('#start-label').value.trim();
    body.odometer_km = $('#start-odo').value.replace(/[^\d.]/g, '');
    body.basic = $('#start-basic').checked;
  }
  $('#start-go').disabled = true;
  try {
    await api('POST', '/api/session/start', body);
    $('#dlg-start').close();
    location.hash = '#/live';
  } catch (ex) {
    err.textContent = ex.message;
  } finally {
    $('#start-go').disabled = false;
  }
}

// ------------------------------------------------------------------ car dialog

let editing = null;
function openCarForm(car) {
  editing = car ? car.id : null;
  const f = $('#car-form');
  f.reset();
  $('#car-error').textContent = '';
  $('#car-form-title').textContent = car ? `Edit ${car.name}` : 'Add a car';
  $('#car-form-kicker').textContent = car ? 'Car details' : 'Garage';
  f.elements.name.readOnly = !!car;  // the name is the folder name; renaming a folder is a manual job
  f.elements.name.title = car ? 'The name is also the folder name, so it can\'t be changed here' : '';
  if (car) {
    for (const el of f.elements) {
      if (!el.name || !(el.name in car)) continue;
      let v = car[el.name];
      if (Array.isArray(v)) v = v.join(' ');
      if (typeof v === 'boolean') v = String(v);
      el.value = v == null ? '' : v;
    }
  }
  $('#dlg-car').showModal();
}
async function submitCar(e) {
  e.preventDefault();
  if (e.submitter && e.submitter.value === 'cancel') return $('#dlg-car').close();
  const f = $('#car-form');
  const body = {};
  for (const el of f.elements) if (el.name) body[el.name] = el.value;
  if (editing) delete body.name;
  try {
    const car = editing ? await api('PUT', `/api/cars/${enc(editing)}`, body) : await api('POST', '/api/cars', body);
    $('#dlg-car').close();
    if (editing) route(); else location.hash = `#/car/${enc(car.id)}`;
  } catch (ex) {
    $('#car-error').textContent = ex.message;
  }
}

// ------------------------------------------------------------------ wiring

function wire() {
  window.addEventListener('hashchange', route);

  document.addEventListener('click', async (e) => {
    const a = e.target.closest('[data-action]');
    if (a) {
      const act = a.dataset.action;
      if (act === 'start') openStart(L.meta.session?.car?.id || current.car?.id);
      if (act === 'start-this') openStart(current.car && current.car.id);
      if (act === 'add-car') openCarForm(null);
      if (act === 'edit-car' && current.car) openCarForm(current.car);
      if (act === 'stop') { if (confirm('End this session? The log is saved.')) await api('POST', '/api/session/stop', {}).catch(() => {}); }
      if (act === 'save-vin') {
        try { await api('POST', '/api/session/save-identity', { fields: ['vin'] }); } catch (ex) { alert(ex.message); }
      }
      if (act === 'replay' && SESS.data) {
        try {
          await api('POST', '/api/session/start', { kind: 'replay', car: SESS.data.carId, file: SESS.data.file, speed: SESS.speed });
          location.hash = '#/live';
        } catch (ex) { alert(ex.message); }
      }
      return;
    }
    const card = e.target.closest('[data-car]');
    if (card) { location.hash = `#/car/${enc(card.dataset.car)}`; return; }
    const row = e.target.closest('tr[data-file]');
    if (row && current.car) { location.hash = `#/car/${enc(current.car.id)}/s/${enc(row.dataset.file)}`; return; }
    const chip = e.target.closest('[data-series]');
    if (chip) {
      const k = chip.dataset.series;
      SESS.sel = SESS.sel.includes(k) ? SESS.sel.filter((x) => x !== k) : [...SESS.sel, k];
      chip.classList.toggle('on', SESS.sel.includes(k));
      buildSessionCharts();
      return;
    }
    const pc = e.target.closest('[data-pick-car]');
    if (pc) { START.car = pc.dataset.pickCar; $$('[data-pick-car]').forEach((b) => b.classList.toggle('on', b === pc)); return; }
    const pp = e.target.closest('[data-pick-port]');
    if (pp) { START.port = pp.dataset.pickPort; $('#start-port-custom').value = ''; $$('[data-pick-port]').forEach((b) => b.classList.toggle('on', b === pp)); return; }
    const lv = e.target.closest('#lever button');
    if (lv) sendMark(lv.dataset.note);
  });

  $$('#start-kind button').forEach((b) => b.addEventListener('click', () => setStartKind(b.dataset.kind)));
  $('#ports-refresh').addEventListener('click', loadPorts);
  $('#start-form').addEventListener('submit', submitStart);
  $('#car-form').addEventListener('submit', submitCar);
  $$('#replay-speed button').forEach((b) => b.addEventListener('click', () => {
    SESS.speed = Number(b.dataset.speed);
    $$('#replay-speed button').forEach((x) => x.classList.toggle('on', x === b));
  }));

  const charts = $('#sess-charts');
  charts.addEventListener('mousemove', (e) => {
    if (!SESS.data) return;
    const r = charts.getBoundingClientRect();
    const xs = SESS.data.series.elapsed;
    if (!xs.length) return;
    SESS.hoverT = xs[0] + ((e.clientX - r.left) / r.width) * (xs[xs.length - 1] - xs[0]);
    drawSessionCharts();
  });
  charts.addEventListener('mouseleave', () => { SESS.hoverT = null; drawSessionCharts(); });
  window.addEventListener('resize', () => { if (current.view === 'session') drawSessionCharts(); });

  for (const id of ['t-ac', 't-load']) {
    const b = document.getElementById(id);
    b.addEventListener('click', () => sendMark(b.classList.contains('on') ? b.dataset.off : b.dataset.on));
  }
  $('#b-stall').addEventListener('click', () => sendMark('stalled'));
  $('#note-form').addEventListener('submit', (e) => {
    e.preventDefault();
    const inp = $('#note-input');
    const v = inp.value.trim();
    if (v) sendMark(v);
    inp.value = '';
  });
  document.addEventListener('keydown', (e) => {
    if (current.view !== 'live' || !sessionActive() || document.querySelector('dialog[open]')) return;
    if (e.target.closest('input, select, textarea') || e.metaKey || e.ctrlKey || e.altKey) return;
    const k = e.key.toUpperCase();
    if (L.lever.includes(k)) sendMark(k);
    else if (k === 'A') $('#t-ac').click();
  });
  $$('#win button').forEach((b) => b.addEventListener('click', () => {
    L.win = Number(b.dataset.win);
    $$('#win button').forEach((x) => x.classList.toggle('on', x === b));
  }));

  const ex = $('#btn-explain');
  let explain = true;
  try { explain = localStorage.getItem('garage-explain') !== '0'; } catch (_) {}
  const setExplain = (on) => {
    document.body.classList.toggle('explain', on);
    ex.setAttribute('aria-pressed', String(on));
    try { localStorage.setItem('garage-explain', on ? '1' : '0'); } catch (_) {}
  };
  setExplain(explain);
  ex.addEventListener('click', () => setExplain(!document.body.classList.contains('explain')));
  $('#btn-full').addEventListener('click', () => {
    if (document.fullscreenElement) document.exitFullscreen();
    else document.documentElement.requestFullscreen?.();
  });

  const wrap = $('#chart-wrap');
  wrap.addEventListener('mousemove', (e) => { hoverX = e.clientX - wrap.getBoundingClientRect().left; });
  wrap.addEventListener('mouseleave', () => { hoverX = null; });
  document.addEventListener('visibilitychange', keepAwake);
}

// Keep the laptop screen awake during a drive (works on localhost in Chrome and Safari).
async function keepAwake() {
  try { if (current.view === 'live' && 'wakeLock' in navigator && document.visibilityState === 'visible') await navigator.wakeLock.request('screen'); } catch (_) {}
}

// ------------------------------------------------------------------ frame loop

let lastT = performance.now(), lastChart = 0;
function tick(now) {
  const dt = Math.min(0.25, (now - lastT) / 1000);
  lastT = now;
  if (current.view === 'live' && L.meta.status !== 'idle') {
    const t = nowEst();
    const rpm = L.vals.RPM;
    if (rpm) {
      const prev = L.shown.RPM;
      L.shown.RPM = prev == null ? rpm.v : prev + (rpm.v - prev) * (1 - Math.exp(-dt / 0.15));
      drawTach(L.shown.RPM);
      setText($('#rpm'), String(Math.round(Math.abs(L.shown.RPM - rpm.v) < 1 ? rpm.v : L.shown.RPM)));
    } else {
      drawTach(null);
      setText($('#rpm'), '—');
    }
    $$('#view-live [data-key]').forEach((box) => renderReadout(box, t, dt));
    setText($('#session'), fmtClock(t));
    if (now - lastChart > 100) {
      lastChart = now;
      drawLiveChart();
      drawSpark();
      renderAlerts();
      tickMore(t);
      renderDots(t);
    }
  }
  requestAnimationFrame(tick);
}

applyCar(null);
addDots();
wire();
renderStatus();
connectStream();
if (!location.hash) {
  // Open on the live view when a session is already running, otherwise the garage.
  api('GET', '/api/session').then((m) => {
    if (!location.hash) location.hash = m.status && m.status !== 'idle' ? '#/live' : '#/';
    else route();
  }).catch(() => route());
} else {
  route();
}
requestAnimationFrame(tick);
