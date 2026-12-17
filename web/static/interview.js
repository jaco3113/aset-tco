/* Intervista con Volta (specifica v3, §9). I numeri arrivano tutti dal modello (/api/interview). */
"use strict";

const $ = (id) => document.getElementById(id);
const nf = (d) => new Intl.NumberFormat("it-IT", { minimumFractionDigits: d, maximumFractionDigits: d, useGrouping: "always" });
const eur = (v, d = 0) => (v == null ? "—" : `${nf(d).format(v)} €`);
const km = (v) => (v == null ? "—" : nf(0).format(v));
const pct = (v) => `${nf(0).format(v * 100)}%`;
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const CT = P5Theme.text, GRID = P5Theme.grid, T_COLOR = P5Theme.thermal, E_COLOR = P5Theme.electric;
const SESSION_KEY = "p5_interview";
// §9.13: con «riduci movimento» nessuna animazione parte, si mostra solo il risultato finale.
const REDUCED = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
if (typeof Chart !== "undefined" && REDUCED()) Chart.defaults.animation = false;

const shown = {};
function countTo(id, value, fmt) {
  const el = $(id);
  const from = shown[id];
  shown[id] = value;
  if (REDUCED() || from == null || !Number.isFinite(from)) { el.textContent = fmt(value); return; }
  const start = performance.now(), dur = 400;
  const step = (now) => {
    const t = Math.min(1, (now - start) / dur);
    const eased = 1 - (1 - t) ** 3;
    el.textContent = fmt(from + (value - from) * eased);
    if (t < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

// 16/12, fase 2: «guess» (i giochi «Indovina», fuori budget come la scommessa) e «battery» (prende un posto adattivo).
const STEPS = ["bet", "auto", "guess", "km", "roads", "parking", "place", "years", "battery", "details", "verdict", "final"];
const STAGE_OF = { bet: 0, auto: 0, guess: 0, km: 1, roads: 2, parking: 3, place: 4, years: 5, battery: 6, details: 6, verdict: 7, final: 7 };
const maxAdaptive = () => S.setup.max_adaptive;   // da parameters.yaml (bias.max_adaptive)

const S = {
  setup: null, catalog: null, step: "bet", history: [], answers: {}, bet: { ev_wins: null, km: 15000 },
  tyre_self_efficacy: null, formulas: null, thermal: null, electric: null, pickKind: "ice", progressMax: 0,
  result: null, adaptiveAsked: [], currentAdaptive: null, jumped: false, chart: null, seq: 0,
  episodes: {}, extra: {}, demo: {}, arms: null, session: null, started: null,
  // 16/12, fase 2: risposte per i due divari. Restano nella sessione: mai nella richiesta del verdetto né nel calcolo.
  // Escono solo con il consenso (fase 5), nel contributo anonimo dopo il verdetto.
  bias: {},
};

// ── Persistenza solo di sessione (§3.6: la scommessa non esce dalla sessione) ──
// La scommessa resta solo in memoria: ricaricando la pagina si azzera (14/12, punto 1).
function save() {
  try {
    sessionStorage.setItem(SESSION_KEY, JSON.stringify({
      answers: S.answers, tyre_self_efficacy: S.tyre_self_efficacy, formulas: S.formulas, thermal: S.thermal, electric: S.electric,
      level: S.level, overrides: S.overrides, kmMode: S.kmMode, ready: S.ready, stash: S.stash,
      step: S.step, history: S.history, arrival: S.arrival, progressMax: S.progressMax, adaptiveAsked: S.adaptiveAsked,
      episodes: S.episodes, extra: S.extra, arms: S.arms, session: S.session, started: S.started, bias: S.bias, demo: S.demo,
    }));
  } catch (_) { /* storage non disponibile */ }
}
// Auto salvate in una sessione precedente e non più selezionabili (catalogo cambiato, prezzo tolto):
// si riparte da capo invece di chiedere al server un'auto che non c'è (15/12).
function savedCarsValid(d, catalog) {
  const ok = new Set((catalog?.vehicles || []).filter((v) => !v.error).map((v) => v.id));
  const ids = [d.thermal, d.electric, d.arrival?.thermal, d.arrival?.electric, ...(d.history || []).flatMap((h) => (h && typeof h === "object" ? [h.thermal, h.electric] : []))];
  return ids.every((id) => !id || ok.has(id));
}
function restore() {
  try {
    const d = JSON.parse(sessionStorage.getItem(SESSION_KEY) || "null");
    if (d && !savedCarsValid(d, S.catalog)) { sessionStorage.removeItem(SESSION_KEY); return; }
    if (d) { delete d.bet; Object.assign(S, d); }
    // pila nel formato vecchio (solo nomi dei passi): si riparte da capo invece di ripristinare stati incompleti
    if (S.history.some((h) => typeof h !== "object")) { S.history = []; S.arrival = null; }
  } catch (_) { /* ignora */ }
}
// 16/12, fase 1: niente livelli sulla persona. L'unico interruttore è «formule e fonti»:
// acceso mostra «Perché questo numero?» e i parametri (dettaglio 3 dell'API), spento solo il verdetto (1).
const initialLevel = () => (S.formulas === true ? 3 : 1);
const level = () => ((S.level || 1) >= 3 ? "esperto" : "base");

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!res.ok) {
    let msg = res.statusText;
    try { const d = await res.json(); if (typeof d.detail === "string") msg = d.detail; } catch (_) { /* */ }
    throw new Error(msg);
  }
  return res.json();
}

// ── Valutazione ──────────────────────────────────────────────────────────────
function payload(extra = {}) {
  return {
    thermal_id: S.thermal, electric_id: S.electric, answers: S.answers, bet: S.bet, level: S.level || 1,
    overrides: S.overrides || {},
    progress_max: S.progressMax, current_stage: STAGE_OF[S.step], final: S.step === "final", ...extra,
  };
}

async function evaluate() {
  if (!S.thermal || !S.electric) { S.result = null; renderSummary(); renderChart(); return null; }
  const seq = ++S.seq;
  try {
    const r = await api("/api/interview", payload());
    if (seq !== S.seq) return null;
    S.result = r;
    S.progressMax = Math.max(S.progressMax, r.progress.index === 7 && STAGE_OF[S.step] < 6 ? S.progressMax : r.progress.index);
    $("error").hidden = true;
    renderSummary(); renderChart(); renderStages(); renderBest(); renderHabits(); renderImpact(); renderFormulas();
    if (S.step === "km" && S.kmMode === "guided") $("bubble").innerHTML = BUBBLE.km();
    return r;
  } catch (err) {
    if (seq !== S.seq) return null;
    $("error").hidden = false;
    $("error").textContent = `Non riesco a calcolare: ${err.message}.`;
    return null;
  }
}

// ── «Migliore per te» (13/12, §1.2): tutte le auto del segmento, solo al verdetto ──
const GROUP_NAME = { electric: "Elettrica", hybrid: "Ibrida", thermal: "Termica" };
async function renderBest() {
  const box = $("best");
  if (!["verdict", "final"].includes(S.step) || !S.thermal || !S.electric) { box.hidden = true; return; }
  const key = JSON.stringify([S.thermal, S.electric, S.answers]);
  if (S.bestKey === key && S.best) return;
  let b;
  try { b = await api("/api/interview/best", payload()); } catch (_) { box.hidden = true; return; }
  if (JSON.stringify([S.thermal, S.electric, S.answers]) !== key) return;
  S.best = b; S.bestKey = key;
  if (!b.cars.length) { box.hidden = true; return; }
  box.hidden = false;
  $("best-demo").hidden = !b.is_demo_catalog;
  const byId = Object.fromEntries(b.cars.map((c) => [c.id, c]));
  $("best-intro").textContent = `Con le tue risposte, ${nf(0).format(b.km)} km l'anno, ho rifatto il conto per tutte le auto del segmento ${b.segment} del nostro catalogo.`;
  $("best-groups").innerHTML = ["electric", "hybrid", "thermal"].filter((g) => b.best_by_group[g]).map((g) => {
    const c = byId[b.best_by_group[g]];
    return `<li><span class="best-group">${GROUP_NAME[g]}</span><span class="best-name">${esc(c.name)}</span>
      <strong>${eur(c.annual)}/anno</strong><span class="best-share">la più economica ${nel(pct(c.p_best))} degli scenari</span></li>`;
  }).join("");
  const top = byId[b.winner_at_km];
  const outside = top && !b.chosen.includes(top.id);
  $("best-note").hidden = !outside;
  $("best-note").textContent = outside ? `Nel catalogo c'è un'auto che, con le tue risposte, costa meno di entrambe quelle che hai scelto: ${top.name}.` : "";
  const f = b.flip_to_next;
  $("best-flip").textContent = f && f.gap_eur_year > 0
    ? `La seconda, ${byId[f.second].name}, costa ${eur(f.gap_eur_year)} l'anno in più: andrebbe in pari con uno sconto di circa ${eur(Math.round(f.discount / 50) * 50)} sul prezzo d'acquisto${f.km_cross ? `, oppure a ${nf(0).format(f.km_cross)} km l'anno` : ""}.`
    : "";
  $("best-rows").innerHTML = b.cars.map((c) => {
    const notes = [];
    if (c.dominated) notes.push(`mai la più economica tra ${nf(0).format(b.envelope.km_min)} e ${nf(0).format(b.envelope.km_max)} km l'anno`);
    if (c.feasibility && c.feasibility.needs_charging === true) notes.push(`viaggio più lungo d'inverno: ${c.feasibility.stops} ${c.feasibility.stops === 1 ? "sosta" : "soste"} di ricarica`);
    if (c.feasibility && c.feasibility.needs_charging === false) notes.push("viaggio più lungo d'inverno senza soste");
    const mine = b.chosen.includes(c.id) ? " (scelta da te)" : "";
    return `<tr><td>${esc(c.name)}${mine}</td><td>${eur(c.annual)}</td><td>${eur(c.p10)} – ${eur(c.p90)}</td>
      <td>${pct(c.p_best)}</td><td>${esc(notes.join("; ")) || "—"}</td></tr>`;
  }).join("");
  $("best-excluded").textContent = b.excluded.length
    ? `Non in classifica perché mancano dati: ${b.excluded.map((x) => x.name).join(", ")}.` : "";
  $("best-limits").innerHTML = b.declared.map((t) => `<li>${esc(t)}</li>`).join("");
}

// ── Leve di comportamento e scenari di vita (13/12, §1.3) ─────────────────────
const WINNER_NAME = { electric: "l'elettrica", thermal: "la termica", equal: "nessuna delle due" };
function habitUnits(row) {
  const n = row.units;
  if (row.kind === "long") return `${n} ${n === 1 ? "viaggio" : "viaggi"} ${row.direction === "add" ? "in più" : "in meno"} all'anno`;
  return `${n} ${n === 1 ? "volta" : "volte"} ${row.direction === "add" ? "in più" : "in meno"} alla settimana`;
}
async function renderHabits(life) {
  const box = $("habits");
  if (!["verdict", "final"].includes(S.step) || !S.thermal || !S.electric) { box.hidden = true; return; }
  const key = JSON.stringify([S.thermal, S.electric, S.answers]);
  if (!life && S.habitsKey === key) return;
  let h;
  try { h = await api("/api/interview/habits", { ...payload(), ...(life || {}) }); } catch (err) {
    if (life) $("life-text").textContent = `Non riesco a calcolare: ${err.message}.`;
    else box.hidden = true;
    return;
  }
  S.habitsKey = key;
  box.hidden = false;
  if (h.winner === "equal") { box.hidden = true; return; }
  const other = h.winner === "electric" ? "la termica" : "l'elettrica";
  $("habits-intro").textContent = h.source === "week"
    ? `Oggi conviene ${WINNER_NAME[h.winner]}. Per far vincere ${other} con le abitudini della tua settimana servirebbero:`
    : `Oggi conviene ${WINNER_NAME[h.winner]}. Per far vincere ${other}, con le abitudini tipiche del simulatore della settimana, servirebbero:`;
  const rows = h.levers.filter((r) => r.units != null && r.direction !== "none");
  rows.sort((a, b) => (b.possible === true) - (a.possible === true) || a.units - b.units);
  $("habit-list").innerHTML = rows.map((r) => {
    const km = `${r.km_change > 0 ? "+" : "−"}${nf(0).format(Math.abs(r.km_change))} km l'anno`;
    const tail = r.possible === true ? "" : r.possible === false ? " · da sola non basta: sono più di quelle possibili" : " · se oggi le fai";
    return `<li class="${r.possible === false ? "habit-no" : ""}"><strong>${esc(r.name)}</strong>: ${habitUnits(r)} <span class="habit-km">(${km}${tail})</span></li>`;
  }).join("");
  const any = rows.some((r) => r.possible !== false);
  $("habits-none").hidden = any;
  $("habits-none").textContent = any ? "" : "Nessuna abitudine da sola basta a ribaltare il verdetto.";
  const sel = $("life-year");
  if (sel.options.length !== h.years) {
    sel.innerHTML = Array.from({ length: h.years }, (_, i) => `<option value="${i + 1}">${i + 1}</option>`).join("");
    sel.value = String(Math.min(3, h.years));
  }
  if (!$("life-km").value) $("life-km").value = String(Math.round(h.km / 500) * 500);
  if (h.life) {
    const l = h.life;
    const verdict = l.holds ? `la scelta regge: conviene ancora ${WINNER_NAME[l.winner]}`
      : `la scelta cambia: converrebbe ${WINNER_NAME[l.winner]}`;
    $("life-text").textContent = `Con ${nf(0).format(l.series[0])} km l'anno e poi ${nf(0).format(l.series[l.series.length - 1])} dall'anno ${$("life-year").value}, è come percorrere sempre ${nf(0).format(l.km_eff)} km l'anno: ${verdict} (${eur(Math.abs(l.delta))} l'anno di differenza). È uno scenario scelto da te, non una previsione.`;
  } else if (!life) $("life-text").textContent = "";
}
document.addEventListener("click", (e) => {
  if (e.target && e.target.id === "life-go") {
    const km = Number($("life-km").value);
    if (!(km >= 0)) { $("life-text").textContent = "Scrivi quanti km l'anno."; return; }
    renderHabits({ life_from_year: Number($("life-year").value), life_km_after: km });
  }
});

// ── Oltre al costo (13/12, §1.4): CO₂ in uso, soste di ricarica, anni simulati ─
const kgText = (kg) => (kg >= 1000 ? `${nf(1).format(kg / 1000)} t` : `${nf(0).format(Math.round(kg / 10) * 10)} kg`);
async function renderImpact() {
  const box = $("impact");
  if (!["verdict", "final"].includes(S.step) || !S.thermal || !S.electric) { box.hidden = true; return; }
  const key = JSON.stringify([S.thermal, S.electric, S.answers]);
  if (S.impactKey === key) return;
  let m;
  try { m = await api("/api/interview/impact", payload()); } catch (_) { box.hidden = true; return; }
  S.impactKey = key; S.impact = m;
  box.hidden = false;
  const c = m.co2;
  $("co2-t").textContent = `${kgText(c.thermal_kg)} l'anno`;
  $("co2-e").textContent = `${kgText(c.electric_kg)} l'anno`;
  const less = c.difference_kg < 0 ? "l'elettrica" : "la termica";
  $("co2-text").textContent = `Con ${nf(0).format(c.km)} km l'anno ${less} emette ${kgText(Math.abs(c.difference_kg))} di CO₂ in meno ogni anno. Conto solo l'uso: carburante bruciato e corrente presa dalla rete italiana; la costruzione dell'auto e della batteria non è inclusa.`;
  const st = m.stops;
  $("stops-text").hidden = !st;
  if (st) {
    const n = Math.round(st.per_year);
    $("stops-text").textContent = n === 0
      ? `Con i tuoi viaggi lunghi l'elettrica non dovrebbe fermarsi a ricaricare, nemmeno d'inverno (circa ${nf(0).format(st.usable_km)} km tra una ricarica e l'altra, partendo carica).`
      : `Con i tuoi viaggi lunghi, d'inverno l'elettrica si fermerebbe a ricaricare circa ${n} ${n === 1 ? "volta" : "volte"} l'anno (circa ${nf(0).format(st.usable_km)} km tra una ricarica e l'altra, partendo carica a ogni tratta).`;
  }
  const y = m.years;
  $("years-text").hidden = !y;
  if (y) $("years-text").textContent = `Ho simulato ${nf(0).format(y.n)} anni dalla tua settimana, con settimane di ferie e viaggi lunghi che variano: in 8 anni su 10 faresti tra ${nf(0).format(Math.round(y.p10 / 100) * 100)} e ${nf(0).format(Math.round(y.p90 / 100) * 100)} km.`;
}

// ── Barra delle tappe e tempo stimato (§9.5) ─────────────────────────────────
// ── Fumetti di Volta: «Ho già la risposta per te» e avanzamento (B2, B4) ──────
function updateReady(conf) {
  const th = S.setup.thresholds;
  const asking = ["km", "roads", "parking", "place", "years", "details"].includes(S.step);
  // il fumetto compare solo durante le domande; altrove resta nascosto senza consumare la sua unica comparsa
  if (asking) S.ready = VoltaLogic.readyUpdate(S.ready, conf, { show: th.robust_threshold, hide: th.ready_hide_threshold });
  const visible = asking && !!(S.ready && S.ready.visible);
  $("ready").hidden = !visible;
  save();
}

function renderProgressBubble() {
  const n = VoltaLogic.remainingQuestions(S.step, { maxAdaptive: maxAdaptive(), adaptiveAsked: S.adaptiveAsked.length,
                                                    skipRoads: S.kmMode === "guided" && !!S.answers.week });
  const text = ["verdict", "final"].includes(S.step) ? "" : VoltaLogic.progressSentence(n);
  $("progress-bubble").hidden = !text;
  $("progress-bubble").textContent = text;
}

function renderStages() {
  const stages = S.setup.stages;
  const cur = STAGE_OF[S.step];
  $("stages").innerHTML = stages.map((name, i) => {
    const cls = i === cur ? "current" : i <= S.progressMax ? "done" : "";
    return `<li class="${cls}"><button type="button" data-stage="${i}" ${i <= S.progressMax ? "" : "disabled"}
      aria-current="${i === cur ? "step" : "false"}">${esc(name)}</button></li>`;
  }).join("");
  $("stages").querySelectorAll("button[data-stage]").forEach((b) => b.addEventListener("click", () => {
    const i = Number(b.dataset.stage);
    if (i < STAGE_OF[S.step]) { backToStage(i); return; }
    const target = STEPS.find((s) => STAGE_OF[s] === i && s !== "bet") || "auto";
    go(target);
  }));
  const left = Math.max(0, stages.length - 1 - cur);
  $("eta").textContent = S.step === "final" ? "Finito." : left ? `Mancano ${left} tappe, circa ${left * 6} secondi.` : "Ultima tappa.";
}

// ── Riepilogo, confidenza e Volta (§9.5) ─────────────────────────────────────
function renderSummary() {
  const r = S.result;
  const th = S.setup.thresholds;
  $("conf-threshold").style.left = `${th.robust_threshold * 100}%`;
  // 14/12, punto 6: senza auto il riepilogo è vuoto; con le auto ma senza i km è una stima iniziale con i valori base
  const early = !!r && !("km" in S.answers) && !S.answers.week;
  $("sum-early").hidden = !early;
  $("conf-early").hidden = !early;
  if (!r) {
    $("sum-t").textContent = "—"; $("sum-e").textContent = "—";
    $("sum-t-name").textContent = nameOf(S.thermal) || "da scegliere";
    $("sum-e-name").textContent = nameOf(S.electric) || "da scegliere";
    $("conf-pct").textContent = "—"; $("conf-fill").style.width = "0";
    $("conf-text").textContent = S.thermal && S.electric ? "Sto calcolando…" : "Scegli le auto per vedere il costo.";
    $("risk-text").hidden = true;
    setVolta(S.step === "final" ? "festa" : "pensa");
    return;
  }
  const s = r.summary;
  countTo("sum-t", s.annual_thermal, (v) => `${eur(v)}/anno`);
  countTo("sum-e", s.annual_electric, (v) => `${eur(v)}/anno`);
  $("sum-t-name").textContent = r.names.thermal;
  $("sum-e-name").textContent = r.names.electric;
  const who = s.winner === "electric" ? "l'elettrica" : s.winner === "thermal" ? "la termica" : "nessuna delle due";
  $("conf-example").hidden = !(s.confidence != null && s.confidence_example);
  if (s.confidence == null) {
    for (const id of ["conf-pct", "volta-conf-pct"]) $(id).textContent = "—";
    for (const id of ["conf-fill", "volta-conf-fill"]) $(id).style.width = "0";
    $("conf-text").textContent = "Ancora nessuna incertezza dichiarata: tutti i dati usati sono fissati, quindi non c'è uno scenario diverso da confrontare.";
    $("volta-conf-text").textContent = "Ancora nessuna incertezza dichiarata.";
    $("volta-conf-sentence").textContent = "";
  } else {
    countTo("conf-pct", s.confidence, pct);
    countTo("volta-conf-pct", s.confidence, pct);
    for (const id of ["conf-fill", "volta-conf-fill"]) $(id).style.width = `${s.confidence * 100}%`;
    const other = s.winner === "electric" ? "la termica" : "l'elettrica";
    $("conf-text").textContent = `${confSentence(s.confidence, who, other)} Non è una probabilità statistica: è la quota di scenari in cui il verdetto non cambia.`;
    $("volta-conf-text").textContent = s.confidence_text || "";
    $("volta-conf-sentence").textContent = confSentence(s.confidence, who, other);
  }
  $("risk-text").textContent = (s.risk && s.risk.text) || "";
  $("risk-text").hidden = !(s.risk && s.risk.text);
  updateReady(s.confidence);
  renderLevel();
  setVolta(r.mood);
  const demo = $("demo-banner");
  demo.hidden = !(r.is_demo_catalog || r.example);
  demo.textContent = r.is_demo_catalog
    ? "Catalogo di prova e alcuni valori dimostrativi: i risultati servono solo a provare il sito."
    : "Alcuni valori sono provvisori, in attesa del dato reale: sono segnati «provvisorio».";
}

let lastMood = null;
function setVolta(mood) {
  const img = $("volta");
  if (mood === lastMood) return;
  lastMood = mood;
  const MOOD_ALT = { sicuro: "Volta sicuro", pensa: "Volta pensieroso", incerto: "Volta incerto", sorpreso: "Volta sorpreso", festa: "Volta festeggia" };
  const apply = () => {
    img.src = `/images/volta/volta_${mood}.png`;
    img.alt = MOOD_ALT[mood] || "Volta";
    img.classList.remove("swap", "surprise", "tilt");
    if (!REDUCED()) {
      void img.offsetWidth; img.classList.add(mood === "sorpreso" ? "surprise" : "tilt");
      // finito il gesto, Volta torna a respirare
      img.addEventListener("animationend", () => img.classList.remove("surprise", "tilt"), { once: true });
    }
  };
  if (REDUCED()) { apply(); return; }
  img.classList.add("swap"); setTimeout(apply, 150);   // dissolvenza breve tra due espressioni
}

// ── Domande ──────────────────────────────────────────────────────────────────
const nameOf = (id) => {
  const v = S.catalog?.vehicles.find((x) => x.id === id);
  return v ? `${v.brand} ${v.model} ${v.version}` : "";
};

function choices(name, options, current, unknown = true) {
  const opts = unknown ? [...options, ["non_so", "Non so"]] : options;
  return `<div class="choices" role="group">${opts.map(([v, l]) =>
    `<button type="button" class="choice${v === "non_so" ? " unknown" : ""}" data-name="${name}" data-value="${esc(JSON.stringify(v))}"
      aria-pressed="${JSON.stringify(current) === JSON.stringify(v)}">${esc(l)}</button>`).join("")}</div>`;
}

function bindChoices(onPick) {
  $("question").querySelectorAll(".choice[data-value]").forEach((b) => b.addEventListener("click", () => {
    const value = JSON.parse(b.dataset.value);
    $("question").querySelectorAll(`.choice[data-name="${b.dataset.name}"]`).forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    onPick(b.dataset.name, value);
  }));
}

const BUBBLE = {
  bet: () => "Ciao, sono <strong>Volta</strong>, il personaggio che ti accompagna in questa intervista. Prima dei numeri facciamo una scommessa: alla fine vediamo chi aveva ragione.",
  auto: () => (S.suggested
    ? "Ti propongo due auto di prova con un pareggio vicino ai km di chi guida in media: puoi cambiarle."
    : "Scegli le due auto da confrontare: una termica o ibrida e un'elettrica."),
  guess: () => "Un gioco, come la scommessa: indovina. Il risultato te lo dico alla fine.",
  battery: () => "Una domanda di guida: non cambia il costo, solo quando ti fermeresti a ricaricare.",
  km: () => (S.kmMode === "guided" ? weekBubble() : "Quanti chilometri fai in un anno? È la risposta che pesa di più."),
  roads: () => "Città, statali o autostrada? L'elettrica consuma poco in città e di più in autostrada.",
  parking: () => "Dove dorme l'auto la notte? Ricaricare a casa costa molto meno che alla colonnina.",
  place: () => "In che comune vivi? Serve per clima, bollo e assicurazione.",
  years: () => "Per quanti anni pensi di tenerla?",
  details: () => S.currentAdaptive ? "Un'ultima cosa che può spostare il verdetto:" : "Ho tutto quello che mi serve.",
  verdict: () => {
    const r = S.result;
    if (!r) return "Ecco il verdetto.";
    const b = r.charts.verdict.bet;
    if (b.wrong) return "Sorpresa! Il risultato è diverso da quello che avevi scommesso.";
    if (b.gap != null && b.gap > S.setup.thresholds.gap_surprise) return "Sul pareggio eri un po' lontano: guarda dove cade davvero.";
    return S.jumped ? "Ho già abbastanza per risponderti." : "Ecco il verdetto.";
  },
  final: () => "Fatto! Guarda la gara tra le due auto e porta con te il riepilogo.",
};

function renderQuestion() {
  const q = $("question");
  const a = S.answers;
  $("bubble").innerHTML = BUBBLE[S.step]();
  renderProgressBubble();
  $("back").hidden = S.step === "bet";
  // 16/12, fase 2: durante il gioco «Indovina» i numeri restano nascosti, per non suggerire la risposta
  document.querySelector(".side").classList.toggle("guessing", S.step === "guess");
  $("next").hidden = S.step === "final";
  $("next").textContent = S.step === "verdict" ? "Vai al finale" : "Avanti";
  const setup = S.setup;

  if (S.step === "bet") {
    q.innerHTML = `<h2>Sai cambiare una gomma?</h2>
      ${choices("tyre_self_efficacy", [["solo", "Da solo in 10 minuti"], ["youtube", "Con YouTube e un po' di fortuna"], ["aiuto", "Chiamo qualcuno"]], S.tyre_self_efficacy, false)}
      <h2>Secondo te, l'elettrica conviene?</h2>
      ${choices("ev_wins", [["si", "Sì"], ["no", "No"]], S.bet.ev_wins)}
      <div class="slider-row"><label class="label" for="bet-km">Da quanti km all'anno, secondo te, conviene l'elettrica?</label>
        <input type="range" id="bet-km" min="2000" max="60000" step="1000" value="${S.bet.km}">
        <span class="slider-value" id="bet-km-out">${km(S.bet.km)} km/anno</span></div>
      <h2>Vuoi vedere formule e fonti?</h2>
      ${choices("formulas", [[false, "No, solo il verdetto"], [true, "Sì"]], S.formulas, false)}`;
    bindChoices((name, v) => {
      if (name === "ev_wins") S.bet.ev_wins = v;
      // La risposta sulla gomma resta solo nella sessione: non va nel calcolo né nella richiesta al server.
      else if (name === "tyre_self_efficacy") S.tyre_self_efficacy = v;
      else { S[name] = v; S.level = initialLevel(); renderLevel(); renderFormulas(); if (S.result) evaluate(); }
      renderChart(); save();
    });
    const r = $("bet-km");
    r.addEventListener("input", () => { S.bet.km = Number(r.value); $("bet-km-out").textContent = `${km(S.bet.km)} km/anno`; renderChart(); save(); });
  } else if (S.step === "auto") {
    const kind = S.pickKind;
    const list = S.catalog.vehicles.filter((v) => v.kind === kind);
    q.innerHTML = `<h2>Che auto consideri?</h2>
      <div class="pick-tabs">${choices("pick", [["ice", `Termica: ${nameOf(S.thermal) || "da scegliere"}`], ["bev", `Elettrica: ${nameOf(S.electric) || "da scegliere"}`]], kind, false)}</div>
      <div class="cars-mini">${list.map((v) => {
        const picked = (kind === "ice" ? S.thermal : S.electric) === v.id;
        return `<button type="button" class="car-mini${picked ? " picked" : ""}" data-id="${esc(v.id)}" ${v.error ? "disabled" : ""}>
          ${v.image ? `<img src="${esc(v.image)}" alt="">` : silhouette(v)}
          <b>${esc(v.brand)} ${esc(v.model)}</b><small>${esc(v.version)} · ${esc(v.powertrain_label)}</small>
          <small>${v.price != null ? eur(v.price) : "prezzo mancante"}</small>
          ${v.error ? `<span class="flag">Dato mancante: ${esc(v.error)}</span>` : ""}
          ${v.notes.map((n) => `<span class="flag">${esc(n)}</span>`).join("")}
        </button>`; }).join("")}</div>
      <p class="help">Le versioni con dati mancanti non si possono scegliere: il modello non li inventa.</p>`;
    bindChoices((_, v) => { S.pickKind = v; renderQuestion(); });
    q.querySelectorAll(".car-mini").forEach((b) => b.addEventListener("click", () => {
      S.suggested = false;
      if (kind === "ice") { S.thermal = b.dataset.id; S.pickKind = "bev"; } else { S.electric = b.dataset.id; if (!S.thermal) S.pickKind = "ice"; }
      save(); renderQuestion(); evaluate();
    }));
  } else if (S.step === "guess") {
    renderGuess(q);
  } else if (S.step === "battery") {
    renderBattery(q);
  } else if (S.step === "km" && S.kmMode === "guided") {
    renderWeek(q);
    q.insertAdjacentHTML("beforeend", longestTripBox());
    bindLongestTrip();
  } else if (S.step === "km") {
    const bands = Object.entries(setup.km_bands).map(([k, v]) => [v.adt_km, v.label]);
    const value = typeof a.km === "number" ? a.km : null;
    const ep = S.episodes.km || {};
    q.innerHTML = `<h2>Quanto guidi in un anno?</h2>
      ${modeSwitch()}
      <div class="episode">
        <p class="episode-q">Pensa all'ultima settimana: quanti km hai fatto in auto, più o meno?</p>
        <div class="episode-row"><input type="number" id="ep-week-km" min="0" max="5000" step="10" inputmode="numeric" value="${ep.week_km ?? ""}" aria-label="km dell'ultima settimana">
          <span>km</span>
          <div class="choices choices-small" role="group" aria-label="È stata una settimana tipica?">${[["si", "Settimana tipica"], ["piu", "Più del solito"], ["meno", "Meno del solito"]].map(([v, l]) =>
            `<button type="button" class="choice" data-typical="${v}" aria-pressed="${ep.typical === v}">${l}</button>`).join("")}</div></div>
        <p class="note" id="ep-text">${ep.derived != null ? episodeText(ep.derived) : ""}</p>
      </div>
      ${choices("km", bands, a.km)}
      ${kmSlider(value ?? anchorKm())}
      <p class="help">«Non so» usa un profilo tipo e allarga l'incertezza.</p>
      ${longestTripBox()}`;
    bindModeSwitch();
    bindLongestTrip();
    const r = $("km-exact");
    const showKm = (v) => {
      $("km-out").innerHTML = v != null ? `${km(v)} <small>km/anno</small>` : "—";
      if (v != null) { r.value = Math.min(KM_MAX, Math.max(KM_MIN, v)); r.setAttribute("aria-valuetext", `${km(v)} km all'anno`); }
      r.style.setProperty("--fill", `${((Number(r.value) - KM_MIN) / (KM_MAX - KM_MIN)) * 100}%`);
    };
    showKm(value);
    bindChoices((name, v) => { if (name !== "km") return; S.answers.km = v; showKm(typeof v === "number" ? v : null); changed(); });
    r.addEventListener("input", () => { S.answers.km = Number(r.value); showKm(S.answers.km);
      q.querySelectorAll(".choice[data-value]").forEach((x) => x.setAttribute("aria-pressed", "false")); changed(); });
    const wk = $("ep-week-km");
    const fromEpisode = () => {
      const w = Number(wk.value);
      if (!(wk.value !== "" && w >= 0)) return;
      const derived = Math.round(w * S.setup.weeks_per_year);
      S.episodes.km = { ...(S.episodes.km || {}), week_km: w, derived };
      S.answers.km = derived; showKm(derived);
      $("ep-text").textContent = episodeText(derived);
      q.querySelectorAll(".choice[data-value]").forEach((x) => x.setAttribute("aria-pressed", "false"));
      changed();
    };
    wk.addEventListener("change", fromEpisode);
    q.querySelectorAll("[data-typical]").forEach((b) => b.addEventListener("click", () => {
      S.episodes.km = { ...(S.episodes.km || {}), typical: b.dataset.typical };
      q.querySelectorAll("[data-typical]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
      save();
    }));
  } else if (S.step === "roads") {
    q.innerHTML = `<h2>Che tipo di strade fai?</h2>${choices("roads", Object.entries(setup.road_mix).map(([k, v]) => [k, v.label]), a.roads)}`;
    bindChoices((_, v) => { S.answers.roads = v; changed(); });
  } else if (S.step === "parking") {
    q.innerHTML = `<h2>Dove parcheggi la notte?</h2>${choices("parking", Object.entries(setup.parking).map(([k, v]) => [k, v.label]), a.parking)}`;
    bindChoices((_, v) => { S.answers.parking = v; changed(); });
  } else if (S.step === "place") {
    const opts = setup.municipalities.map((m) => `<option value="${esc(m.name)}">${esc(m.province)} · ${esc(m.region)}</option>`).join("");
    q.innerHTML = `<h2>Dove vivi?</h2>
      <label class="field"><span class="label">Comune (capoluoghi)</span>
        <input type="text" id="place" list="places" value="${esc(a.place && a.place !== "non_so" ? a.place : "")}" placeholder="Scrivi il comune" autocomplete="off"></label>
      <datalist id="places">${opts}</datalist>
      ${choices("place_unknown", [], a.place === "non_so" ? "non_so" : null)}
      <p class="help">Per ora il comune non cambia il risultato: clima, bollo e assicurazione restano quelli medi.</p>`;
    const input = $("place");
    input.addEventListener("change", () => { S.answers.place = input.value.trim() || undefined; changed(); });
    bindChoices(() => { S.answers.place = "non_so"; input.value = ""; changed(); });
  } else if (S.step === "years") {
    q.innerHTML = `<div class="episode"><label class="episode-q" for="ep-years">L'ultima auto per quanti anni l'hai tenuta? <span class="help">(facoltativo)</span></label>
        <div class="episode-row"><input type="number" id="ep-years" min="0" max="40" step="1" inputmode="numeric" value="${S.episodes.years_last_car ?? ""}"> <span>anni</span></div></div>
      <h2>E questa, per quanti anni pensi di tenerla?</h2>${choices("years", setup.years.map((y) => [y, `${y} anni`]), a.years)}`;
    $("ep-years").addEventListener("change", (e) => { const v = Number(e.target.value);
      S.episodes.years_last_car = e.target.value !== "" && v >= 0 ? v : undefined; save(); });
    bindChoices((_, v) => { S.answers.years = v; changed(); });
  } else if (S.step === "details") {
    renderAdaptive(q);
  } else if (S.step === "verdict") {
    renderVerdict(q);
  } else if (S.step === "final") {
    renderFinal(q);
  }
  renderFormulas();
}

// ── 16/12, fase 2: giochi «Indovina», viaggio più lungo e batteria ─────────
// Le risposte vanno solo in S.bias (sessione). Il verdetto non le vede mai.
function electricRangeKm() {
  const v = (S.catalog?.vehicles || []).find((x) => x.id === S.electric);
  return v && v.range_real_km ? Math.round(v.range_real_km / 10) * 10 : null;
}
function bandLabel(b, i, n) {
  if (i === 0) return `fino a ${eur(b.max)}`;
  if (i === n - 1) return `oltre ${eur(b.min)}`;
  return `${eur(b.min)} – ${eur(b.max)}`;
}
function bandChoices(name, bands, current) {
  return choices(name, bands.map((b, i) => [i, bandLabel(b, i, bands.length)]), current);
}
function renderGuess(q) {
  const b = S.bias, X = electricRangeKm();
  const bands = S.setup.bias;
  q.innerHTML = `<h2>Indovina: su 10 dei tuoi viaggi, quanti farebbe ${X ? `un'auto con ${km(X)} km di autonomia` : "l'elettrica che hai scelto"} senza fermarsi?</h2>
      ${choices("range_guess", Array.from({ length: 11 }, (_, i) => [i, String(i)]), b.range_guess)}
      <h2>Indovina il conto: quanto spendi di carburante in un anno?</h2>
      ${bandChoices("bill_thermal", bands.fuel_bill, b.bill_thermal)}
      <h2>E quanto spenderesti con l'elettrica?</h2>
      ${bandChoices("bill_electric", bands.power_bill, b.bill_electric)}`;
  bindChoices((name, v) => {
    S.bias = { ...S.bias, [name]: v };
    if (name === "range_guess") S.bias.range_guess_km = X;   // l'autonomia mostrata nella domanda
    save();
  });
}
function longestTripBox() {
  const b = S.bias;
  return `<div class="episode longest">
      <p class="episode-q">Il viaggio più lungo che hai fatto in auto l'anno scorso: quanti km? <span class="help">(facoltativo)</span></p>
      <div class="episode-row"><input type="number" id="longest-km" min="0" max="3000" step="10" inputmode="numeric" value="${b.longest_km ?? ""}" aria-label="km del viaggio più lungo"> <span>km</span>
        <input type="number" id="longest-times" min="0" max="52" step="1" inputmode="numeric" value="${b.longest_times ?? ""}" aria-label="quante volte l'anno"> <span>volte l'anno</span></div>
    </div>`;
}
function bindLongestTrip() {
  const set = (id, key) => $(id).addEventListener("change", (e) => {
    const v = Number(e.target.value);
    S.bias = { ...S.bias, [key]: e.target.value !== "" && v >= 0 ? v : undefined };
    save();
  });
  set("longest-km", "longest_km"); set("longest-times", "longest_times");
}
function renderBattery(q) {
  q.innerHTML = `<h2>Sei in autostrada e la batteria scende: a che punto cerchi una colonnina?</h2>
      ${choices("reserve", [[0.4, "Al 40%"], [0.3, "Al 30%"], [0.2, "Al 20%"], [0.1, "Al 10%"]], S.bias.reserve)}`;
  bindChoices((_, v) => { S.bias = { ...S.bias, reserve: v }; save(); });
}

function renderAdaptive(q) {
  const id = S.currentAdaptive;
  const a = S.answers;
  if (!id) { q.innerHTML = `<h2>Ho già abbastanza per risponderti.</h2>`; return; }
  const u = S.setup.uncertainty;
  if (id === "wallbox") {
    q.innerHTML = `<h2>E la wallbox?</h2>
      <p class="help">Il suo costo entra nel conto solo se va comprata.</p>
      ${choices("wallbox", [["to_buy", "La comprerei"], ["owned", "Ce l'ho già"], ["shared", "C'è quella del condominio"], ["none", "Niente wallbox"]], a.wallbox)}`;
  } else if (id === "incentive") {
    const v = typeof a.incentive === "number" ? a.incentive : 0;
    q.innerHTML = `<h2>Hai diritto a un incentivo già certo?</h2>
      <div class="slider-row"><input type="range" id="inc" min="0" max="${u.incentive.max * 4}" step="250" value="${v}">
      <span class="slider-value" id="inc-out">${eur(v)}</span></div>${choices("incentive", [[0, "Nessuno"]], a.incentive)}
      <p class="help">Solo un incentivo già ottenuto: uno ipotetico non certifica il diritto all'agevolazione.</p>`;
  } else if (id === "work") {
    q.innerHTML = `<h2>Puoi ricaricare al lavoro?</h2>${choices("work", [[true, "Sì"], [false, "No"]], a.work)}`;
  } else if (id === "trips") {
    const t = a.trips && typeof a.trips === "object" ? a.trips : { per_year: 0, km: 0 };
    q.innerHTML = `<h2>Fai viaggi lunghi?</h2>
      <div class="trip-grid"><label class="field"><span class="label">Quante volte l'anno</span><input type="number" id="trip-n" min="0" max="100" value="${t.per_year}"></label>
      <label class="field"><span class="label">Km di un viaggio (andata e ritorno)</span><input type="number" id="trip-km" min="0" max="5000" step="50" value="${t.km}"></label></div>
      <label class="field episode-field"><span class="label">L'ultima volta che hai fatto più di 300 km in un giorno?</span>
        <select id="ep-long"><option value="">—</option>${[["questo_mese", "Questo mese"], ["quest_anno", "Quest'anno"], ["oltre_un_anno", "Più di un anno fa"], ["mai", "Mai"]].map(([v, l]) =>
          `<option value="${v}" ${S.episodes.last_long_trip === v ? "selected" : ""}>${l}</option>`).join("")}</select></label>
      ${choices("trips", [], a.trips === "non_so" ? "non_so" : null)}`;
  } else if (id === "pv") {
    const v = typeof a.pv === "number" ? a.pv : 0;
    q.innerHTML = `<h2>Hai il fotovoltaico?</h2>
      <div class="slider-row"><label class="label" for="pv">Quota dell'energia di casa dal fotovoltaico</label>
      <input type="range" id="pv" min="0" max="1" step="0.05" value="${v}"><span class="slider-value" id="pv-out">${pct(v)}</span></div>
      ${choices("pv", [[0, "No"]], a.pv)}`;
  }
  bindChoices((name, v) => { S.answers[name] = v; changed(); });
  if ($("ep-long")) $("ep-long").addEventListener("change", (e) => { S.episodes.last_long_trip = e.target.value || undefined; save(); });
  const hook = (el, fn) => el && el.addEventListener("input", fn);
  hook($("inc"), (e) => { S.answers.incentive = Number(e.target.value); $("inc-out").textContent = eur(S.answers.incentive); changed(); });
  hook($("pv"), (e) => { S.answers.pv = Number(e.target.value); $("pv-out").textContent = pct(S.answers.pv); changed(); });
  const trip = () => { S.answers.trips = { per_year: Number($("trip-n").value) || 0, km: Number($("trip-km").value) || 0 }; changed(); };
  hook($("trip-n"), trip); hook($("trip-km"), trip);
}


// ── Simulatore della settimana tipo (§9.12) ─────────────────────────────────
const DAYS = [["lun", "L"], ["mar", "M"], ["mer", "M"], ["gio", "G"], ["ven", "V"], ["sab", "S"], ["dom", "D"]];
const ROAD_PRESETS = { citta: { urban: 1 }, mista: { urban: 0.5, extra: 0.5 }, extra: { extra: 1 }, autostrada: { highway: 1 } };
const ROAD_LABELS = { citta: "Città", mista: "Mista", extra: "Extraurbano", autostrada: "Autostrada" };
const presetOf = (sh) => Object.keys(ROAD_PRESETS).find((k) => JSON.stringify(ROAD_PRESETS[k]) === JSON.stringify(
  Object.fromEntries(Object.entries(sh).filter(([, v]) => v > 0)))) || "custom";
const clone = (x) => JSON.parse(JSON.stringify(x));

// Barra di confidenza (richiesta dell'8/12): frase sotto la barra e riquadro «Come si calcola».
// «nel 16%», ma «nell'84%», «nell'8%», «nell'11%»
function nel(text) {
  const head = text.split(",")[0].replace("%", "");
  return head.startsWith("8") || head === "1" || head === "11" ? `nell'${text}` : `nel ${text}`;
}
function confSentence(c, who, other) {
  return c >= 0.5 ? `Conviene ${who} ${nel(pct(c))} degli scenari che considero plausibili.`
    : `Con i dati di oggi conviene ${who}, ma solo ${nel(pct(c))} degli scenari plausibili: negli altri vince ${other}.`;
}
function confHowText(setup) {
  const n = new Intl.NumberFormat("it-IT").format(setup.monte_carlo.samples);
  const robust = pct(setup.thresholds.robust_threshold);
  return `<ol>
    <li>Prendo ${n} scenari possibili.</li>
    <li>I dati a cui hai risposto restano fissi in tutti gli scenari.</li>
    <li>I dati ancora incerti cambiano da uno scenario all'altro: ognuno è estratto tra il suo minimo e il suo massimo,
      più spesso vicino al valore più probabile (distribuzione triangolare).</li>
    <li>In ogni scenario guardo quale auto costa meno. La confidenza è la quota di scenari con lo stesso verdetto del caso base.</li>
    <li>Sopra il ${robust} il verdetto è robusto e l'intervista si può chiudere.</li>
    <li>Negli stessi scenari guardo anche quanto spenderesti in più rispetto all'auto che costa meno: è il rischio in euro.</li></ol>
    <p>Gli scenari sono sempre gli stessi (seme fisso): a parità di risposte il numero non cambia.
    Non è una probabilità statistica: dice quanto il verdetto resiste ai dati che ancora non conosco.</p>`;
}

// Selettore dei km (richiesta dell'8/12): valore grande con unità, estremi etichettati, segni di riferimento.
const KM_MIN = 1000, KM_MAX = 60000;
function kmSlider(value) {
  const pos = (v) => ((v - KM_MIN) / (KM_MAX - KM_MIN)) * 100;
  const marks = [[S.setup.uncertainty.adt_km.base, "profilo tipo"]];
  if (S.setup.km_reference) marks.push([S.setup.km_reference, "media italiana"]);
  return `<div class="km-input">
      <label class="km-input-label" for="km-exact">Oppure scegli il numero esatto</label>
      <output class="km-value" id="km-out" for="km-exact" aria-live="polite">—</output>
      <input type="range" class="km-slider" id="km-exact" min="${KM_MIN}" max="${KM_MAX}" step="500"
        value="${value ?? S.setup.uncertainty.adt_km.base}" aria-describedby="km-scale">
      <div class="km-scale" id="km-scale">
        <span class="km-end" style="left:0">${km(KM_MIN)}</span>
        ${marks.map(([v, l]) => `<span class="km-mark" style="left:${pos(v)}%"><i></i>${esc(l)}<br>${km(v)}</span>`).join("")}
        <span class="km-end" style="right:0">${km(KM_MAX)} km</span>
      </div></div>`;
}

function modeSwitch() {
  return `<div class="choices mode-switch" role="group" aria-label="Modalità">
    <button type="button" class="choice" data-mode="fast" aria-pressed="${S.kmMode !== "guided"}">Veloce: una fascia di km</button>
    <button type="button" class="choice" data-mode="guided" aria-pressed="${S.kmMode === "guided"}">Guidata: descrivo la mia settimana</button></div>`;
}
function bindModeSwitch() {
  $("question").querySelectorAll("[data-mode]").forEach((b) => b.addEventListener("click", () => {
    if (b.dataset.mode === S.kmMode) return;
    S.kmMode = b.dataset.mode;
    // C5: cambiare modo non cancella le risposte dell'altro, le mette da parte e le ritrova al ritorno.
    S.stash = S.stash || {};
    if (S.kmMode === "guided") {
      if (S.answers.km != null) S.stash.km = S.answers.km;
      if (S.answers.roads && S.answers.roads !== "week") S.stash.roads = S.answers.roads;
      if (S.stash.week) S.answers.week = S.stash.week;
      if (!S.answers.week) loadTemplate(Object.keys(S.setup.week_templates.templates)[0]);
      S.answers.roads = "week"; delete S.answers.km;
    } else {
      if (S.answers.week) S.stash.week = S.answers.week;
      delete S.answers.week; if (S.answers.roads === "week") delete S.answers.roads;
      if (S.stash.km != null) S.answers.km = S.stash.km;
      if (S.stash.roads) S.answers.roads = S.stash.roads;
    }
    changed(); renderQuestion(); renderChart();
  }));
}
function loadTemplate(key) {
  const t = S.setup.week_templates.templates[key];
  S.answers.week = { template: key, trips: clone(t.trips), long_trips: clone(t.long_trips), forgot: null };
}

function renderWeek(q) {
  const w = S.answers.week;
  const tpl = S.setup.week_templates;
  const tripRow = (t, i) => `<div class="trip" data-i="${i}">
      <div class="trip-top"><input type="text" class="trip-name" value="${esc(t.name)}" aria-label="Nome del viaggio">
        <button type="button" class="icon-btn trip-del" aria-label="Togli ${esc(t.name)}">×</button></div>
      <div class="trip-fields">
        <label>Km per tratta <input type="number" class="trip-km" min="0" max="2000" step="1" value="${t.km}"></label>
        <label>Strade <select class="trip-road">${Object.entries(ROAD_LABELS).map(([k, l]) => `<option value="${k}"${presetOf(t.shares) === k ? " selected" : ""}>${l}</option>`).join("")}
          ${presetOf(t.shares) === "custom" ? `<option value="custom" selected>Come nel modello</option>` : ""}</select></label>
        <label class="ar"><input type="checkbox" class="trip-ar"${t.round_trip ? " checked" : ""}> Andata e ritorno</label>
      </div>
      <div class="days" role="group" aria-label="Giorni">${DAYS.map(([d, l]) => `<button type="button" class="day" data-day="${d}" aria-pressed="${(t.days || []).includes(d)}" aria-label="${d}">${l}</button>`).join("")}</div>
    </div>`;
  const longRow = (t, i) => `<div class="trip long" data-i="${i}">
      <div class="trip-top"><input type="text" class="trip-name" value="${esc(t.name)}" aria-label="Nome del viaggio lungo">
        <button type="button" class="icon-btn trip-del" aria-label="Togli ${esc(t.name)}">×</button></div>
      <div class="trip-fields">
        <label>Km per tratta <input type="number" class="trip-km" min="0" max="3000" step="10" value="${t.km}"></label>
        <label>Volte all'anno <input type="number" class="trip-times" min="0" max="52" step="1" value="${t.times_per_year}"></label>
        <label class="ar"><input type="checkbox" class="trip-ar"${t.round_trip ? " checked" : ""}> Andata e ritorno</label>
      </div></div>`;
  q.innerHTML = `<h2>Com'è la tua settimana tipo?</h2>
    ${modeSwitch()}
    <p class="help">Parti da un modello e modificalo. I modelli sono ipotesi, non statistiche.</p>
    <div class="choices">${Object.entries(tpl.templates).map(([k, t]) => `<button type="button" class="choice" data-tpl="${k}" aria-pressed="${w.template === k}">${esc(t.label)}</button>`).join("")}</div>
    <div class="trips" id="trips">${w.trips.map(tripRow).join("")}</div>
    <div class="row-buttons">${tpl.tiles.map((t, i) => `<button type="button" class="btn btn-outline btn-small" data-tile="${i}">+ ${esc(t.name)}</button>`).join("")}</div>
    <h3 class="sub">Viaggi lunghi, non settimanali</h3>
    <div class="trips" id="long-trips">${w.long_trips.map(longRow).join("")}</div>
    <button type="button" class="btn btn-outline btn-small" id="add-long">+ Viaggio lungo</button>
    <h3 class="sub">Ti sei dimenticato di qualcosa?</h3>
    <p class="help">Weekend, vacanze, visite: di solito ci si dimentica dei viaggi occasionali.</p>
    ${choices("forgot", [["no", "No, è tutto"], ["maybe", "Forse: allarga i km"], ["add", "Sì, aggiungo un viaggio"]], w.forgot, false)}`;
  bindModeSwitch();
  const update = () => { changed(); renderChart(); };
  q.querySelectorAll("[data-tpl]").forEach((b) => b.addEventListener("click", () => { loadTemplate(b.dataset.tpl); update(); renderQuestion(); }));
  q.querySelectorAll("[data-tile]").forEach((b) => b.addEventListener("click", () => {
    const t = clone(tpl.tiles[Number(b.dataset.tile)]);
    w.trips.push({ ...t, days: ["lun"], round_trip: true }); update(); renderQuestion();
  }));
  $("add-long").addEventListener("click", () => { w.long_trips.push({ name: "Viaggio lungo", km: 200, times_per_year: 2, shares: { highway: 1 }, round_trip: true }); update(); renderQuestion(); });
  const bindRows = (sel, list, isLong) => q.querySelectorAll(`${sel} .trip`).forEach((row) => {
    const t = list[Number(row.dataset.i)];
    row.querySelector(".trip-name").addEventListener("input", (e) => { t.name = e.target.value; save(); });
    row.querySelector(".trip-km").addEventListener("input", (e) => { t.km = Math.max(0, Number(e.target.value) || 0); update(); });
    row.querySelector(".trip-ar").addEventListener("change", (e) => { t.round_trip = e.target.checked; update(); });
    row.querySelector(".trip-del").addEventListener("click", () => { list.splice(Number(row.dataset.i), 1); update(); renderQuestion(); });
    if (isLong) {
      row.querySelector(".trip-times").addEventListener("input", (e) => { t.times_per_year = Math.max(0, Number(e.target.value) || 0); update(); });
    } else {
      row.querySelector(".trip-road").addEventListener("change", (e) => { if (ROAD_PRESETS[e.target.value]) t.shares = clone(ROAD_PRESETS[e.target.value]); update(); });
      row.querySelectorAll(".day").forEach((d) => d.addEventListener("click", () => {
        const days = new Set(t.days || []);
        if (days.has(d.dataset.day)) days.delete(d.dataset.day); else days.add(d.dataset.day);
        t.days = DAYS.map(([x]) => x).filter((x) => days.has(x));
        d.setAttribute("aria-pressed", String(days.has(d.dataset.day))); update();
      }));
    }
  });
  bindRows("#trips", w.trips, false);
  bindRows("#long-trips", w.long_trips, true);
  bindChoices((name, v) => {
    if (name !== "forgot") return;
    w.forgot = v === "add" ? null : v;
    if (v === "add") { w.long_trips.push({ name: "Viaggio dimenticato", km: 100, times_per_year: 4, shares: { extra: 0.5, highway: 0.5 }, round_trip: true }); renderQuestion(); }
    update();
  });
}

function weekBubble() {
  const c = S.result?.charts?.week;
  if (!c) return "Descrivi una settimana normale: io la estendo a tutto l'anno.";
  const w = c.winter || {};
  if (w.needs_charging && c.longest_trip_km) return `Hai un viaggio lungo da ${km(c.longest_trip_km)} km: d'inverno serve una sosta per ricaricare.`;
  return `Con questa settimana fai circa ${km(c.adt_km)} km all'anno.`;
}


// ── Livelli di profondità (§9.11) ───────────────────────────────────────────
const KEY_LABELS = {
  "common.adt_km": ["Km annui", "km/anno"], "common.alpha_urban": ["Quota in città", ""], "common.alpha_highway": ["Quota in autostrada", ""],
  "common.fuel_price": ["Prezzo carburante", "€/l"], "common.price_home": ["Elettricità a casa", "€/kWh"], "common.price_public": ["Ricarica pubblica", "€/kWh"],
  "common.beta": ["Quota di ricarica a casa", ""], "common.eta_home": ["Rendimento ricarica a casa", ""], "common.eta_public": ["Rendimento ricarica pubblica", ""],
  "common.pv_share": ["Quota da fotovoltaico", ""], "common.r": ["Tasso di sconto", ""], "common.T": ["Anni di possesso", "anni"],
  "common.maintenance_km_share": ["Quota della manutenzione che dipende dai km, ipotesi", ""],
  "common.maintenance_km_ref": ["Km a cui si riferisce la manutenzione, ipotesi", "km/anno"],
};
function keyLabel(k) {
  if (KEY_LABELS[k]) return KEY_LABELS[k];
  const [car, name] = k.split(".");
  const names = { list_price: ["Prezzo di listino", "€"], registration_cost: ["Immatricolazione", "€"], residual_value: ["Valore residuo", "€"],
    insurance: ["Assicurazione", "€/anno"], road_tax: ["Bollo", "€/anno"], maintenance_per_km: ["Manutenzione", "€/km"],
    maintenance_annual_ref: ["Manutenzione annua della fonte", "€/anno"],
    wallbox_cost: ["Wallbox", "€"], incentive: ["Incentivo", "€"], discount: ["Sconto", "€"],
    fe_urban: ["Consumo in città", car === "electric" ? "kWh/100 km" : "l/100 km"], fe_extra: ["Consumo extraurbano", car === "electric" ? "kWh/100 km" : "l/100 km"],
    fe_highway: ["Consumo in autostrada", car === "electric" ? "kWh/100 km" : "l/100 km"] };
  const [l, u] = names[name] || [name, ""];
  return [`${l} ${car === "thermal" ? "termica" : "elettrica"}`, u];
}
const fmtVal = (v) => nf(Math.abs(v) < 1 ? 3 : Math.abs(v) < 100 ? 2 : 0).format(v);

// ── Formule e fonti sotto la domanda (14/12, punto 2): solo se alla prima domanda si è scelto «Sì» ──
// Per ogni domanda: le formule che la risposta tocca e i parametri che usa, con min/base/max e fonte da parameters.yaml.
const Q_INFO = {
  auto: { formulas: ["purchase", "price_eff"], keys: ["thermal.list_price", "thermal.discount", "electric.list_price", "electric.discount", "electric.incentive"] },
  km: { formulas: ["tco", "breakeven"], keys: ["common.adt_km"] },
  roads: { formulas: ["variable_thermal", "variable_electric"], keys: ["common.alpha_", "thermal.fe_", "electric.fe_"] },
  parking: { formulas: ["variable_electric"], keys: ["common.eta_", "common.price_", "common.pv_share", "common.beta", "electric.wallbox_cost"] },
  place: { formulas: [], keys: [] },
  years: { formulas: ["annuity", "fixed"], keys: ["common.T", "common.r", "thermal.residual_value", "electric.residual_value"] },
  details: { formulas: ["fixed", "tco"], keys: [] },
};
let FORMULAS = null;
async function loadFormulas() {
  if (FORMULAS) return FORMULAS;
  try { FORMULAS = await (await fetch("/api/interview/formulas")).json(); } catch (_) { FORMULAS = null; }
  return FORMULAS;
}
function tex(src) {
  if (typeof katex === "undefined") return `<code>${esc(src)}</code>`;
  return katex.renderToString(src, { displayMode: true, throwOnError: false, output: "htmlAndMathml" });
}
function renderFormulas() {
  const box = $("q-formulas");
  if (S.formulas !== true || ["verdict", "final"].includes(S.step)) { box.hidden = true; box.innerHTML = ""; return; }
  box.hidden = false;
  if (S.step === "bet") {
    box.innerHTML = "<p class=\"help\">Sotto ogni domanda vedrai le formule che usa e i parametri, con minimo, base, massimo e fonte.</p>";
    return;
  }
  const info = Q_INFO[S.step] || { formulas: [], keys: [] };
  const keys = S.step === "details" && S.currentAdaptive ? [S.currentAdaptive] : info.keys;
  if (!FORMULAS) { loadFormulas().then((f) => { if (f) renderFormulas(); }); }
  const fs = FORMULAS ? info.formulas.filter((id) => FORMULAS.formulas[id]).map((id) => {
    const f = FORMULAS.formulas[id];
    return `<figure class="formula"><figcaption>${esc(f.title)}</figcaption><div class="formula-tex">${tex(f.latex)}</div></figure>`;
  }).join("") : "";
  const params = (S.result && S.result.parameters) || [];
  const rows = params.filter((p) => keys.some((k) => p.key === k || p.key.startsWith(k)));
  const table = !S.result ? "<p class=\"help\">Scegli le auto per vedere i valori dei parametri.</p>"
    : rows.length ? `<table class="param-table"><thead><tr><th>Parametro</th><th>min</th><th>base</th><th>max</th><th>Fonte</th></tr></thead><tbody>${rows.map((p) => {
      const [l, u] = keyLabel(p.key);
      const v = (x) => (x == null ? "—" : fmtVal(x));
      return `<tr><td>${esc(l)}${u ? ` <small>(${esc(u)})</small>` : ""}${p.answered ? ' <span class="tag-ans">risposta</span>' : ""}</td>
        <td class="num">${v(p.min)}</td><td class="num">${v(p.base ?? p.value)}</td><td class="num">${v(p.max)}</td><td class="src">${esc(p.source || "")}</td></tr>`;
    }).join("")}</tbody></table>`
    : keys.length ? "" : "<p class=\"help\">Questa risposta non entra nel calcolo.</p>";
  box.innerHTML = `<p class="sum-label">Formule e fonti</p>${fs}${table}`;
}

function renderLevel() {
  const r = S.result, lv = S.level || 1;
  $("more").hidden = lv >= 3 || !r;
  $("more").textContent = "Mostra formule e fonti";
  const why = $("why"), expert = $("expert");
  why.hidden = !(lv >= 2 && r && r.explain);
  expert.hidden = !(lv >= 3 && r && r.parameters);
  if (!why.hidden) {
    const t = r.explain.thermal, e = r.explain.electric;
    $("why-list").innerHTML = t.map((it, i) => `<button type="button" class="why-item" data-i="${i}">
      <span>${esc(it.label)}</span><span>${eur(it.annual)}</span><span>${eur(e[i].annual)}</span></button>`).join("");
    $("why-list").querySelectorAll(".why-item").forEach((b) => b.addEventListener("click", () => showWhy(Number(b.dataset.i))));
  }
  if (!expert.hidden) {
    $("param-rows").innerHTML = r.parameters.map((p) => {
      const [l, u] = keyLabel(p.key);
      return `<tr><td>${esc(l)}${p.answered ? ' <span class="tag-ans">risposta</span>' : ""}${p.example ? ' <span class="tag-ex">provvisorio</span>' : ""}${p.to_check ? ' <span class="tag-ex tag-check">da verificare</span>' : ""}</td>
        <td><input type="number" step="any" data-key="${esc(p.key)}" value="${p.value}" aria-label="${esc(l)}"> ${esc(u)}</td>
        <td>${p.min == null ? "—" : `${fmtVal(p.min)} – ${fmtVal(p.max)}`}</td><td class="src">${esc(p.source)}</td></tr>`;
    }).join("");
    $("param-rows").querySelectorAll("input[data-key]").forEach((inp) => inp.addEventListener("change", () => {
      S.overrides = { ...(S.overrides || {}), [inp.dataset.key]: Number(inp.value) }; changed();
    }));
  }
}

function showWhy(i) {
  const r = S.result, t = r.explain.thermal[i], e = r.explain.electric[i];
  const rows = (it) => it.inputs.map((x) => { const [l, u] = keyLabel(x.key);
    return `<li><strong>${esc(l)}</strong>: ${fmtVal(x.value)} ${esc(u)}${x.example ? ' <span class="tag-ex">provvisorio</span>' : ""}<br><small>${esc(x.source || "")}</small></li>`; }).join("");
  $("why-detail").hidden = false;
  $("why-detail").innerHTML = `<h4>${esc(t.label)}</h4><p class="formula">${esc(t.formula)}</p>
    <div class="why-cols"><div><p class="sum-label">Termica · ${eur(t.annual)}/anno</p><ul>${rows(t)}</ul></div>
    <div><p class="sum-label">Elettrica · ${eur(e.annual)}/anno</p><ul>${rows(e)}</ul></div></div>`;
}

const FLIP_LABEL = {
  "common.fuel_price": ["Prezzo del carburante", (v) => `${nf(3).format(v)} €/l`],
  "electric.incentive": ["Incentivo sull'elettrica", (v) => eur(v)],
  "electric.discount": ["Sconto sull'elettrica", (v) => eur(v)],
  "common.adt_km": ["Km all'anno", (v) => `${km(v)} km/anno`],
};

function renderVerdict(q) {
  const r = S.result;
  if (!r) { q.innerHTML = "<p>Sto calcolando…</p>"; return; }
  const s = r.summary, v = r.charts.verdict;
  const who = s.winner === "electric" ? "l'elettrica" : "la termica";
  const band = v.band;
  const bet = v.bet;
  const betLine = bet.km != null && s.d_star != null
    ? `Avevi detto ${km(bet.km)} km, il pareggio è a ${km(s.d_star)} km/anno.`
    : bet.km != null ? `Avevi detto ${km(bet.km)} km, ma qui un pareggio non c'è.` : "";
  const betWin = bet.ev_wins && bet.ev_wins !== "non_so"
    ? (bet.wrong ? " E avevi scommesso il contrario sul vincitore." : " Sul vincitore avevi indovinato.") : "";
  q.innerHTML = `<div class="verdict-box">
      <p class="big">Conviene ${who}: ${eur(Math.abs(s.delta))} all'anno in meno.</p>
      <p>${s.d_star != null ? `Pareggio a <strong>${km(s.d_star)} km/anno</strong>; tu ne fai ${km(s.km)}.` : "Le rette non si incrociano."}
        Negli scenari favorevole e sfavorevole all'elettrica la differenza va da ${eur(band.favourable)} a ${eur(band.unfavourable)} all'anno:
        ${esc(band.verdict_text)}.</p>
      <p>${esc(betLine)}${esc(betWin)}</p>
      <p class="framing" id="framing"></p>
    </div>
    <div class="convince"><span>Quanto ti convince questo risultato?</span>
      <div class="choices choices-small" role="group" aria-label="Da 1, per niente, a 5, del tutto">${[1, 2, 3, 4, 5].map((n) =>
        `<button type="button" class="choice" data-convince="${n}" aria-pressed="${S.extra.convince === n}">${n}</button>`).join("")}</div>
      <span class="help">1 per niente, 5 del tutto</span></div>
    <h2>Ribalta il verdetto</h2>
    <p class="help">Quanto dovrebbe cambiare una cosa sola perché vinca l'altra auto?</p>
    <div class="flip-list">${Object.entries(v.flips).map(([k, f]) => {
      const [label, fmt] = FLIP_LABEL[k];
      return `<div class="flip"><span>${label}</span><span>${f.flip == null ? "non basta nessun valore possibile"
        : `<b>${fmt(f.flip)}</b>, oggi ${fmt(f.current ?? 0)}`}</span></div>`; }).join("")}</div>
    ${r.notes.map((n) => `<p class="note">${esc(n)}</p>`).join("")}
    ${level() === "esperto" ? `<p class="note">Formule: TCO annuo = F + c · km, con F = (P − R/(1+r)^T) · a + assicurazione + bollo e c = energia + manutenzione per km; D* = ΔF / Δc. ΔF = ${eur(v.lines.electric.F - v.lines.thermal.F)}/anno, Δc = ${nf(4).format(v.lines.thermal.c - v.lines.electric.c)} €/km.</p>` : ""}
    <p><a class="btn btn-outline" href="/come-e-calcolato">Come è stato calcolato →</a></p>`;
  q.querySelectorAll("[data-convince]").forEach((b) => b.addEventListener("click", () => {
    S.extra.convince = Number(b.dataset.convince);
    q.querySelectorAll("[data-convince]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    save();
  }));
  if (typeof renderFraming === "function") renderFraming();
}

function shareText() {
  const r = S.result, s = r.summary;
  return [
    "Volta – il mio confronto termica/elettrica",
    `${r.names.thermal} vs ${r.names.electric}`,
    `${km(s.km)} km/anno per ${s.years} anni`,
    `Costo annuo: termica ${eur(s.annual_thermal)}, elettrica ${eur(s.annual_electric)}`,
    `Conviene ${s.winner === "electric" ? "l'elettrica" : "la termica"} di ${eur(Math.abs(s.delta))} all'anno`,
    s.d_star != null ? `Pareggio: ${km(s.d_star)} km/anno` : "Pareggio: nessuno",
    s.confidence == null ? "Confidenza: dati insufficienti" : `Confidenza: ${pct(s.confidence)} degli scenari plausibili`,
    r.is_demo_catalog ? "Attenzione: catalogo di prova, numeri dimostrativi." : "",
    location.origin + "/intervista",
  ].filter(Boolean).join("\n");
}

function renderFinal(q) {
  const r = S.result;
  if (!r) { q.innerHTML = "<p>Sto calcolando…</p>"; return; }
  const y = r.charts.years;
  q.innerHTML = `<h2>La gara</h2>
    <p class="help">Le due auto spendono mese per mese: vince chi arriva in fondo spendendo meno. Questo è il saldo di cassa,
      senza valore residuo né attualizzazione: per questo non coincide con il pareggio D*.</p>
    <div class="race">
      <p class="month" id="race-month">Mese 0</p>
      <div class="lane"><div class="lane-head"><span>${esc(r.names.thermal)}</span><span id="race-t">—</span></div><div class="lane-track"><div class="lane-fill t" id="lane-t"></div></div></div>
      <div class="lane"><div class="lane-head"><span>${esc(r.names.electric)}</span><span id="race-e">—</span></div><div class="lane-track"><div class="lane-fill e" id="lane-e"></div></div></div>
      <p class="note">${y.crossover_within_horizon ? `Sorpasso di cassa dell'elettrica al mese ${y.crossover_month}.`
        : y.crossover_month != null ? `Il sorpasso di cassa arriverebbe al mese ${y.crossover_month}, oltre i ${y.horizon_months} mesi di possesso.`
        : "Nessun sorpasso di cassa."} Con il valore residuo, a fine possesso: termica ${eur(y.net_at_horizon.thermal)}, elettrica ${eur(y.net_at_horizon.electric)}.</p>
      <button type="button" class="btn btn-outline" id="race-again">Riguarda la gara</button>
    </div>
    <h2>Il tuo riepilogo</h2>
    <div class="share" id="share">${esc(shareText())}</div>
    <div class="row-buttons">
      <button type="button" class="btn btn-sage" id="copy">Copia il riepilogo</button>
      <a class="btn btn-outline" id="download" download="confronto_termico_elettrico.txt">Scarica (.txt)</a>
      <a class="btn btn-outline" href="/come-e-calcolato">Come è stato calcolato →</a>
    </div>
    <div id="contrib"></div>`;
  const blob = new Blob([shareText()], { type: "text/plain" });
  $("download").href = URL.createObjectURL(blob);
  $("copy").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(shareText()); $("copy").textContent = "Copiato"; }
    catch (_) { const sel = window.getSelection(); const rg = document.createRange(); rg.selectNodeContents($("share")); sel.removeAllRanges(); sel.addRange(rg); }
  });
  $("race-again").addEventListener("click", race);
  race();
  if (typeof renderContrib === "function") renderContrib($("contrib"));
}

let raceTimer = null;
function race() {
  const y = S.result.charts.years;
  const max = Math.max(...y.thermal, ...y.electric);
  const n = y.months.length;
  cancelAnimationFrame(raceTimer);
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let i = reduce ? n - 1 : 0;
  const tick = () => {
    $("race-month").textContent = `Mese ${y.months[i]}`;
    $("lane-t").style.width = `${(y.thermal[i] / max) * 100}%`;
    $("lane-e").style.width = `${(y.electric[i] / max) * 100}%`;
    $("race-t").textContent = eur(y.thermal[i]);
    $("race-e").textContent = eur(y.electric[i]);
    if (i < n - 1) { i += 1; raceTimer = requestAnimationFrame(() => setTimeout(tick, 40)); }
  };
  tick();
}

// ── Grafico della domanda (§9.4) ─────────────────────────────────────────────
const TITLES = {
  bet: ["La tua scommessa", "Teniamola da parte: alla fine la confrontiamo con il risultato."],
  auto: ["Prezzo e valore dopo gli anni di possesso", "Quanto paghi oggi e quanto vale l'auto alla rivendita."],
  km: ["Costo per km al crescere dei km", "Più strada fai, più i costi fissi si diluiscono. Il punto è la tua percorrenza."],
  roads: ["Costo dell'energia per tipo di strada", "Euro ogni 100 km in città, extraurbano e autostrada."],
  parking: ["Ricaricare a casa o alla colonnina", "Spesa mensile per l'energia dell'elettrica con i tuoi km."],
  place: ["Inverno e autonomia", "Autonomia d'inverno in autostrada, con il consumo a −10 °C del catalogo."],
  years: ["Costo cumulato nel tempo", "Esborso mese per mese, senza valore residuo né attualizzazione."],
  details: ["Le due rette", "Costo annuo in funzione dei km: F + c · km."],
  guess: ["Un gioco", "I numeri arrivano dopo."],
  battery: ["Inverno e autonomia", "Autonomia d'inverno in autostrada, con il consumo a −10 °C del catalogo."],
  verdict: ["Il verdetto", "Le due rette, il pareggio D* e i tuoi km."],
  final: ["Costo cumulato nel tempo", "La stessa gara, come grafico."],
};

function chartConfigRaw() {
  const r = S.result;
  const base = { responsive: true, maintainAspectRatio: false, animation: { duration: 300 },
    plugins: { legend: { labels: { color: CT, boxWidth: 12, boxHeight: 12 } } },
    scales: { x: { ticks: { color: CT }, grid: { color: GRID } }, y: { ticks: { color: CT }, grid: { color: GRID } } } };
  const euroY = (o) => { o.scales.y.ticks.callback = (v) => `${nf(0).format(v)} €`; return o; };
  const c = r.charts;
  switch (S.step) {
    case "auto": return { type: "bar", data: { labels: ["Termica", "Elettrica"], datasets: [
      { label: "Prezzo di listino", data: [c.auto.thermal.price, c.auto.electric.price], backgroundColor: P5Theme.electricDark },
      { label: `Valore dopo ${c.auto.years} anni`, data: [c.auto.thermal.residual, c.auto.electric.residual], backgroundColor: P5Theme.electricSoft }] },
      options: euroY(base), example: c.auto.example };
    case "km": {
      if (S.kmMode === "guided" && c.week) {
        const wk = c.week, order = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"];
        const o2 = base; o2.plugins.legend.display = false; o2.scales.y.ticks.callback = (v) => `${km(v)} km`;
        const [lo, hi] = wk.adt_km_range;
        return { type: "bar", data: { labels: ["Lun", "Mar", "Mer", "Gio", "Ven", "Sab", "Dom"], datasets: [
          { label: "Km al giorno", data: order.map((d) => wk.day_km[d]), backgroundColor: E_COLOR, borderRadius: 4 }] }, options: o2,
          example: true, title: ["La tua settimana", "Km per giorno della settimana tipo."],
          extra: `Km all'anno: <strong>${hi > lo ? `da ${km(lo)} a ${km(hi)}` : km(lo)}</strong>. Strade: città ${pct(wk.alphas.urban)}, extraurbano ${pct(wk.alphas.extra)}, autostrada ${pct(wk.alphas.highway)}. Viaggio più lungo: ${km(wk.longest_trip_km)} km per tratta.` };
      }
      const o = base; o.scales.y.ticks.callback = (v) => `${nf(2).format(v)} €/km`; o.scales.x.type = "linear";
      o.scales.x.ticks.callback = (v) => `${km(v)}`;
      const at = (arr) => { const i = c.km.km.reduce((b, k, j) => (Math.abs(k - c.km.user_km) < Math.abs(c.km.km[b] - c.km.user_km) ? j : b), 0); return arr[i]; };
      return { type: "scatter", data: { datasets: [
        { label: "Termica", data: c.km.km.map((k, i) => ({ x: k, y: c.km.thermal[i] })), showLine: true, borderColor: T_COLOR, backgroundColor: T_COLOR, pointRadius: 0, borderWidth: 2.5 },
        { label: "Elettrica", data: c.km.km.map((k, i) => ({ x: k, y: c.km.electric[i] })), showLine: true, borderColor: E_COLOR, backgroundColor: E_COLOR, pointRadius: 0, borderWidth: 2.5 },
        { label: "Tu sei qui", data: [{ x: c.km.user_km, y: at(c.km.thermal) }, { x: c.km.user_km, y: at(c.km.electric) }], backgroundColor: P5Theme.accent, pointRadius: 6 }] },
        options: o, example: c.km.example };
    }
    case "roads": {
      const cls = [["urban", "Città"], ["extra", "Extraurbano"], ["highway", "Autostrada"]];
      const o = base; o.scales.y.ticks.callback = (v) => `${nf(0).format(v)} €`;
      return { type: "bar", data: { labels: cls.map(([, l]) => l), datasets: [
        { label: "Termica (€/100 km)", data: cls.map(([k]) => c.roads.classes[k].thermal_eur_100km), backgroundColor: T_COLOR },
        { label: "Elettrica (€/100 km)", data: cls.map(([k]) => c.roads.classes[k].electric_eur_100km), backgroundColor: E_COLOR }] },
        options: o, example: c.roads.example,
        extra: `Le tue strade: città ${pct(c.roads.alphas.urban)}, extraurbano ${pct(c.roads.alphas.extra)}, autostrada ${pct(c.roads.alphas.highway)}.` };
    }
    case "parking": return { type: "bar", data: { labels: ["Solo a casa", "Solo colonnina", "Con le tue risposte"], datasets: [
      { label: "Energia dell'elettrica (€/mese)", data: [c.charging.monthly_home, c.charging.monthly_public, c.charging.monthly_yours], backgroundColor: [P5Theme.electricSoft, P5Theme.electricDark, E_COLOR] }] },
      options: euroY(base), example: c.charging.example,
      extra: `Ricarica a casa: ${pct(c.charging.beta)}. Differenza casa–colonnina: <strong>${eur(c.charging.monthly_public - c.charging.monthly_home)}/mese</strong>.` +
        (c.charging.wallbox_cost ? ` Wallbox considerata: ${eur(c.charging.wallbox_cost)}.` : "") };
    case "place": case "battery": {
      const w = c.place.winter;
      if (w.error) return { none: `Autonomia non calcolabile: ${w.error}.` };
      const o = base; o.indexAxis = "y"; o.scales.x.ticks.callback = (v) => `${km(v)} km`; o.plugins.legend.display = false;
      return { type: "bar", data: { labels: ["Autonomia d'inverno", "Usabile con riserva", "Tratta del viaggio"], datasets: [
        { data: [w.range_km, w.usable_km, w.leg_km], backgroundColor: [P5Theme.electricDark, E_COLOR, P5Theme.accent] }] }, options: o,
        extra: (w.needs_charging ? `Per ${km(w.leg_km)} km d'inverno serve una ricarica durante il viaggio.` : `${km(w.leg_km)} km si fanno senza ricaricare.`) +
          (w.default_leg ? " Tratta tipo. Indica i tuoi viaggi lunghi per un calcolo su misura." : "") + (c.place.note ? ` ${c.place.note}` : "") };
    }
    case "years": case "final": {
      const y = c.years;
      const o = euroY(base); o.scales.x.type = "linear"; o.scales.x.ticks.callback = (v) => `${v} m`;
      return { type: "scatter", data: { datasets: [
        { label: "Termica", data: y.months.map((m, i) => ({ x: m, y: y.thermal[i] })), showLine: true, pointRadius: 0, borderColor: T_COLOR, borderWidth: 2.5 },
        { label: "Elettrica", data: y.months.map((m, i) => ({ x: m, y: y.electric[i] })), showLine: true, pointRadius: 0, borderColor: E_COLOR, borderWidth: 2.5 }] },
        options: o, example: r.example,
        extra: y.crossover_within_horizon ? `Sorpasso di cassa al mese ${y.crossover_month}.` : "Nessun sorpasso di cassa entro gli anni di possesso." };
    }
    case "details": case "verdict": {
      const v = c.verdict; const L = v.lines;
      const o = euroY(base); o.scales.x.type = "linear"; o.scales.x.ticks.callback = (x) => km(x);
      const ds = [
        { label: "Termica", data: [{ x: 0, y: L.thermal.F }, { x: v.km_max, y: L.thermal.F + L.thermal.c * v.km_max }], showLine: true, pointRadius: 0, borderColor: T_COLOR, borderWidth: 2.5 },
        { label: "Elettrica", data: [{ x: 0, y: L.electric.F }, { x: v.km_max, y: L.electric.F + L.electric.c * v.km_max }], showLine: true, pointRadius: 0, borderColor: E_COLOR, borderWidth: 2.5 },
        { label: "Tu sei qui", data: [{ x: v.user_km, y: L.thermal.F + L.thermal.c * v.user_km }, { x: v.user_km, y: L.electric.F + L.electric.c * v.user_km }], backgroundColor: P5Theme.accent, pointRadius: 6 }];
      if (v.d_star != null && v.d_star <= v.km_max) ds.push({ label: "Pareggio D*", data: [{ x: v.d_star, y: L.thermal.F + L.thermal.c * v.d_star }], backgroundColor: P5Theme.point, pointRadius: 7, pointStyle: "rectRot" });
      return { type: "scatter", data: { datasets: ds }, options: o, example: r.example,
        extra: `Fascia di incertezza: differenza da ${eur(v.band.favourable)} a ${eur(v.band.unfavourable)} all'anno.` };
    }
    default: return null;
  }
}

// Titoli degli assi con le unità, per domanda (richiesta dell'8/12, punto 6)
const AXES = {
  auto: [null, "valore (€)"], km: ["chilometri all'anno (km/anno)", "costo per km (€/km)"], week: [null, "km al giorno"],
  roads: [null, "costo dell'energia (€/100 km)"], parking: [null, "energia dell'elettrica (€/mese)"],
  place: ["distanza (km)", null], battery: ["distanza (km)", null], years: ["mese di possesso", "spesa cumulata (€)"], final: ["mese di possesso", "spesa cumulata (€)"],
  details: ["chilometri all'anno (km/anno)", "costo annuo (€/anno)"], verdict: ["chilometri all'anno (km/anno)", "costo annuo (€/anno)"],
};
function chartConfig() {
  const cfg = chartConfigRaw();
  const key = S.step === "km" && S.kmMode === "guided" ? "week" : S.step;
  const t = cfg && cfg.options && AXES[key];
  if (t) {
    if (t[0]) cfg.options.scales.x.title = P5Theme.title(t[0]);
    if (t[1]) cfg.options.scales.y.title = P5Theme.title(t[1]);
    cfg.options.scales.x.border = { color: P5Theme.axis }; cfg.options.scales.y.border = { color: P5Theme.axis };
  }
  return cfg;
}

function renderChart() {
  const [title, caption] = TITLES[S.step];
  $("chart-title").textContent = title;
  $("chart-caption").textContent = caption;
  const area = $("chart-area");
  if (S.step === "bet" || !S.result) {
    if (S.chart) { S.chart.destroy(); S.chart = null; S.chartKey = null; }
    area.hidden = true;
    $("example-tag").hidden = true;
    $("chart-extra").innerHTML = S.step === "bet"
      ? `<p>Hai detto: <strong>${S.bet.ev_wins === "si" ? "l'elettrica conviene" : S.bet.ev_wins === "no" ? "l'elettrica non conviene" : "non so"}</strong>, da circa <strong>${km(S.bet.km)} km/anno</strong>.</p><p>Resta solo in questa pagina: se la ricarichi, si azzera.</p>`
      : "<p>Scegli una termica e un'elettrica per vedere i grafici.</p>";
    return;
  }
  const cfg = chartConfig();
  if (cfg && cfg.title) { $("chart-title").textContent = cfg.title[0]; $("chart-caption").textContent = cfg.title[1]; }
  if (!cfg || cfg.none) {
    if (S.chart) { S.chart.destroy(); S.chart = null; S.chartKey = null; }
    area.hidden = true; $("chart-extra").innerHTML = esc(cfg?.none || ""); return;
  }
  area.hidden = false;
  $("example-tag").hidden = !cfg.example;
  $("chart-extra").innerHTML = cfg.extra || "";
  if (typeof Chart === "undefined") return;
  // §9.13: se il tipo di grafico non cambia, il grafico si trasforma invece di sparire e ricomparire
  if (S.chart && S.chartKey === `${S.step}:${cfg.type}`) {
    S.chart.data = cfg.data; S.chart.options = cfg.options; S.chart.update();
  } else {
    if (S.chart) S.chart.destroy();
    S.chart = new Chart($("chart"), { type: cfg.type, data: cfg.data, options: cfg.options });
    S.chartKey = `${S.step}:${cfg.type}`;
  }
}

// ── Navigazione ──────────────────────────────────────────────────────────────
let timer = null;
function changed() { save(); clearTimeout(timer); timer = setTimeout(evaluate, 150); }

// ── Pila delle risposte (14/12, punti 4-5) ──────────────────────────────────
// Ogni passo ricorda lo stato com'era quando ci si è arrivati. Avanti mette in pila quello del passo che si lascia;
// Indietro lo riprende, così la risposta data lì e tutte le successive sono dimenticate: riepilogo, confidenza e
// domanda successiva si ricalcolano sullo stato ridotto (i parametri senza risposta tornano all'intervallo
// triangolare, con lo stesso seme). La barra delle tappe invece non torna indietro (§9.5: progressMax resta).
const SNAP_FIELDS = ["step", "answers", "thermal", "electric", "suggested", "pickKind", "kmMode", "episodes",
                     "adaptiveAsked", "currentAdaptive", "extra", "bias"];
function snapshot() {
  const o = {};
  for (const k of SNAP_FIELDS) o[k] = S[k] === undefined ? null : JSON.parse(JSON.stringify(S[k]));
  return o;
}
const SNAP_DEFAULTS = { answers: {}, episodes: {}, adaptiveAsked: [], extra: {}, pickKind: "ice", bias: {} };
function applySnapshot(o) {
  for (const k of SNAP_FIELDS) {
    const v = o[k] == null && k in SNAP_DEFAULTS ? SNAP_DEFAULTS[k] : o[k];
    S[k] = v == null ? null : JSON.parse(JSON.stringify(v));
  }
}

function go(step, push = true) {
  if (push && step !== S.step) S.history.push(S.arrival || snapshot());
  S.step = step;
  // B7: la coppia d'esempio si propone entrando nella scelta delle auto, non prima (14/12, punto 6)
  if (step === "auto" && !S.thermal && !S.electric && S.setup.suggested_pair) {
    S.thermal = S.setup.suggested_pair.thermal_id; S.electric = S.setup.suggested_pair.electric_id; S.suggested = true;
  }
  if (push) S.arrival = snapshot();
  S.progressMax = Math.max(S.progressMax, STAGE_OF[step]);
  save(); renderStages(); renderQuestion(); renderChart(); renderProgressBubble(); renderBest(); renderHabits(); renderImpact();
  evaluate().then(() => { if (["verdict", "final"].includes(S.step)) renderQuestion(); });
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function requireAnswer() {
  const a = S.answers;
  const need = { km: "km", roads: "roads", parking: "parking", place: "place", years: "years" }[S.step];
  if (S.step === "auto" && !(S.thermal && S.electric)) return "Scegli una termica e un'elettrica.";
  if (S.step === "km" && S.kmMode === "guided") {
    const w = a.week;
    if (!w || !(w.trips || []).length) return "Aggiungi almeno un viaggio alla settimana.";
    if (!w.forgot) return "Rispondi a «Ti sei dimenticato di qualcosa?».";
    return null;
  }
  if (need && !(need in a)) return "Rispondi oppure scegli «Non so».";
  if (S.step === "guess" && ["range_guess", "bill_thermal", "bill_electric"].some((k) => !(k in S.bias)))
    return "Rispondi alle tre domande del gioco, anche con «Non so».";
  if (S.step === "battery" && !("reserve" in S.bias)) return "Rispondi oppure scegli «Non so».";
  if (S.step === "details" && S.currentAdaptive && !(S.currentAdaptive in a)) return "Rispondi oppure scegli «Non so».";
  return null;
}

async function next() {
  const msg = requireAnswer();
  if (msg) { $("error").hidden = false; $("error").textContent = msg; return; }
  $("error").hidden = true;
  const order = ["bet", "auto", "guess", "km", "roads", "parking", "place", "years", "battery"];
  if (S.step === "battery" && S.jumped) { S.currentAdaptive = null; go("verdict"); return; }   // arrivati dal «Vedi il verdetto»
  if (order.includes(S.step) && S.step !== "battery") {
    let target = order[order.indexOf(S.step) + 1];
    if (target === "roads" && S.kmMode === "guided" && S.answers.week) target = "parking";   // la settimana dice già le strade
    go(target); return;
  }
  if (S.step === "battery" || S.step === "details") {
    if (S.step === "details" && S.currentAdaptive) S.adaptiveAsked.push(S.currentAdaptive);
    const r = await evaluate();
    if (!r) return;
    // B2: a confidenza robusta decide l'utente con il fumetto; qui si va al verdetto solo se le domande sono finite
    if (!r.next_question || S.adaptiveAsked.length >= maxAdaptive()) {
      S.jumped = r.robust; S.currentAdaptive = null; go("verdict"); return;
    }
    S.currentAdaptive = r.next_question;
    if (S.step === "details") { save(); renderQuestion(); renderChart(); } else go("details");
    return;
  }
  if (S.step === "verdict") go("final");
}

function back() {
  const prev = S.history.pop();
  if (!prev) return;
  applySnapshot(prev);
  S.arrival = prev;
  S.jumped = false;
  $("error").hidden = true;
  go(prev.step, false);
  evaluate();
}
// Cliccare una tappa precedente equivale a premere Indietro più volte.
function backToStage(i) {
  while (S.history.length && STAGE_OF[S.step] > i) {
    const prev = S.history.pop();
    applySnapshot(prev); S.arrival = prev;
  }
  S.jumped = false;
  go(S.step, false);
  evaluate();
}

// ── Silhouette ───────────────────────────────────────────────────────────────
const SIL = {
  citycar: "M14 46 Q16 30 34 28 L52 18 Q60 14 74 16 L92 18 Q104 20 110 34 L118 38 Q124 40 124 46 Z",
  berlina: "M6 46 Q8 34 24 32 L44 20 Q52 16 66 16 L90 18 Q100 20 108 30 L126 34 Q134 36 134 46 Z",
  suv: "M8 46 L8 30 Q10 24 20 24 L36 14 Q42 10 54 10 L98 10 Q108 10 114 20 L126 24 Q132 26 132 36 L132 46 Z",
};
function silhouette(v) {
  const path = SIL[String(v.body_type).toLowerCase()] || SIL.berlina;
  return `<svg viewBox="0 0 140 56" aria-hidden="true"><path d="${path}" fill="${v.kind === "bev" ? E_COLOR : T_COLOR}"/>
    <circle cx="38" cy="46" r="8" fill="#0B1220"/><circle cx="104" cy="46" r="8" fill="#0B1220"/></svg>`;
}

// ── Avvio ────────────────────────────────────────────────────────────────────
async function init() {
  const [setup, catalog] = await Promise.all([api("/api/interview/setup"), api("/api/catalog")]);
  S.setup = setup; S.catalog = catalog;
  document.querySelectorAll(".conf-how-body").forEach((el) => { el.innerHTML = confHowText(setup); });
  document.querySelectorAll(".conf-robust").forEach((el) => { el.style.left = `${setup.thresholds.robust_threshold * 100}%`; });
  restore();
  S.level = initialLevel();   // un livello salvato prima del 16/12 non conta più
  if (!S.started) S.started = Date.now();
  if (!S.session) S.session = (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random()}`);
  if (!S.arms) { try { S.arms = await api("/api/contrib/arms", { session: S.session }); } catch (_) { S.arms = {}; } }
  save();
  $("more").addEventListener("click", () => { S.formulas = true; S.level = initialLevel(); save(); renderFormulas(); evaluate(); });
  $("expert-reset").addEventListener("click", () => { S.overrides = {}; save(); evaluate(); });
  $("ready-go").addEventListener("click", () => { S.ready = VoltaLogic.readyDismiss(S.ready); S.jumped = true;
    S.currentAdaptive = null; $("ready").hidden = true; go("reserve" in S.bias ? "verdict" : "battery"); });
  $("ready-stay").addEventListener("click", () => { S.ready = VoltaLogic.readyDismiss(S.ready); $("ready").hidden = true; save(); });
  if (!S.arrival) S.arrival = snapshot();
  $("next").addEventListener("click", next);
  $("back").addEventListener("click", back);
  $("restart").addEventListener("click", (e) => {
    e.preventDefault();
    try { sessionStorage.removeItem(SESSION_KEY); } catch (_) { /* */ }
    location.reload();
  });
  renderStages(); renderQuestion(); renderSummary(); renderChart(); renderProgressBubble();
  // la domanda si ridisegna dopo il calcolo solo dove mostra il risultato: altrove ricreerebbe gli elementi
  // sotto il puntatore (14/12, punto 1: lo slider della scommessa si bloccava mentre arrivava il calcolo)
  if (S.thermal && S.electric) evaluate().then(() => { if (["verdict", "final"].includes(S.step)) renderQuestion(); });
}

document.addEventListener("DOMContentLoaded", () => init().catch((err) => {
  $("error").hidden = false; $("error").textContent = `Impossibile caricare l'intervista: ${err.message}.`;
}));
