// Pannello «Motore» (richiesta del 13/12, §5). Ogni numero e ogni curva vengono da /api/interview/engine:
// scenari, convergenza, rette del catalogo e rischio sono calcolati dal modello nel momento della richiesta.
// Le animazioni mostrano i valori nell'ordine in cui sono stati estratti (nuvola, convergenza) o li ricalcolano
// dalle rette del modello (indicatore dei km, classifica). Nessuna animazione finge un calcolo che non avviene.
// Con «riduci movimento» si vede solo il risultato finale.
"use strict";

const $ = (id) => document.getElementById(id);
const nf = (d) => new Intl.NumberFormat("it-IT", { minimumFractionDigits: d, maximumFractionDigits: d, useGrouping: "always" });
const eur = (v) => `${nf(0).format(v)} €`;
const km = (v) => nf(0).format(v);
const pct = (v) => `${nf(0).format(v * 100)}%`;
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const REDUCE = matchMedia("(prefers-reduced-motion: reduce)").matches;
const T = () => window.P5Theme || { thermal: "#A3B1C6", electric: "#3B82F6", accent: "#FBBF24", text: "#C9D6EA", base: () => ({ scales: { x: {}, y: {} } }) };
const WHITE = "#F1F5FB";
const charts = {};
const ui = { data: null, km: 11500, hover: null, raceKey: "", seed: null, runId: 0, sweep: 0 };
const frames = new Set();

// --- piccoli strumenti --------------------------------------------------------------------------------------
function loop(fn) {                    // requestAnimationFrame che si può fermare tutto insieme a ogni ricalcolo
  let id;
  const go = (t) => { frames.delete(id); if (fn(t) !== false) { id = requestAnimationFrame(go); frames.add(id); } };
  id = requestAnimationFrame(go);
  frames.add(id);
}
function stopAll() { frames.forEach((id) => cancelAnimationFrame(id)); frames.clear(); }

function countUp(el, to, fmt, ms = 450) {   // il numero arriva al valore calcolato in meno di mezzo secondo
  if (REDUCE || !Number.isFinite(to)) { el.textContent = fmt(to); el.dataset.v = String(to); return; }
  const from = Number(el.dataset.v) || 0, t0 = performance.now();
  el.dataset.v = String(to);
  loop((t) => { const k = Math.min(1, (t - t0) / ms), e = 1 - (1 - k) ** 3;
    el.textContent = fmt(from + (to - from) * e); return k < 1; });
}

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!res.ok) { let m = res.statusText; try { const d = await res.json(); if (typeof d.detail === "string") m = d.detail; } catch (_) { /* */ } throw new Error(m); }
  return res.json();
}

function chart(id, config) {
  if (typeof Chart === "undefined") return null;          // versione statica: restano i testi
  const prev = charts[id] || Chart.getChart($(id));
  if (prev) prev.destroy();
  delete charts[id];
  try { charts[id] = new Chart($(id), config); } catch (err) { console.warn(err); return null; }
  return charts[id];
}

function redrawLinked() { ["c-cloud", "c-conv"].forEach((id) => charts[id] && charts[id].draw()); }

// Segno comune ai due grafici dello stesso scenario: passando su uno si vede lo stesso scenario sull'altro
const linkPlugin = (which) => ({
  id: `link-${which}`,
  afterDatasetsDraw(c) {
    const i = ui.hover, eng = ui.data && ui.data.engine;
    if (!i || !eng) return;
    const { ctx, chartArea: a, scales: { x, y } } = c;
    const px = x.getPixelForValue(i);
    if (px < a.left || px > a.right) return;
    ctx.save();
    ctx.strokeStyle = "rgba(241,245,251,0.45)"; ctx.setLineDash([3, 3]); ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(px, a.top); ctx.lineTo(px, a.bottom); ctx.stroke(); ctx.setLineDash([]);
    const val = which === "cloud" ? eng.trace[i - 1] : eng.curve[i - 1];
    if (val != null) {
      ctx.strokeStyle = T().accent; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(px, y.getPixelForValue(val), 6, 0, Math.PI * 2); ctx.stroke();
    }
    ctx.restore();
  },
});

function hoverFrom(c, evt) {
  const pts = c.getElementsAtEventForMode(evt, "nearest", { intersect: false, axis: "x" }, false);
  const p = pts.length ? c.data.datasets[pts[0].datasetIndex].data[pts[0].index] : null;
  const i = p ? p.x : null;
  if (i !== ui.hover) { ui.hover = i; redrawLinked(); }
}

// --- 1 · nuvola di scenari ----------------------------------------------------------------------------------
const zeroPlugin = { id: "zero", beforeDatasetsDraw(c) {
  const { ctx, chartArea: a, scales: { y } } = c;
  if (y.min > 0 || y.max < 0) return;
  const py = y.getPixelForValue(0);
  ctx.save(); ctx.strokeStyle = "rgba(241,245,251,0.35)"; ctx.lineWidth = 1;
  ctx.beginPath(); ctx.moveTo(a.left, py); ctx.lineTo(a.right, py); ctx.stroke(); ctx.restore();
} };

function drawCloud(eng) {
  const th = T();
  const pts = eng.trace.map((d, i) => (d == null ? null : { x: i + 1, y: d })).filter(Boolean);
  const color = (p) => (p.y < 0 ? th.electric : th.thermal);
  const ys = pts.map((p) => p.y);
  const lo = Math.min(0, ...ys), hi = Math.max(0, ...ys), pad = (hi - lo) * 0.06 || 1;
  const base = th.base("scenario, in ordine di estrazione", "Δ = elettrica − termica (€/anno)");
  const e = pts.filter((p) => p.y < 0).length;
  $("t-cloud").textContent = `${km(eng.n)} scenari estratti con il seme ${eng.seed} sulle ${eng.uncertain.length} variabili non ancora fissate. Sotto lo zero vince l'elettrica (${km(e)}), sopra la termica (${km(pts.length - e)}). Passa sui punti: lo stesso scenario si accende anche nella convergenza.`;
  const live = (n, ne) => { $("cloud-live").innerHTML =
    `<span class="dot e"></span>Elettrica <b>${km(ne)}</b> <span class="dot t"></span>Termica <b>${km(n - ne)}</b> <span class="muted">su ${km(n)}</span>`; };
  const c = chart("c-cloud", { type: "scatter", plugins: [zeroPlugin, linkPlugin("cloud")],
    data: { datasets: [{ label: "Δ per scenario", data: [], pointRadius: [], pointBackgroundColor: [], borderWidth: 0 }] },
    options: { ...base, locale: "it-IT", animation: false, parsing: false,
      interaction: { mode: "nearest", intersect: false, axis: "x" },
      onHover: (evt, _el, ch) => hoverFrom(ch, evt),
      plugins: { legend: { display: false }, tooltip: { callbacks: {
        title: (it) => `Scenario ${km(it[0].raw.x)}`,
        label: (it) => `Δ ${eur(it.raw.y)} l'anno · vince ${it.raw.y < 0 ? "l'elettrica" : "la termica"}` } } },
      scales: { x: { ...base.scales.x, type: "linear", min: 0, max: eng.n },
        y: { ...base.scales.y, suggestedMin: lo - pad, suggestedMax: hi + pad } } } });
  if (!c || REDUCE) {
    live(pts.length, e);
    if (c) { const ds = c.data.datasets[0]; ds.data = pts; ds.pointBackgroundColor = pts.map(color); ds.pointRadius = 2; c.update("none"); }
    return;
  }
  // gli scenari entrano nell'ordine di estrazione: ogni gruppo appena arrivato è più grande, poi si assesta
  const ds = c.data.datasets[0];
  let i = 0, ne = 0;
  const step = Math.max(1, Math.ceil(pts.length / 70));
  live(0, 0);
  loop(() => {
    for (let k = Math.max(0, i - step); k < i; k++) ds.pointRadius[k] = 2;
    const next = pts.slice(i, i + step);
    ds.data.push(...next); ds.pointBackgroundColor.push(...next.map(color)); ds.pointRadius.push(...next.map(() => 4.5));
    ne += next.filter((p) => p.y < 0).length;
    i += next.length;
    live(i, ne);
    if (i >= pts.length) ds.pointRadius = ds.pointRadius.map(() => 2);
    c.update("none");
    return i < pts.length;
  });
}

// --- 2 · convergenza della confidenza -----------------------------------------------------------------------
function drawConvergence(eng, robust) {
  const th = T();
  const curve = eng.curve;
  const who = eng.winner === "electric" ? "l'elettrica" : "la termica";
  $("t-conv").textContent = `Dopo ${km(eng.n)} scenari la confidenza è ${pct(eng.confidence)}: la quota di scenari in cui vince ancora ${who}. La linea gialla è la soglia di verdetto solido (${pct(robust)}).`;
  const pts = curve.map((y, i) => ({ x: i + 1, y }));
  const base = th.base("scenari calcolati", "confidenza");
  const live = (i) => { const y = curve[i - 1];
    $("conv-live").innerHTML = `Dopo <b>${km(i)}</b> scenari: <b>${pct(y)}</b> per ${who}${y >= robust ? " · sopra la soglia" : ""}`; };
  const c = chart("c-conv", { type: "line", plugins: [linkPlugin("conv")],
    data: { datasets: [
      { label: "confidenza", data: REDUCE ? pts : [], borderColor: th.electric, pointRadius: 0, borderWidth: 2,
        fill: { target: { value: 0 }, above: "rgba(59,130,246,0.10)" } },
      { label: "soglia", data: [{ x: 1, y: robust }, { x: curve.length, y: robust }], borderColor: th.accent, borderDash: [6, 4], pointRadius: 0, borderWidth: 1 },
      { label: "ultimo scenario", data: [], pointRadius: 5, pointBackgroundColor: WHITE, pointBorderColor: th.electric, pointBorderWidth: 2, showLine: false }] },
    options: { ...base, locale: "it-IT", parsing: false, animation: false,
      interaction: { mode: "nearest", intersect: false, axis: "x" },
      onHover: (evt, _el, ch) => hoverFrom(ch, evt),
      plugins: { legend: { display: false }, tooltip: { filter: (it) => it.datasetIndex === 0, callbacks: {
        title: (it) => `Dopo ${km(it[0].raw.x)} scenari`, label: (it) => `confidenza ${pct(it.raw.y)}` } } },
      scales: { x: { ...base.scales.x, type: "linear", min: 0, max: curve.length }, y: { ...base.scales.y, min: 0, max: 1,
        ticks: { ...base.scales.y.ticks, callback: (v) => pct(v) } } } } });
  if (!c || REDUCE || !curve.length) { if (curve.length) live(curve.length); return; }
  let i = 0;
  const step = Math.max(1, Math.ceil(curve.length / 70));
  loop(() => {
    i = Math.min(curve.length, i + step);
    c.data.datasets[0].data = pts.slice(0, i);
    c.data.datasets[2].data = i < curve.length ? [pts[i - 1]] : [];
    live(i);
    c.update("none");
    return i < curve.length;
  });
}

// --- 3 · corsa del catalogo ---------------------------------------------------------------------------------
function rankAt(cars, x) {
  return cars.map((c) => ({ ...c, cost: c.F + c.c * x })).sort((a, b) => a.cost - b.cost || a.c - b.c || (a.id < b.id ? -1 : 1));
}

// «Tu sei qui»: la verticale ai km scelti e il costo di ogni auto a quei km, calcolato con le rette del modello
const kmPlugin = { id: "km-marker", afterDatasetsDraw(c) {
  const rank = ui.data && ui.data.ranking;
  if (!rank || !rank.cars.length) return;
  const { ctx, chartArea: a, scales: { x, y } } = c;
  const px = x.getPixelForValue(ui.km);
  if (px < a.left - 1 || px > a.right + 1) return;
  const order = rankAt(rank.cars, ui.km);
  ctx.save();
  ctx.strokeStyle = T().accent; ctx.lineWidth = 1.5; ctx.setLineDash([5, 4]);
  ctx.beginPath(); ctx.moveTo(px, a.top); ctx.lineTo(px, a.bottom); ctx.stroke(); ctx.setLineDash([]);
  order.slice().reverse().forEach((car, k) => {
    const first = k === order.length - 1;
    ctx.beginPath(); ctx.arc(px, y.getPixelForValue(car.cost), first ? 6 : 3.5, 0, Math.PI * 2);
    ctx.fillStyle = first ? T().accent : "rgba(241,245,251,0.8)"; ctx.fill();
  });
  const label = `${km(ui.km)} km · ${order[0].name}`;
  ctx.font = "600 12px system-ui, sans-serif";
  const w = ctx.measureText(label).width + 12;
  const lx = Math.min(Math.max(px - w / 2, a.left), a.right - w);
  ctx.fillStyle = "rgba(10,18,32,0.92)"; ctx.fillRect(lx, a.top + 2, w, 20);
  ctx.fillStyle = T().accent; ctx.textBaseline = "middle"; ctx.fillText(label, lx + 6, a.top + 12);
  ctx.restore();
} };

function drawRace(rank) {
  const th = T();
  if (!rank || !rank.cars.length) {
    $("t-race").textContent = "Nessuna auto del segmento con dati completi."; $("rank").innerHTML = "";
    if (charts["c-race"]) { charts["c-race"].destroy(); delete charts["c-race"]; }
    ui.raceKey = ""; return;
  }
  const env = rank.envelope;
  const xs = [];
  for (let x = env.km_min; x <= env.km_max + 1e-9; x += (env.km_max - env.km_min) / 60) xs.push(Math.round(x));
  const palette = (window.P5Theme && window.P5Theme.seq) || ["#1D4ED8", "#3B82F6", "#60A5FA", "#93C5FD", "#64748B"];
  const sets = rank.cars.map((c, i) => ({ label: c.name, data: xs.map((x) => ({ x, y: c.F + c.c * x })),
    borderColor: c.group === "electric" ? palette[i % 4] : c.group === "hybrid" ? th.accent : th.thermal,
    borderWidth: 1.5, pointRadius: 0, pointHoverRadius: 4, borderDash: c.dominated ? [4, 4] : [] }));
  const envPts = [];
  for (const s of env.segments) {
    const car = rank.cars.find((c) => c.id === s.id);
    envPts.push({ x: s.from_km, y: car.F + car.c * s.from_km }, { x: s.to_km, y: car.F + car.c * s.to_km });
  }
  sets.push({ label: "la più economica a ogni km", data: envPts, borderColor: WHITE, borderWidth: 4, pointRadius: 0, pointHoverRadius: 0 });
  const key = JSON.stringify([rank.segment, rank.cars.map((c) => [c.id, c.F, c.c]), env.km_min, env.km_max]);
  if (charts["c-race"] && key === ui.raceKey) { charts["c-race"].draw(); updateRank(ui.km); return; }   // stesse rette: solo l'indicatore
  ui.raceKey = key;
  // le rette si disegnano da sinistra a destra in meno di mezzo secondo
  const per = Math.max(1, Math.floor(380 / xs.length));
  const prog = (axis, from) => ({ type: "number", easing: "linear", duration: per, from,
    delay: (ctx) => { if (ctx.type !== "data" || ctx[`${axis}Started`]) return 0; ctx[`${axis}Started`] = true; return ctx.index * per; } });
  const prevY = (ctx) => {                 // ogni punto parte dall'altezza del precedente: la retta «cresce»
    if (ctx.type !== "data") return NaN;
    const prev = ctx.index > 0 && ctx.chart.getDatasetMeta(ctx.datasetIndex).data[ctx.index - 1];
    return prev ? prev.getProps(["y"], true).y : NaN;
  };
  const base = th.base("km l'anno", "costo annuo (€)");
  chart("c-race", { type: "line", data: { datasets: sets }, plugins: [kmPlugin],
    options: { ...base, locale: "it-IT", parsing: false,
      animation: REDUCE ? false : { x: prog("x", NaN), y: prog("y", prevY) },
      interaction: { mode: "index", intersect: false },
      onClick: (evt, _el, ch) => {     // clic sul grafico: quei km diventano i tuoi (come il cursore)
        const x = ch.scales.x.getValueForPixel(evt.x);
        if (x == null || Number.isNaN(x)) return;
        stopSweep();
        setKm(Math.round(Math.min(60000, Math.max(1000, x)) / 500) * 500, true);
      },
      plugins: { legend: { position: "bottom", labels: { boxWidth: 12 } }, tooltip: {
        filter: (it) => it.datasetIndex < rank.cars.length,
        itemSort: (a, b) => a.raw.y - b.raw.y,
        callbacks: { title: (it) => (it.length ? `${km(it[0].raw.x)} km l'anno` : ""), label: (it) => `${it.dataset.label}: ${eur(it.raw.y)}` } } },
      scales: { ...base.scales, x: { ...base.scales.x, type: "linear", min: env.km_min, max: env.km_max,
        ticks: { ...base.scales.x.ticks, callback: (v) => km(v) } } } } });
  updateRank(ui.km);
}

// classifica: le righe scivolano al loro nuovo posto (posizione vecchia → nuova), il costo segue i km
function updateRank(x) {
  const rank = ui.data && ui.data.ranking;
  if (!rank || !rank.cars.length) return;
  const list = $("rank");
  const before = new Map([...list.children].map((li) => [li.dataset.id, li.getBoundingClientRect().top]));
  const have = new Map([...list.children].map((li) => [li.dataset.id, li]));
  const order = rankAt(rank.cars, x);
  const moved = order.map((c) => c.id).join("|") !== [...list.children].map((li) => li.dataset.id).join("|");
  order.forEach((c, k) => {
    let li = have.get(c.id);
    if (!li) { li = document.createElement("li"); li.dataset.id = c.id; li.innerHTML = "<span></span><strong></strong>"; }
    li.querySelector("span").textContent = c.name;
    li.querySelector("strong").textContent = eur(c.cost);
    li.classList.toggle("first", k === 0);
    li.classList.toggle("dominated", Boolean(c.dominated));
    if (moved) list.appendChild(li);      // il DOM si tocca solo se l'ordine cambia
    have.delete(c.id);
  });
  have.forEach((li) => li.remove());
  if (moved && !REDUCE) {
    [...list.children].forEach((li) => {
      const was = before.get(li.dataset.id);
      if (was === undefined) return;
      const dy = was - li.getBoundingClientRect().top;
      if (!dy) return;
      li.style.transition = "none"; li.style.transform = `translateY(${dy}px)`;
      requestAnimationFrame(() => { li.style.transition = "transform 0.32s ease-out"; li.style.transform = ""; });
    });
  }
  $("t-race").textContent = `Segmento ${rank.segment}: ${rank.cars.length} auto con dati completi${rank.excluded.length ? `, ${rank.excluded.length} escluse per dati mancanti` : ""}. Le tratteggiate non sono mai le più economiche. La classifica è per ${km(x)} km l'anno: muovi il cursore o fai clic sul grafico e si riordina, con le rette del modello.`;
}

function setKm(v, recompute) {
  ui.km = v;
  $("km").value = String(v);
  $("km-out").textContent = km(v);
  updateRank(v);
  if (charts["c-race"]) charts["c-race"].draw();
  if (recompute) run();
}

// «Percorri i km»: l'indicatore scorre da un estremo all'altro e la classifica si riordina a ogni passo.
// Sono le stesse rette del modello valutate a ogni km; alla fine torna ai tuoi km.
function sweepButton(on) {
  $("sweep").setAttribute("aria-pressed", String(on));
  $("sweep").textContent = on ? "Ferma" : "Percorri i km";
}
function stopSweep() {
  if (!ui.sweep) return;
  const back = ui.sweep;
  ui.sweep = 0;
  sweepButton(false);
  setKm(back, false);
}
function sweep() {
  const rank = ui.data && ui.data.ranking;
  if (!rank || !rank.cars.length || REDUCE) return;
  if (ui.sweep) { stopSweep(); return; }
  ui.sweep = ui.km;
  sweepButton(true);
  const { km_min: a, km_max: b } = rank.envelope, t0 = performance.now(), ms = 5000;
  loop((t) => {
    if (!ui.sweep) return false;
    const k = Math.min(1, (t - t0) / ms);
    ui.km = Math.round((a + (b - a) * k) / 100) * 100;
    $("km-out").textContent = km(ui.km);
    updateRank(ui.km);
    if (charts["c-race"]) charts["c-race"].draw();
    if (k >= 1) { stopSweep(); return false; }
    return true;
  });
}

// --- 4 · rischio ---------------------------------------------------------------------------------------------
function drawRisk(risk, eng) {
  const el = $("t-risk-num");
  if (!risk) { el.textContent = "—"; el.dataset.v = "0"; $("t-risk").textContent = "Tutti i dati sono fissati: nessuno scenario diverso da confrontare."; return; }
  countUp(el, risk.expected_regret, (v) => `${eur(v)} l'anno`);
  $("t-risk").textContent = `Spesa in più attesa scegliendo ${eng.winner === "electric" ? "l'elettrica" : "la termica"} rispetto all'auto migliore di ogni scenario (nel 10% degli scenari peggiori oltre ${eur(risk.regret_p90)}). ${risk.text}`;
}

// --- calcolo ---------------------------------------------------------------------------------------------------
async function run() {
  stopAll();
  ui.sweep = 0; sweepButton(false);
  const id = ++ui.runId;
  const body = { thermal_id: $("sel-t").value, electric_id: $("sel-e").value, answers: { km: Number($("km").value) },
    segment: $("sel-seg").value || null };
  if (ui.seed) body.seed = ui.seed;
  $("status").textContent = "Calcolo in corso…";
  document.body.classList.add("busy");
  const t0 = performance.now();
  let d;
  try { d = await api("/api/interview/engine", body); } catch (err) {
    if (id === ui.runId) { $("status").textContent = `Non riesco a calcolare: ${err.message}.`; document.body.classList.remove("busy"); }
    return;
  }
  if (id !== ui.runId) return;            // nel frattempo è partito un calcolo più recente
  document.body.classList.remove("busy");
  ui.data = d; ui.hover = null; ui.km = Number($("km").value);
  const ms = Math.round(performance.now() - t0);
  const same = d.engine.seed === d.interview_seed;
  $("status").textContent = `Calcolato adesso dal server in ${km(ms)} ms (seme ${d.engine.seed}${same ? ", lo stesso dell'intervista" : `: un'altra estrazione, l'intervista usa il seme ${d.interview_seed}`}).`;
  const seg = $("sel-seg");
  if (!seg.options.length) {
    seg.innerHTML = d.segments.map((s) => `<option value="${esc(s)}">${esc(s)}</option>`).join("");
    if (d.ranking) seg.value = d.ranking.segment;
  }
  drawCloud(d.engine);
  drawConvergence(d.engine, window.__setup.thresholds.robust_threshold);
  drawRace(d.ranking);
  drawRisk(d.risk, d.engine);
  $("foot").textContent = `Seme ${d.engine.seed}, ${km(d.engine.n)} scenari.${same ? " Stesso seme, stessi numeri dell'intervista." : ` Con il seme ${d.interview_seed} si ritrovano i numeri dell'intervista.`}${d.is_demo_catalog ? " Catalogo di prova: auto e prezzi sono provvisori." : ""}`;
}

async function init() {
  const [catalog, setup] = await Promise.all([api("/api/catalog"), api("/api/interview/setup")]);
  window.__setup = setup;
  const ok = catalog.vehicles.filter((v) => !v.error);
  const opt = (v) => `<option value="${esc(v.id)}">${esc(v.brand)} ${esc(v.model)} · ${esc(v.version)}</option>`;
  $("sel-t").innerHTML = ok.filter((v) => v.kind === "ice").map(opt).join("");
  $("sel-e").innerHTML = ok.filter((v) => v.kind === "bev").map(opt).join("");
  if (setup.suggested_pair) { $("sel-t").value = setup.suggested_pair.thermal_id; $("sel-e").value = setup.suggested_pair.electric_id; }
  const r = $("km");
  r.addEventListener("input", () => { stopSweep(); setKm(Number(r.value), false); });
  r.addEventListener("change", run);
  ["sel-t", "sel-e", "sel-seg"].forEach((k) => $(k).addEventListener("change", run));
  $("run").addEventListener("click", run);
  $("seed").addEventListener("click", () => { ui.seed = 2 + Math.floor(Math.random() * 999997); $("seed-reset").hidden = false; run(); });
  $("seed-reset").addEventListener("click", () => { ui.seed = null; $("seed-reset").hidden = true; run(); });
  if (REDUCE) $("sweep").hidden = true; else $("sweep").addEventListener("click", sweep);
  ["c-cloud", "c-conv"].forEach((k) => $(k).addEventListener("mouseleave", () => { ui.hover = null; redrawLinked(); }));
  $("present").addEventListener("click", () => {
    const on = document.body.classList.toggle("present");
    $("present").setAttribute("aria-pressed", String(on));
    Object.values(charts).forEach((c) => c.resize());
  });
  run();
}

document.addEventListener("DOMContentLoaded", () => init().catch((err) => { $("status").textContent = `Impossibile caricare: ${err.message}.`; }));
