// Pannello «Motore» (richiesta del 13/12, §5). Ogni numero e ogni curva vengono da /api/interview/engine:
// scenari, convergenza, rette del catalogo e rischio sono calcolati dal modello nel momento della richiesta.
// Le animazioni mostrano i valori nell'ordine in cui sono stati estratti; con «riduci movimento» si vede solo
// il risultato finale.
"use strict";

const $ = (id) => document.getElementById(id);
const nf = (d) => new Intl.NumberFormat("it-IT", { minimumFractionDigits: d, maximumFractionDigits: d, useGrouping: "always" });
const eur = (v) => `${nf(0).format(v)} €`;
const km = (v) => nf(0).format(v);
const pct = (v) => `${nf(0).format(v * 100)}%`;
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const REDUCE = matchMedia("(prefers-reduced-motion: reduce)").matches;
const T = () => window.P5Theme || { thermal: "#A3B1C6", electric: "#3B82F6", accent: "#FBBF24", text: "#C9D6EA", base: () => ({}) };
const charts = {};
let data = null;
let frame = null;

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!res.ok) { let m = res.statusText; try { const d = await res.json(); if (typeof d.detail === "string") m = d.detail; } catch (_) { /* */ } throw new Error(m); }
  return res.json();
}

function chart(id, config) {
  if (typeof Chart === "undefined") return null;          // versione statica: restano i testi
  if (charts[id]) charts[id].destroy();
  charts[id] = new Chart($(id), config);
  return charts[id];
}

function drawCloud(eng) {
  const th = T();
  const pts = eng.trace.map((d, i) => (d == null ? null : { x: i + 1, y: d })).filter(Boolean);
  const color = (p) => (p.y < 0 ? th.electric : th.thermal);
  const c = chart("c-cloud", { type: "scatter",
    data: { datasets: [{ label: "Δ per scenario", data: [], pointRadius: 2, pointBackgroundColor: [], borderWidth: 0 }] },
    options: { ...th.base("scenario, in ordine di estrazione", "Δ = elettrica − termica (€/anno)"), locale: "it-IT", animation: false,
      plugins: { legend: { display: false } }, scales: { ...th.base("scenario, in ordine di estrazione", "Δ = elettrica − termica (€/anno)").scales,
        x: { ...th.base("scenario, in ordine di estrazione").scales.x, min: 0, max: eng.n } } } });
  const e = pts.filter((p) => p.y < 0).length;
  $("t-cloud").textContent = `${km(eng.n)} scenari estratti con il seme ${eng.seed} sulle ${eng.uncertain.length} variabili non ancora fissate. Sotto lo zero vince l'elettrica (${km(e)}), sopra la termica (${km(pts.length - e)}).`;
  if (!c) return;
  const ds = c.data.datasets[0];
  if (REDUCE) { ds.data = pts; ds.pointBackgroundColor = pts.map(color); c.update(); return; }
  let i = 0;
  const step = Math.max(1, Math.ceil(pts.length / 60));
  const tick = () => {
    const next = pts.slice(i, i + step);
    ds.data.push(...next); ds.pointBackgroundColor.push(...next.map(color)); c.update("none");
    i += step;
    if (i < pts.length) frame = requestAnimationFrame(tick);
  };
  tick();
}

function drawConvergence(eng, robust) {
  const th = T();
  const curve = eng.curve;
  $("t-conv").textContent = `Dopo ${km(eng.n)} scenari la confidenza è ${pct(eng.confidence)}: la quota di scenari in cui vince ancora ${eng.winner === "electric" ? "l'elettrica" : "la termica"}. La linea gialla è la soglia di verdetto solido (${pct(robust)}).`;
  const pts = curve.map((y, i) => ({ x: i + 1, y }));
  const base = th.base("scenari calcolati", "confidenza");
  const c = chart("c-conv", { type: "line",
    data: { datasets: [
      { label: "confidenza", data: REDUCE ? pts : [], borderColor: th.electric, pointRadius: 0, borderWidth: 2 },
      { label: "soglia", data: [{ x: 1, y: robust }, { x: curve.length, y: robust }], borderColor: th.accent, borderDash: [6, 4], pointRadius: 0, borderWidth: 1 }] },
    options: { ...base, locale: "it-IT", parsing: false, animation: false, plugins: { legend: { display: false } },
      scales: { x: { ...base.scales.x, type: "linear", min: 0, max: curve.length }, y: { ...base.scales.y, min: 0, max: 1 } } } });
  if (!c || REDUCE) return;
  let i = 0;
  const step = Math.max(1, Math.ceil(curve.length / 60));
  const tick = () => { i = Math.min(curve.length, i + step); c.data.datasets[0].data = pts.slice(0, i); c.update("none");
    if (i < curve.length) requestAnimationFrame(tick); };
  tick();
}

function rankAt(cars, x) {
  return cars.map((c) => ({ ...c, cost: c.F + c.c * x })).sort((a, b) => a.cost - b.cost || a.c - b.c || (a.id < b.id ? -1 : 1));
}

function drawRace(rank, userKm) {
  const th = T();
  if (!rank || !rank.cars.length) { $("t-race").textContent = "Nessuna auto del segmento con dati completi."; return; }
  const env = rank.envelope;
  const xs = [];
  for (let x = env.km_min; x <= env.km_max + 1e-9; x += (env.km_max - env.km_min) / 60) xs.push(Math.round(x));
  const palette = (window.P5Theme && window.P5Theme.seq) || ["#1D4ED8", "#3B82F6", "#60A5FA", "#93C5FD", "#64748B"];
  const sets = rank.cars.map((c, i) => ({ label: c.name, data: xs.map((x) => ({ x, y: c.F + c.c * x })),
    borderColor: c.group === "electric" ? palette[i % 4] : c.group === "hybrid" ? th.accent : th.thermal,
    borderWidth: 1.5, pointRadius: 0, borderDash: c.dominated ? [4, 4] : [] }));
  const envPts = [];
  for (const s of env.segments) {
    const car = rank.cars.find((c) => c.id === s.id);
    envPts.push({ x: s.from_km, y: car.F + car.c * s.from_km }, { x: s.to_km, y: car.F + car.c * s.to_km });
  }
  sets.push({ label: "la più economica a ogni km", data: envPts, borderColor: "#F1F5FB", borderWidth: 4, pointRadius: 0 });
  chart("c-race", { type: "line", data: { datasets: sets },
    options: { ...th.base("km l'anno", "costo annuo (€)"), locale: "it-IT", parsing: false, animation: REDUCE ? false : { duration: 400 },
      scales: { ...th.base("km l'anno", "costo annuo (€)").scales, x: { ...th.base("km l'anno").scales.x, type: "linear", min: env.km_min, max: env.km_max } },
      plugins: { legend: { position: "bottom", labels: { boxWidth: 12 } } } } });
  updateRank(userKm);
}

function updateRank(x) {
  const rank = data && data.ranking;
  if (!rank || !rank.cars.length) return;
  const order = rankAt(rank.cars, x);
  $("rank").innerHTML = order.map((c) => `<li><span>${esc(c.name)}</span><strong>${eur(c.cost)}</strong></li>`).join("");
  $("t-race").textContent = `Segmento ${rank.segment}: ${rank.cars.length} auto con dati completi${rank.excluded.length ? `, ${rank.excluded.length} escluse per dati mancanti` : ""}. Le tratteggiate non sono mai le più economiche. La classifica è per ${km(x)} km l'anno: muovi il cursore e si riordina, con le rette del modello.`;
}

function drawRisk(risk, eng) {
  if (!risk) { $("t-risk-num").textContent = "—"; $("t-risk").textContent = "Tutti i dati sono fissati: nessuno scenario diverso da confrontare."; return; }
  $("t-risk-num").textContent = `${eur(risk.expected_regret)} l'anno`;
  $("t-risk").textContent = `Spesa in più attesa scegliendo ${eng.winner === "electric" ? "l'elettrica" : "la termica"} rispetto all'auto migliore di ogni scenario (nel 10% degli scenari peggiori oltre ${eur(risk.regret_p90)}). ${risk.text}`;
}

async function run() {
  cancelAnimationFrame(frame);
  const body = { thermal_id: $("sel-t").value, electric_id: $("sel-e").value, answers: { km: Number($("km").value) },
    segment: $("sel-seg").value || null };
  $("status").textContent = "Calcolo in corso…";
  const t0 = performance.now();
  try { data = await api("/api/interview/engine", body); } catch (err) { $("status").textContent = `Non riesco a calcolare: ${err.message}.`; return; }
  const ms = Math.round(performance.now() - t0);
  const setup = window.__setup;
  $("status").textContent = `Calcolato adesso dal server in ${km(ms)} ms.`;
  const seg = $("sel-seg");
  if (!seg.options.length) {
    seg.innerHTML = data.segments.map((s) => `<option value="${esc(s)}">${esc(s)}</option>`).join("");
    if (data.ranking) seg.value = data.ranking.segment;
  }
  drawCloud(data.engine);
  drawConvergence(data.engine, setup.thresholds.robust_threshold);
  drawRace(data.ranking, data.km);
  drawRisk(data.risk, data.engine);
  $("foot").textContent = `Seme ${data.engine.seed}, ${km(data.engine.n)} scenari. Stesso seme, stessi numeri dell'intervista.${data.is_demo_catalog ? " Catalogo di prova: auto e prezzi sono provvisori." : ""}`;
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
  r.addEventListener("input", () => { $("km-out").textContent = km(Number(r.value)); updateRank(Number(r.value)); });
  r.addEventListener("change", run);
  $("sel-t").addEventListener("change", run);
  $("sel-e").addEventListener("change", run);
  $("sel-seg").addEventListener("change", run);
  $("run").addEventListener("click", run);
  $("present").addEventListener("click", () => {
    const on = document.body.classList.toggle("present");
    $("present").setAttribute("aria-pressed", String(on));
    Object.values(charts).forEach((c) => c.resize());
  });
  run();
}

document.addEventListener("DOMContentLoaded", () => init().catch((err) => { $("status").textContent = `Impossibile caricare: ${err.message}.`; }));
