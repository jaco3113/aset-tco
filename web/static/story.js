/* Pagina a scroll «Come è stato calcolato» (specifica v3, §9.6).
 * Legge lo stato dell'intervista dalla sessione, chiede al modello il racconto (export_story_json)
 * e costruisce il grafico passo per passo. Lo scorrimento usa IntersectionObserver: nessuna libreria esterna. */
"use strict";

const $ = (id) => document.getElementById(id);
const nf = (d) => new Intl.NumberFormat("it-IT", { minimumFractionDigits: d, maximumFractionDigits: d, useGrouping: "always" });
const eur = (v) => `${nf(0).format(v)} €`;
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const CT = P5Theme.text, GRID = P5Theme.grid, T = P5Theme.thermal, E = P5Theme.electric, Y = P5Theme.accent;

// Parametri che ogni passo usa (14/12, punto 3): ogni passo che usa parametri mostra le loro righe.
const RELATED = {
  thermal_line: ["thermal.", "common.fuel_price", "common.r", "common.T", "common.maintenance_"],
  electric_line: ["electric.", "common.price_", "common.eta_", "common.pv_share", "common.beta", "common.r", "common.T"],
  breakeven: ["thermal.", "electric.", "common.fuel_price", "common.price_", "common.eta_", "common.pv_share", "common.r"],
  you_are_here: ["common.adt_km"], incentive: ["electric.incentive"],
  season: ["electric.fe_", "common.alpha_"], scenarios: [""], alpha: ["common.alpha_", "thermal.fe_", "electric.fe_"],
  cloud: [""], cumulative: ["common.T", "common.r", "common.adt_km"],
  flip: ["common.fuel_price", "electric.incentive", "electric.discount", "common.adt_km"], hypotheses: [""],
};

let story = null, ranges = {}, chart = null, current = 0, F = null;

function lineDataset(label, series, color, dash) {
  return { label, data: series.points.map(([x, y]) => ({ x, y })), showLine: true, pointRadius: 0, borderWidth: 2.5,
           borderColor: color, backgroundColor: color, borderDash: dash || [] };
}

function configRaw(step) {
  const c = step.chart;
  const base = { responsive: true, maintainAspectRatio: false, animation: { duration: 450 },
    plugins: { legend: { labels: { color: CT, boxWidth: 12, boxHeight: 12 } } },
    scales: { x: { ticks: { color: CT }, grid: { color: GRID } }, y: { ticks: { color: CT, callback: (v) => eur(v) }, grid: { color: GRID } } } };
  const linear = (o, unit) => { o.scales.x.type = "linear"; o.scales.x.ticks.callback = (v) => `${nf(0).format(v)}${unit || ""}`; return o; };
  if (c.type === "lines") {
    const ds = [];
    if (c.series.thermal) ds.push(lineDataset("Termica", c.series.thermal, T));
    if (c.series.electric) ds.push(lineDataset(step.id === "incentive" ? "Elettrica con incentivo" : "Elettrica", c.series.electric, E));
    if (step.id === "incentive") {
      const before = story.steps.find((s) => s.id === "breakeven").chart.series.electric;
      ds.push(lineDataset("Elettrica senza incentivo", before, P5Theme.neutral, [6, 5]));
    }
    const t = c.series.thermal;
    if (c.d_star != null && t) ds.push({ label: "Pareggio D*", data: [{ x: c.d_star, y: t.F + t.c * c.d_star }], backgroundColor: P5Theme.point, pointRadius: 7, pointStyle: "rectRot" });
    if (c.user_km != null && t) ds.push({ label: "Tu sei qui", data: [{ x: c.user_km, y: t.F + t.c * c.user_km },
      { x: c.user_km, y: c.series.electric.F + c.series.electric.c * c.user_km }], backgroundColor: Y, pointRadius: 6 });
    return { type: "scatter", data: { datasets: ds }, options: linear(base, " km") };
  }
  if (c.type === "monthly") {
    if (!c.series.factor) return null;
    const months = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"];
    base.scales.y.ticks.callback = (v) => `${nf(1).format(v)}`;
    return { type: "bar", data: { labels: months, datasets: [{ label: "Consumo elettrica (kWh/100 km)", data: c.series.kwh_100km, backgroundColor: E }] }, options: base };
  }
  if (c.type === "band") {
    const s = c.series;
    base.plugins.legend.display = false;
    return { type: "bar", data: { labels: ["Favorevole all'elettrica", "Base", "Sfavorevole all'elettrica"],
      datasets: [{ data: [s.favourable, s.base, s.unfavourable], backgroundColor: [s.favourable < 0 ? E : T, s.base < 0 ? E : T, s.unfavourable < 0 ? E : T] }] },
      options: base };
  }
  if (c.type === "tornado") {
    const rows = c.series.slice(0, 8);
    base.indexAxis = "y";
    base.scales.x.ticks.callback = (v) => `${nf(0).format(v)} km`;
    base.scales.x.ticks.maxRotation = 0;
    base.scales.x.ticks.maxTicksLimit = 6;
    base.scales.y.ticks.callback = function (v) { const l = this.getLabelForValue(v); return l.length > 34 ? `${l.slice(0, 33)}…` : l; };
    return { type: "bar", data: { labels: rows.map((r) => label(r.key)), datasets: [
      { label: "Parametro al minimo", data: rows.map((r) => (r.low_shift == null ? null : [0, r.low_shift])), backgroundColor: P5Theme.electricSoft, grouped: false },
      { label: "Parametro al massimo", data: rows.map((r) => (r.high_shift == null ? null : [0, r.high_shift])), backgroundColor: P5Theme.electricDark, grouped: false }] },
      options: base };
  }
  if (c.type === "alpha") {
    base.scales.y.ticks.callback = (v) => `${nf(0).format(v)} km`;
    const o = linear(base); o.scales.x.ticks.callback = (v) => `${nf(0).format(v * 100)}%`;
    return { type: "scatter", data: { datasets: [{ label: "D* al variare della quota in città", data: c.series.filter((p) => p.d_star != null).map((p) => ({ x: p.alpha_urban, y: p.d_star })),
      showLine: true, pointRadius: 0, borderWidth: 2.5, borderColor: E }] }, options: o };
  }
  if (c.type === "cloud") {
    base.scales.y.ticks.callback = (v) => `${nf(0).format(v)} €`;
    const o = linear(base, ""); o.scales.x.title = { display: true, text: "scenario", color: CT };
    return { type: "scatter", data: { datasets: [
      { label: "Conviene l'elettrica", data: c.series.map((p, i) => ({ x: i, y: p.delta })).filter((p) => p.y < 0), backgroundColor: E, pointRadius: 2.5 },
      { label: "Conviene la termica", data: c.series.map((p, i) => ({ x: i, y: p.delta })).filter((p) => p.y >= 0), backgroundColor: T, pointRadius: 2.5 }] },
      options: o };
  }
  if (c.type === "cumulative") {
    const pts = (arr) => arr.map((y, m) => ({ x: m, y }));
    const o = linear(base, ""); o.scales.x.title = { display: true, text: "mese", color: CT };
    const ds = [
      { label: "Termica", data: pts(c.series.thermal), showLine: true, pointRadius: 0, borderWidth: 2.5, borderColor: T, backgroundColor: T },
      { label: "Elettrica", data: pts(c.series.electric), showLine: true, pointRadius: 0, borderWidth: 2.5, borderColor: E, backgroundColor: E }];
    if (c.within_horizon && c.crossover_month > 0) ds.push({ label: "Sorpasso di cassa", data: [{ x: c.crossover_month, y: c.series.electric[c.crossover_month] }],
      backgroundColor: Y, pointRadius: 7, pointStyle: "rectRot" });
    return { type: "scatter", data: { datasets: ds }, options: o };
  }
  if (c.type === "flip") {
    const rows = Object.entries(c.series).filter(([, f]) => f.flip != null && f.current)
      .map(([k, f]) => ({ k, change: (f.flip - f.current) / Math.abs(f.current) * 100 }))
      .sort((a, b) => Math.abs(a.change) - Math.abs(b.change)).slice(0, 8);
    if (!rows.length) return null;
    base.indexAxis = "y"; base.plugins.legend.display = false;
    base.scales.x.ticks.callback = (v) => `${v > 0 ? "+" : ""}${nf(0).format(v)}%`;
    base.scales.y.ticks.callback = function (v) { const l = this.getLabelForValue(v); return l.length > 34 ? `${l.slice(0, 33)}…` : l; };
    return { type: "bar", data: { labels: rows.map((r) => label(r.k)), datasets: [{ label: "Variazione che ribalta il verdetto",
      data: rows.map((r) => r.change), backgroundColor: rows.map((r) => (Math.abs(r.change) <= 25 ? Y : P5Theme.neutral)) }] }, options: base };
  }
  return null;
}

// Titoli degli assi con le unità, per tipo di grafico (richiesta dell'8/12, punto 6)
const AXES = {
  lines: ["chilometri all'anno (km/anno)", "costo annuo (€/anno)"], monthly: [null, "consumo dell'elettrica (kWh/100 km)"],
  band: [null, "differenza elettrica − termica (€/anno)"], tornado: ["spostamento del pareggio D* (km/anno)", null],
  alpha: ["quota di km in città (%)", "pareggio D* (km/anno)"], cloud: ["scenario", "differenza elettrica − termica (€/anno)"],
  cumulative: ["mese di possesso", "spesa cumulata (€)"], flip: ["variazione che ribalta il verdetto (%)", null],
};
function config(step) {
  const cfg = configRaw(step);
  const t = cfg && AXES[step.chart.type];
  if (t) {
    if (t[0]) cfg.options.scales.x.title = P5Theme.title(t[0]);
    if (t[1]) cfg.options.scales.y.title = P5Theme.title(t[1]);
    cfg.options.scales.x.border = { color: P5Theme.axis }; cfg.options.scales.y.border = { color: P5Theme.axis };
  }
  return cfg;
}

const LABELS = {
  "common.fuel_price": "Prezzo carburante", "common.price_home": "Elettricità a casa", "common.price_public": "Ricarica pubblica",
  "common.eta_home": "Rendimento ricarica casa", "common.eta_public": "Rendimento ricarica pubblica", "common.r": "Tasso di sconto",
  "common.adt_km": "Km annui", "common.alpha_urban": "Quota in città", "common.alpha_highway": "Quota in autostrada",
  "common.beta": "Ricarica a casa", "common.pv_share": "Fotovoltaico", "electric.incentive": "Incentivo",
  "electric.wallbox_cost": "Wallbox", "electric.fe_extra": "Consumo extraurbano elettrica", "common.T": "Anni di possesso",
  "common.maintenance_km_share": "Quota manutenzione legata ai km", "common.maintenance_km_ref": "Km di riferimento manutenzione",
};
function label(key) {
  if (LABELS[key]) return LABELS[key];
  const [car, name] = key.split(".");
  const who = car === "thermal" ? "termica" : car === "electric" ? "elettrica" : "";
  const map = { insurance: "Assicurazione", road_tax: "Bollo", maintenance_per_km: "Manutenzione", residual_value: "Valore residuo",
                registration_cost: "Immatricolazione", list_price: "Prezzo", discount: "Sconto", fe_urban: "Consumo in città",
                fe_extra: "Consumo extraurbano", fe_highway: "Consumo in autostrada", maintenance_fixed: "Manutenzione fissa" };
  return `${map[name] || name} ${who}`.trim();
}

function paramRows(step) {
  const prefixes = step.id === "tornado" ? step.chart.series.slice(0, 5).map((r) => r.key) : RELATED[step.id];
  if (!prefixes) return "";
  const keys = Object.keys(ranges).filter((k) => prefixes.some((p) => k === p || k.startsWith(p)));
  if (!keys.length) return "";
  const fmt = (v) => nf(Math.abs(v) < 10 ? 3 : 0).format(v);
  return `<div class="param-row head"><span>Parametro</span><span>min</span><span>base</span><span>max</span></div>` +
    keys.map((k) => { const r = ranges[k]; return `<div class="param-row"><span>${esc(label(k))}${r.answered ? " (risposta)" : ""}</span>
      <span>${fmt(r.min)}</span><span>${fmt(r.base)}</span><span>${fmt(r.max)}</span></div>
      <div class="param-src">Fonte: ${esc(r.source || "non indicata")}</div>`; }).join("");
}

// Formule in LaTeX con KaTeX locale (richiesta dell'8/12, punto 1): stesse formule del codice, con simboli e unità.
function tex(src, display) {
  if (typeof katex === "undefined") return `<code>${esc(src)}</code>`;
  return katex.renderToString(src, { displayMode: !!display, throwOnError: false, output: "htmlAndMathml" });
}
function stepDetails(id) {
  const t = F && F.steps[id];
  if (!t || !t.formulas.length) return "";
  const io = `<dl class="step-io"><dt>Cosa entra</dt><dd>${esc(t.in)}</dd><dt>Cosa esce</dt><dd>${esc(t.out)}</dd>
    <dt>Perché</dt><dd>${esc(t.why)}</dd></dl>`;
  const fs = t.formulas.map((fid) => { const f = F.formulas[fid];
    const rows = f.symbols.map((y) => `<tr><td>${tex(y.tex)}</td><td>${esc(y.meaning)}</td><td class="unit">${esc(y.unit)}</td></tr>`).join("");
    return `<figure class="formula"><figcaption>${esc(f.title)}</figcaption><div class="formula-tex">${tex(f.latex, true)}</div>
      <details><summary>Cosa vuol dire ogni simbolo</summary><table class="symbols"><thead><tr><th>Simbolo</th><th>Significato</th><th>Unità</th></tr></thead>
      <tbody>${rows}</tbody></table></details></figure>`; }).join("");
  return io + fs;
}

function renderSteps() {
  const expert = $("expert").checked;
  $("story-steps").innerHTML = story.steps.map((s, i) => {
    let body = `<p class="text">${esc(s.text)}</p>` + stepDetails(s.id);
    if (s.id === "hypotheses") {
      body += `<ul class="story-list">${s.chart.series.hypotheses.map((h) => `<li>${esc(h)}</li>`).join("")}</ul>`;
      if (s.chart.series.sources.length) body += `<p class="num" style="margin-top:16px">Fonti dei parametri</p><ul class="story-list">${s.chart.series.sources.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`;
    }
    if (expert && paramRows(s)) body += `<div class="formula-box">${paramRows(s)}</div>`;
    return `<section class="story-step${i === current ? " active" : ""}" data-i="${i}"><div class="card">
      <span class="num">Passo ${s.step}${s.data_quality === "esempio" ? " · provvisorio" : ""}</span>${body}</div></section>`;
  }).join("");
  observe();
}

function show(i) {
  current = i;
  const s = story.steps[i];
  document.querySelectorAll(".story-step").forEach((el) => el.classList.toggle("active", Number(el.dataset.i) === i));
  $("g-title").textContent = { thermal_line: "La retta della termica", electric_line: "Arriva l'elettrica", breakeven: "Il pareggio D*",
    you_are_here: "Tu sei qui", incentive: "L'effetto dell'incentivo", season: "La stagione", scenarios: "Tre scenari",
    tornado: "Cosa sposta il pareggio", alpha: "Città o strada aperta", cloud: "La nuvola di scenari",
    cumulative: "La spesa mese per mese", flip: "Cosa cambierebbe il verdetto", hypotheses: "Ipotesi e fonti" }[s.id];
  $("g-example").hidden = s.data_quality !== "esempio";
  const cfg = config(s);
  if (chart) { chart.destroy(); chart = null; }
  $("g-area").hidden = !cfg;
  $("g-extra").innerHTML = cfg ? "" : `<p>${esc(s.text)}</p>`;
  if (s.id === "cloud") {
    const drv = (s.chart.drivers || []).map((d) => `<li>${esc(label(d.key))}</li>`).join("");
    $("g-extra").innerHTML = `<p>Confidenza: <strong>${nf(0).format(s.chart.confidence * 100)}%</strong> degli scenari plausibili
      (${nf(0).format(story.summary.samples)} scenari, seme ${story.summary.seed}).</p>` + (drv ? `<p>Cosa la muove di più:</p><ul class="story-list">${drv}</ul>` : "");
  }
  if (s.id === "tornado") {
    const miss = story.tornado_missing || [], ans = story.tornado_answered || [];
    $("g-extra").innerHTML = (miss.length ? `<p>Intervallo non definito, quindi assenti dal tornado: ${esc(miss.join(", "))}.</p>` : "")
      + (ans.length ? `<p>Fissati dalla tua risposta: ${esc(ans.join(", "))}.</p>` : "")
      + "<p>Durata e tasso sono scenari: da 4 a 10 anni e dallo 0 al 6%.</p>";
  }
  if (s.id === "flip") $("g-extra").innerHTML = "<p>In giallo le variabili per cui basta un cambio entro il 25%.</p>";
  if (cfg && typeof Chart !== "undefined") chart = new Chart($("g-chart"), cfg);
}

let observer = null;
function observe() {
  if (observer) observer.disconnect();
  observer = new IntersectionObserver((entries) => {
    entries.forEach((e) => { if (e.isIntersecting) show(Number(e.target.dataset.i)); });
  }, { rootMargin: "-45% 0px -45% 0px" });
  document.querySelectorAll(".story-step").forEach((el) => observer.observe(el));
}

async function init() {
  let saved = null;
  try { saved = JSON.parse(sessionStorage.getItem("p5_interview") || "null"); } catch (_) { /* */ }
  if (!saved || !saved.thermal || !saved.electric) {
    $("story-error").hidden = false;
    $("story-error").innerHTML = 'Per vedere il racconto con i tuoi numeri fai prima l\'<a href="/intervista">intervista con Volta</a>.';
    return;
  }
  // Stessa scelta della prima domanda dell'intervista («Vuoi vedere formule e fonti?»), e cambiarla qui la aggiorna là.
  $("expert").checked = saved.formulas === true;
  const res = await fetch("/api/interview", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ thermal_id: saved.thermal, electric_id: saved.electric, answers: saved.answers || {}, bet: saved.bet || {},
                           current_stage: 7, story: true }) });
  if (!res.ok) {   // per esempio auto di una sessione vecchia, non più nel catalogo
    $("story-error").hidden = false;
    $("story-error").innerHTML = 'Non riesco a calcolare il racconto con le auto scelte. Rifai l\'<a href="/intervista">intervista con Volta</a>.';
    return;
  }
  const data = await res.json();
  story = data.story; ranges = data.ranges || {};
  try { F = await (await fetch("/api/interview/formulas")).json(); } catch (_) { F = null; }
  $("story-lead").textContent = `${data.names.thermal} contro ${data.names.electric}, con le tue risposte. Scorri: a sinistra il ragionamento, a destra il grafico.`;
  $("story-demo").hidden = !(data.is_demo_catalog || data.example);
  $("story-demo").textContent = "Alcuni valori sono provvisori, in attesa del dato reale: i passi che li usano sono segnati «provvisorio».";
  $("expert").addEventListener("change", () => {
    try {
      const cur = JSON.parse(sessionStorage.getItem("p5_interview") || "{}");
      cur.formulas = $("expert").checked;
      cur.level = cur.formulas ? 3 : (cur.know === "molto" ? 2 : 1);
      sessionStorage.setItem("p5_interview", JSON.stringify(cur));
    } catch (_) { /* senza memoria di sessione la scelta vale solo in questa pagina */ }
    renderSteps();
  });
  renderSteps();
  show(0);
}

document.addEventListener("DOMContentLoaded", () => init().catch((e) => {
  $("story-error").hidden = false; $("story-error").textContent = `Errore: ${e.message}`;
}));
