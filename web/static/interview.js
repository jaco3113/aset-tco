/* Intervista con Volta (specifica v3, §9). I numeri arrivano tutti dal modello (/api/interview). */
"use strict";

const $ = (id) => document.getElementById(id);
const nf = (d) => new Intl.NumberFormat("it-IT", { minimumFractionDigits: d, maximumFractionDigits: d, useGrouping: "always" });
const eur = (v, d = 0) => (v == null ? "—" : `${nf(d).format(v)} €`);
const km = (v) => (v == null ? "—" : nf(0).format(v));
const pct = (v) => `${nf(0).format(v * 100)}%`;
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const CT = "#C9D6EA", GRID = "rgba(201, 214, 234, 0.10)", T_COLOR = "#94A3B8", E_COLOR = "#3B82F6";
const SESSION_KEY = "p5_interview";

const STEPS = ["bet", "auto", "km", "roads", "parking", "place", "years", "details", "verdict", "final"];
const STAGE_OF = { bet: 0, auto: 0, km: 1, roads: 2, parking: 3, place: 4, years: 5, details: 6, verdict: 7, final: 7 };
const MAX_ADAPTIVE = 3;

const S = {
  setup: null, catalog: null, step: "bet", history: [], answers: {}, bet: { ev_wins: null, km: 15000 },
  know: null, formulas: null, thermal: null, electric: null, pickKind: "ice", progressMax: 0,
  result: null, adaptiveAsked: [], currentAdaptive: null, jumped: false, chart: null, seq: 0,
};

// ── Persistenza solo di sessione (§3.6: la scommessa non esce dalla sessione) ──
function save() {
  try {
    sessionStorage.setItem(SESSION_KEY, JSON.stringify({
      answers: S.answers, bet: S.bet, know: S.know, formulas: S.formulas, thermal: S.thermal, electric: S.electric,
      step: S.step, history: S.history, progressMax: S.progressMax, adaptiveAsked: S.adaptiveAsked,
    }));
  } catch (_) { /* storage non disponibile */ }
}
function restore() {
  try {
    const d = JSON.parse(sessionStorage.getItem(SESSION_KEY) || "null");
    if (d) Object.assign(S, d);
  } catch (_) { /* ignora */ }
}
const level = () => (S.know === "molto" || S.formulas === true ? "esperto" : "base");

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
    thermal_id: S.thermal, electric_id: S.electric, answers: S.answers, bet: S.bet,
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
    renderSummary(); renderChart(); renderStages();
    return r;
  } catch (err) {
    if (seq !== S.seq) return null;
    $("error").hidden = false;
    $("error").textContent = `Non riesco a calcolare: ${err.message}.`;
    return null;
  }
}

// ── Barra delle tappe e tempo stimato (§9.5) ─────────────────────────────────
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
  if (!r) {
    $("sum-t").textContent = "—"; $("sum-e").textContent = "—";
    $("sum-t-name").textContent = nameOf(S.thermal) || "da scegliere";
    $("sum-e-name").textContent = nameOf(S.electric) || "da scegliere";
    $("conf-pct").textContent = "—"; $("conf-fill").style.width = "0";
    setVolta(S.step === "final" ? "festa" : "pensa");
    return;
  }
  const s = r.summary;
  $("sum-t").textContent = `${eur(s.annual_thermal)}/anno`;
  $("sum-e").textContent = `${eur(s.annual_electric)}/anno`;
  $("sum-t-name").textContent = r.names.thermal;
  $("sum-e-name").textContent = r.names.electric;
  $("conf-pct").textContent = pct(s.confidence);
  $("conf-fill").style.width = `${s.confidence * 100}%`;
  const who = s.winner === "electric" ? "l'elettrica" : s.winner === "thermal" ? "la termica" : "nessuna delle due";
  $("conf-text").textContent = `Conviene ${who} nel ${pct(s.confidence)} degli scenari che considero plausibili. ` +
    "Non è una probabilità statistica: è la quota di scenari in cui il verdetto non cambia.";
  setVolta(r.mood);
  const demo = $("demo-banner");
  demo.hidden = !(r.is_demo_catalog || r.example);
  demo.textContent = r.is_demo_catalog
    ? "Catalogo di prova e alcuni valori dimostrativi: i risultati servono solo a provare il sito."
    : "Alcuni valori sono dimostrativi (segnati con «esempio»).";
}

let lastMood = null;
function setVolta(mood) {
  const img = $("volta");
  if (mood === lastMood) return;
  lastMood = mood;
  img.src = `/images/volta/volta_${mood}.png`;
  img.alt = `Volta (${mood})`;
  img.classList.remove("bounce"); void img.offsetWidth; img.classList.add("bounce");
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
  $("question").querySelectorAll(".choice").forEach((b) => b.addEventListener("click", () => {
    const value = JSON.parse(b.dataset.value);
    $("question").querySelectorAll(`.choice[data-name="${b.dataset.name}"]`).forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    onPick(b.dataset.name, value);
  }));
}

const BUBBLE = {
  bet: () => "Ciao, sono <strong>Volta</strong>. Prima dei numeri facciamo una scommessa: alla fine vediamo chi aveva ragione.",
  auto: () => "Scegli le due auto da confrontare: una termica (o ibrida) e un'elettrica.",
  km: () => "Quanti chilometri fai in un anno? È la risposta che pesa di più.",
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
  $("back").hidden = S.step === "bet";
  $("next").hidden = S.step === "final";
  $("next").textContent = S.step === "verdict" ? "Vai al finale" : "Avanti";
  const setup = S.setup;

  if (S.step === "bet") {
    q.innerHTML = `<h2>Secondo te, l'elettrica conviene?</h2>
      ${choices("ev_wins", [["si", "Sì"], ["no", "No"]], S.bet.ev_wins)}
      <div class="slider-row"><label class="label" for="bet-km">Da quanti km all'anno, secondo te, conviene l'elettrica?</label>
        <input type="range" id="bet-km" min="2000" max="60000" step="1000" value="${S.bet.km}">
        <span class="slider-value" id="bet-km-out">${km(S.bet.km)} km/anno</span></div>
      <h2>Quanto ne sai di auto e costi?</h2>
      ${choices("know", [["poco", "Poco"], ["abbastanza", "Abbastanza"], ["molto", "Molto"]], S.know, false)}
      <h2>Vuoi vedere formule e fonti?</h2>
      ${choices("formulas", [[false, "No, solo il verdetto"], [true, "Sì"]], S.formulas, false)}`;
    bindChoices((name, v) => { if (name === "ev_wins") S.bet.ev_wins = v; else S[name] = v; save(); });
    const r = $("bet-km");
    r.addEventListener("input", () => { S.bet.km = Number(r.value); $("bet-km-out").textContent = `${km(S.bet.km)} km/anno`; save(); });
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
      if (kind === "ice") { S.thermal = b.dataset.id; S.pickKind = "bev"; } else { S.electric = b.dataset.id; if (!S.thermal) S.pickKind = "ice"; }
      save(); renderQuestion(); evaluate();
    }));
  } else if (S.step === "km") {
    const bands = Object.entries(setup.km_bands).map(([k, v]) => [v.adt_km, v.label]);
    const value = typeof a.km === "number" ? a.km : null;
    q.innerHTML = `<h2>Quanto guidi in un anno?</h2>
      ${choices("km", bands, a.km)}
      <div class="slider-row"><label class="label" for="km-exact">Oppure il numero esatto</label>
        <input type="range" id="km-exact" min="1000" max="60000" step="500" value="${value ?? setup.uncertainty.adt_km.base}">
        <span class="slider-value" id="km-out">${value != null ? `${km(value)} km/anno` : "—"}</span></div>
      <p class="help">«Non so» usa un profilo tipo e allarga l'incertezza.</p>`;
    bindChoices((_, v) => { S.answers.km = v; if (typeof v === "number") $("km-out").textContent = `${km(v)} km/anno`; changed(); });
    const r = $("km-exact");
    r.addEventListener("input", () => { S.answers.km = Number(r.value); $("km-out").textContent = `${km(r.value)} km/anno`;
      q.querySelectorAll(".choice").forEach((x) => x.setAttribute("aria-pressed", "false")); changed(); });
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
      <p class="help">Clima, bollo e RC per territorio arrivano con i dati del milestone M3: per ora il comune resta nel riepilogo.</p>`;
    const input = $("place");
    input.addEventListener("change", () => { S.answers.place = input.value.trim() || undefined; changed(); });
    bindChoices(() => { S.answers.place = "non_so"; input.value = ""; changed(); });
  } else if (S.step === "years") {
    q.innerHTML = `<h2>Per quanti anni la tieni?</h2>${choices("years", setup.years.map((y) => [y, `${y} anni`]), a.years)}`;
    bindChoices((_, v) => { S.answers.years = v; changed(); });
  } else if (S.step === "details") {
    renderAdaptive(q);
  } else if (S.step === "verdict") {
    renderVerdict(q);
  } else if (S.step === "final") {
    renderFinal(q);
  }
}

function renderAdaptive(q) {
  const id = S.currentAdaptive;
  const a = S.answers;
  if (!id) { q.innerHTML = `<h2>Ho già abbastanza per risponderti.</h2>`; return; }
  const u = S.setup.uncertainty;
  if (id === "wallbox") {
    q.innerHTML = `<h2>Installeresti una wallbox?</h2>${choices("wallbox", [[true, "Sì"], [false, "No"]], a.wallbox)}`;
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
      ${choices("trips", [], a.trips === "non_so" ? "non_so" : null)}`;
  } else if (id === "pv") {
    const v = typeof a.pv === "number" ? a.pv : 0;
    q.innerHTML = `<h2>Hai il fotovoltaico?</h2>
      <div class="slider-row"><label class="label" for="pv">Quota dell'energia di casa dal fotovoltaico</label>
      <input type="range" id="pv" min="0" max="1" step="0.05" value="${v}"><span class="slider-value" id="pv-out">${pct(v)}</span></div>
      ${choices("pv", [[0, "No"]], a.pv)}`;
  }
  bindChoices((name, v) => { S.answers[name] = v; changed(); });
  const hook = (el, fn) => el && el.addEventListener("input", fn);
  hook($("inc"), (e) => { S.answers.incentive = Number(e.target.value); $("inc-out").textContent = eur(S.answers.incentive); changed(); });
  hook($("pv"), (e) => { S.answers.pv = Number(e.target.value); $("pv-out").textContent = pct(S.answers.pv); changed(); });
  const trip = () => { S.answers.trips = { per_year: Number($("trip-n").value) || 0, km: Number($("trip-km").value) || 0 }; changed(); };
  hook($("trip-n"), trip); hook($("trip-km"), trip);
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
    </div>
    <h2>Ribalta il verdetto</h2>
    <p class="help">Quanto dovrebbe cambiare una cosa sola perché vinca l'altra auto?</p>
    <div class="flip-list">${Object.entries(v.flips).map(([k, f]) => {
      const [label, fmt] = FLIP_LABEL[k];
      return `<div class="flip"><span>${label}</span><span>${f.flip == null ? "non basta nessun valore possibile"
        : `<b>${fmt(f.flip)}</b> (oggi ${fmt(f.current ?? 0)})`}</span></div>`; }).join("")}</div>
    ${r.notes.map((n) => `<p class="note">${esc(n)}</p>`).join("")}
    ${level() === "esperto" ? `<p class="note">Formule: TCO annuo = F + c · km, con F = (P − R/(1+r)^T) · a + assicurazione + bollo e c = energia + manutenzione per km; D* = ΔF / Δc. ΔF = ${eur(v.lines.electric.F - v.lines.thermal.F)}/anno, Δc = ${nf(4).format(v.lines.thermal.c - v.lines.electric.c)} €/km.</p>` : ""}
    <p><a class="btn btn-outline" href="/come-e-calcolato">Come è stato calcolato →</a></p>`;
}

function shareText() {
  const r = S.result, s = r.summary;
  return [
    "Termico vs Elettrico – il mio confronto",
    `${r.names.thermal} vs ${r.names.electric}`,
    `${km(s.km)} km/anno per ${s.years} anni`,
    `Costo annuo: termica ${eur(s.annual_thermal)}, elettrica ${eur(s.annual_electric)}`,
    `Conviene ${s.winner === "electric" ? "l'elettrica" : "la termica"} di ${eur(Math.abs(s.delta))} all'anno`,
    s.d_star != null ? `Pareggio: ${km(s.d_star)} km/anno` : "Pareggio: nessuno",
    `Confidenza: ${pct(s.confidence)} degli scenari plausibili`,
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
    </div>`;
  const blob = new Blob([shareText()], { type: "text/plain" });
  $("download").href = URL.createObjectURL(blob);
  $("copy").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(shareText()); $("copy").textContent = "Copiato"; }
    catch (_) { const sel = window.getSelection(); const rg = document.createRange(); rg.selectNodeContents($("share")); sel.removeAllRanges(); sel.addRange(rg); }
  });
  $("race-again").addEventListener("click", race);
  race();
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
  verdict: ["Il verdetto", "Le due rette, il pareggio D* e i tuoi km."],
  final: ["Costo cumulato nel tempo", "La stessa gara, come grafico."],
};

function chartConfig() {
  const r = S.result;
  const base = { responsive: true, maintainAspectRatio: false, animation: { duration: 300 },
    plugins: { legend: { labels: { color: CT, boxWidth: 12, boxHeight: 12 } } },
    scales: { x: { ticks: { color: CT }, grid: { color: GRID } }, y: { ticks: { color: CT }, grid: { color: GRID } } } };
  const euroY = (o) => { o.scales.y.ticks.callback = (v) => `${nf(0).format(v)} €`; return o; };
  const c = r.charts;
  switch (S.step) {
    case "auto": return { type: "bar", data: { labels: ["Termica", "Elettrica"], datasets: [
      { label: "Prezzo di listino", data: [c.auto.thermal.price, c.auto.electric.price], backgroundColor: "#1D4ED8" },
      { label: `Valore dopo ${c.auto.years} anni`, data: [c.auto.thermal.residual, c.auto.electric.residual], backgroundColor: "#93C5FD" }] },
      options: euroY(base), example: c.auto.example };
    case "km": {
      const o = base; o.scales.y.ticks.callback = (v) => `${nf(2).format(v)} €/km`; o.scales.x.type = "linear";
      o.scales.x.ticks.callback = (v) => `${km(v)}`;
      const at = (arr) => { const i = c.km.km.reduce((b, k, j) => (Math.abs(k - c.km.user_km) < Math.abs(c.km.km[b] - c.km.user_km) ? j : b), 0); return arr[i]; };
      return { type: "scatter", data: { datasets: [
        { label: "Termica", data: c.km.km.map((k, i) => ({ x: k, y: c.km.thermal[i] })), showLine: true, borderColor: T_COLOR, backgroundColor: T_COLOR, pointRadius: 0, borderWidth: 2.5 },
        { label: "Elettrica", data: c.km.km.map((k, i) => ({ x: k, y: c.km.electric[i] })), showLine: true, borderColor: E_COLOR, backgroundColor: E_COLOR, pointRadius: 0, borderWidth: 2.5 },
        { label: "Tu sei qui", data: [{ x: c.km.user_km, y: at(c.km.thermal) }, { x: c.km.user_km, y: at(c.km.electric) }], backgroundColor: "#FBBF24", pointRadius: 6 }] },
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
      { label: "Energia dell'elettrica (€/mese)", data: [c.charging.monthly_home, c.charging.monthly_public, c.charging.monthly_yours], backgroundColor: ["#93C5FD", "#1D4ED8", E_COLOR] }] },
      options: euroY(base), example: c.charging.example,
      extra: `Ricarica a casa: ${pct(c.charging.beta)}. Differenza casa–colonnina: <strong>${eur(c.charging.monthly_public - c.charging.monthly_home)}/mese</strong>.` +
        (c.charging.wallbox_cost ? ` Wallbox considerata: ${eur(c.charging.wallbox_cost)}.` : "") };
    case "place": {
      const w = c.place.winter;
      if (w.error) return { none: `Autonomia non calcolabile: ${w.error}.` };
      const o = base; o.indexAxis = "y"; o.scales.x.ticks.callback = (v) => `${km(v)} km`; o.plugins.legend.display = false;
      return { type: "bar", data: { labels: ["Autonomia d'inverno", "Usabile con riserva", "Tratta del viaggio"], datasets: [
        { data: [w.range_km, w.usable_km, w.leg_km], backgroundColor: ["#1D4ED8", E_COLOR, "#FBBF24"] }] }, options: o,
        extra: (w.needs_charging ? `Per ${km(w.leg_km)} km d'inverno serve una ricarica durante il viaggio.` : `${km(w.leg_km)} km si fanno senza ricaricare.`) +
          (w.default_leg ? " (Tratta di esempio: indica i viaggi lunghi per la tua.)" : "") + (c.place.note ? ` ${c.place.note}` : "") };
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
        { label: "Tu sei qui", data: [{ x: v.user_km, y: L.thermal.F + L.thermal.c * v.user_km }, { x: v.user_km, y: L.electric.F + L.electric.c * v.user_km }], backgroundColor: "#FBBF24", pointRadius: 6 }];
      if (v.d_star != null && v.d_star <= v.km_max) ds.push({ label: "Pareggio D*", data: [{ x: v.d_star, y: L.thermal.F + L.thermal.c * v.d_star }], backgroundColor: "#F1F5FB", pointRadius: 7, pointStyle: "rectRot" });
      return { type: "scatter", data: { datasets: ds }, options: o, example: r.example,
        extra: `Fascia di incertezza: differenza da ${eur(v.band.favourable)} a ${eur(v.band.unfavourable)} all'anno.` };
    }
    default: return null;
  }
}

function renderChart() {
  const [title, caption] = TITLES[S.step];
  $("chart-title").textContent = title;
  $("chart-caption").textContent = caption;
  if (S.chart) { S.chart.destroy(); S.chart = null; }
  const area = $("chart-area");
  if (S.step === "bet" || !S.result) {
    area.hidden = true;
    $("example-tag").hidden = true;
    $("chart-extra").innerHTML = S.step === "bet"
      ? `<p>Hai detto: <strong>${S.bet.ev_wins === "si" ? "l'elettrica conviene" : S.bet.ev_wins === "no" ? "l'elettrica non conviene" : "non so"}</strong>, da circa <strong>${km(S.bet.km)} km/anno</strong>.</p><p>Resta solo in questa sessione del browser.</p>`
      : "<p>Scegli una termica e un'elettrica per vedere i grafici.</p>";
    return;
  }
  const cfg = chartConfig();
  if (!cfg || cfg.none) { area.hidden = true; $("chart-extra").innerHTML = esc(cfg?.none || ""); return; }
  area.hidden = false;
  $("example-tag").hidden = !cfg.example;
  $("chart-extra").innerHTML = cfg.extra || "";
  if (typeof Chart !== "undefined") S.chart = new Chart($("chart"), { type: cfg.type, data: cfg.data, options: cfg.options });
}

// ── Navigazione ──────────────────────────────────────────────────────────────
let timer = null;
function changed() { save(); clearTimeout(timer); timer = setTimeout(evaluate, 150); }

function go(step, push = true) {
  if (push && step !== S.step) S.history.push(S.step);
  S.step = step;
  S.progressMax = Math.max(S.progressMax, STAGE_OF[step]);
  save(); renderStages(); renderQuestion(); renderChart();
  evaluate().then(() => { if (["verdict", "final"].includes(S.step)) renderQuestion(); });
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function requireAnswer() {
  const a = S.answers;
  const need = { km: "km", roads: "roads", parking: "parking", place: "place", years: "years" }[S.step];
  if (S.step === "auto" && !(S.thermal && S.electric)) return "Scegli una termica e un'elettrica.";
  if (need && !(need in a)) return "Rispondi oppure scegli «Non so».";
  if (S.step === "details" && S.currentAdaptive && !(S.currentAdaptive in a)) return "Rispondi oppure scegli «Non so».";
  return null;
}

async function next() {
  const msg = requireAnswer();
  if (msg) { $("error").hidden = false; $("error").textContent = msg; return; }
  $("error").hidden = true;
  const order = ["bet", "auto", "km", "roads", "parking", "place", "years"];
  if (order.includes(S.step) && S.step !== "years") { go(order[order.indexOf(S.step) + 1]); return; }
  if (S.step === "years" || S.step === "details") {
    if (S.step === "details" && S.currentAdaptive) S.adaptiveAsked.push(S.currentAdaptive);
    const r = await evaluate();
    if (!r) return;
    if (r.robust || !r.next_question || S.adaptiveAsked.length >= MAX_ADAPTIVE) {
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
  if (S.step === "details") { S.currentAdaptive = null; S.adaptiveAsked = []; }
  go(prev, false);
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
  restore();
  $("next").addEventListener("click", next);
  $("back").addEventListener("click", back);
  $("restart").addEventListener("click", (e) => {
    e.preventDefault();
    try { sessionStorage.removeItem(SESSION_KEY); } catch (_) { /* */ }
    location.reload();
  });
  renderStages(); renderQuestion(); renderSummary(); renderChart();
  if (S.thermal && S.electric) evaluate().then(() => renderQuestion());
}

document.addEventListener("DOMContentLoaded", () => init().catch((err) => {
  $("error").hidden = false; $("error").textContent = `Impossibile caricare l'intervista: ${err.message}.`;
}));
