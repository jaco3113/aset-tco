/* Termico vs Elettrico – logica della pagina. I calcoli sono sul server (p5/site_model.py). */
"use strict";

const $ = (id) => document.getElementById(id);
const state = { presets: null, territory: null, catalog: null, active: "ice", picked: { ice: null, bev: null },
                result: null, view: "pv", charts: {}, seq: 0 };

const VEHICLE_FIELDS = [
  ["price", "Prezzo d'acquisto (€)", 100],
  ["discount", "Sconto (€)", 100],
  ["incentive_national", "Incentivo nazionale certo (€)", 100],
  ["incentive_regional", "Incentivo regionale certo (€)", 100],
  ["incentive_municipal", "Incentivo comunale certo (€)", 100],
  ["initial_costs", "Immatricolazione e altre spese iniziali (€)", 50],
  ["resale_net", "Ricavo netto auto a fine possesso (€)", 100],
  ["consumption", null, 0.1],
  ["maintenance", "Manutenzione ordinaria (€/anno ai km di riferimento)", 10],
  ["insurance", "Assicurazione (€/anno)", 10],
  ["parking", "Parcheggi e accessi (€/anno)", 10],
  ["other", "Altri costi ricorrenti (€/anno)", 10],
  ["extraordinary", "Intervento straordinario previsto (€)", 50],
  ["extraordinary_year", "Anno di pagamento intervento (1–N)", 1],
];
const LOAN_FIELDS = [
  ["capital", "Capitale finanziato per il veicolo (€)", 500, 0],
  ["rate_pct", "Tasso annuo effettivo del prestito (%)", 0.1, 6],
  ["years", "Durata prestito (anni)", 1, 5],
  ["fees", "Spese del prestito a inizio periodo (€)", 50, 0],
];
const COST_GROUPS = [
  ["Acquisto", "Prezzo d'acquisto e sconto", "Il prezzo pagato all'anno 0, al netto dello sconto ottenuto."],
  ["Acquisto", "Incentivi certi", "Nazionali, regionali e comunali: solo quelli già ammessi, sottratti una volta all'anno 0."],
  ["Acquisto", "Spese iniziali", "Immatricolazione, messa su strada e altre spese pagate all'acquisto."],
  ["Acquisto", "Wallbox", "Apparecchio e installazione meno il contributo, per la quota allocata all'auto; il valore terminale torna alla fine."],
  ["Utilizzo", "Energia e carburante", "Km annui × consumo × prezzo. Per l'elettrica pesa la quota di ricarica a casa e pubblica e il rendimento."],
  ["Utilizzo", "Manutenzione e straordinari", "Manutenzione ordinaria annua e un eventuale intervento previsto in un anno preciso."],
  ["Utilizzo", "Assicurazione", "Premio annuo dello stesso conducente per le due auto."],
  ["Utilizzo", "Bollo", "Un importo per ogni anno, secondo Regione, potenza e normativa: niente regole applicate in automatico."],
  ["Utilizzo", "Parcheggi e altri costi", "Accessi, abbonamenti di ricarica, quote fisse: solo ciò che non è già nelle tariffe."],
  ["Fine possesso", "Rivendita", "Ricavo netto della vendita all'anno N: è l'unico modo in cui entra la svalutazione."],
];

// ── Formattazione ─────────────────────────────────────────────────────────────
const nf = (d) => new Intl.NumberFormat("it-IT", { minimumFractionDigits: d, maximumFractionDigits: d, useGrouping: "always" });
const eur = (v, d = 2) => (v == null ? "—" : nf(d).format(v) + " €");
const km = (v) => nf(0).format(v);
const num = (id) => {
  const v = parseFloat($(id).value);
  return Number.isFinite(v) ? v : 0;
};
function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const d = await res.json();
      msg = typeof d.detail === "string" ? d.detail : "dati non validi: controlla i campi evidenziati";
    } catch (_) { /* non JSON */ }
    throw new Error(msg);
  }
  return res.json();
}

// ── Costruzione del form ─────────────────────────────────────────────────────
function buildVehicleFields() {
  for (const car of ["ice", "bev"]) {
    const box = $(`${car}-fields`);
    for (const [key, label, step] of VEHICLE_FIELDS) {
      const text = label || (car === "ice" ? "Consumo di riferimento (L/100 km)" : "Consumo di riferimento (kWh/100 km)");
      const wrap = document.createElement("label");
      wrap.className = "field";
      wrap.innerHTML = `<span class="label">${text}</span><input type="number" id="${car}_${key}" step="${step}" min="${key === "extraordinary_year" ? 1 : 0}" value="0">`;
      box.appendChild(wrap);
    }
  }
  document.querySelectorAll("#loan-fields .vehicle").forEach((box) => {
    const car = box.dataset.car;
    for (const [key, label, step, def] of LOAN_FIELDS) {
      const wrap = document.createElement("label");
      wrap.className = "field";
      wrap.innerHTML = `<span class="label">${label}</span><input type="number" id="loan_${car}_${key}" step="${step}" min="0" value="${def}">`;
      box.appendChild(wrap);
    }
  });
}

function setLoanEnabled() {
  const on = $("financing_enabled").checked;
  $("loan-fields").classList.toggle("disabled", !on);
  document.querySelectorAll("#loan-fields input").forEach((i) => { i.disabled = !on; });
}

function buildTaxRows() {
  const years = parseInt($("years").value, 10);
  const body = $("tax-rows");
  const old = {};
  body.querySelectorAll("input").forEach((i) => { old[i.id] = i.value; });
  const start = new Date($("analysis_date").value || Date.now()).getFullYear();
  body.innerHTML = "";
  for (let y = 1; y <= years; y++) {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td>Anno ${y} · ${start + y}</td>
      <td><input type="number" id="tax_ice_${y}" min="0" step="1" value="${old[`tax_ice_${y}`] ?? 0}" aria-label="Bollo termico anno ${y}"></td>
      <td><input type="number" id="tax_bev_${y}" min="0" step="1" value="${old[`tax_bev_${y}`] ?? 0}" aria-label="Bollo elettrico anno ${y}"></td>`;
    body.appendChild(tr);
  }
}

function fillSelect(id, entries, selected) {
  $(id).innerHTML = entries.map(([v, l]) => `<option value="${escapeHtml(v)}"${v === selected ? " selected" : ""}>${escapeHtml(l)}</option>`).join("");
}

function updateRanges() {
  const kmv = num("annual_km"), years = num("years"), pub = num("public_share");
  $("annual_km_out").textContent = `${km(kmv)} km all'anno`;
  $("years_out").textContent = `${years} ${years === 1 ? "anno" : "anni"}`;
  $("public_share_out").textContent = `${pub}% pubblica, ${100 - pub}% casa`;
  for (const id of ["annual_km", "years", "public_share"]) {
    const el = $(id);
    const fill = ((el.value - el.min) / (el.max - el.min)) * 100;
    el.style.setProperty("--fill", `${fill}%`);
  }
  const p = state.presets;
  const note = $("resale-note");
  note.hidden = years === 5 || !p;
  note.textContent = "I ricavi di rivendita proposti si riferiscono a 5 anni di possesso (carVertical): aggiornali per la durata scelta.";
}

function applyCarType() {
  const p = state.presets;
  const t = p.car_types[$("car_type").value];
  const s = p.sourced;
  const set = (id, v) => { $(id).value = v; };
  const icePrice = state.picked.ice ? state.picked.ice.price : t.ice.price;
  const bevPrice = state.picked.bev ? state.picked.bev.price : t.bev.price;
  if (!state.picked.ice) { set("ice_price", t.ice.price); set("ice_consumption", t.ice.consumption); }
  set("ice_resale_net", Math.round(icePrice * s.residual_ice_5y.value));
  set("ice_maintenance", s.maintenance_ice.value);
  set("ice_insurance", s.insurance_ice.value);
  if (!state.picked.bev) { set("bev_price", t.bev.price); set("bev_consumption", t.bev.consumption); }
  set("bev_resale_net", Math.round(bevPrice * s.residual_bev_5y.value));
  set("bev_maintenance", s.maintenance_bev.value);
  set("bev_insurance", t.bev.insurance);
}

function applyDefaults() {
  const p = state.presets;
  const t = p.tariffs, u = p.usage;
  $("price_home").value = t.price_home.value;
  $("price_public").value = t.price_public.value;
  $("fuel_price").value = t.fuel_petrol.value;
  $("discount_rate_pct").value = +(t.discount_rate.value * 100).toFixed(2);
  $("maintenance_km_share_pct").value = Math.round(p.maintenance.maintenance_km_share.value * 100);
  $("maintenance_km_ref").value = p.maintenance.maintenance_km_ref.value;
  $("charging_efficiency_pct").value = Math.round(t.charging_efficiency.value * 100);
  $("annual_km").value = u.annual_km.value;
  $("years").value = u.years.value;
  $("public_share").value = Math.round(u.public_share.value * 100);
  $("wb_share_pct").value = 100;
  for (const id of ["wb_cost", "wb_installation", "wb_contribution", "wb_terminal_value"]) $(id).value = 0;
  $("ice_extraordinary_year").value = 1;
  $("bev_extraordinary_year").value = 1;
  $("analysis_date").value = new Date().toISOString().slice(0, 10);
  $("registration_year").value = new Date().getFullYear();
  document.querySelectorAll("[data-source]").forEach((el) => {
    const src = t[el.dataset.source];
    el.textContent = src ? `Fonte: ${src.source}` : "";
  });
  $("fuel_hint").textContent = `Benzina ${nf(3).format(t.fuel_petrol.value)} · gasolio ${nf(2).format(t.fuel_diesel.value)} €/l. Fonte: MIMIT (14/11/2026)`;
  applyCarType();
}

function regionRule() {
  const region = $("region").value;
  const rule = state.territory?.rules?.[region];
  const el = $("region-rule");
  if (!rule) { el.hidden = true; return; }
  el.hidden = false;
  el.textContent = rule.rule === "da compilare"
    ? `Per ${region} la regola del bollo delle elettriche non è ancora stata raccolta: riporta gli importi nel calendario.`
    : `Bollo delle elettriche in ${region}, secondo fonti secondarie: ${rule.rule} (${rule.source}; ${rule.verification}). ` +
      "Non è applicato in automatico: riporta gli importi nel calendario.";
}

// ── Catalogo ────────────────────────────────────────────────────────────────
const SILHOUETTES = {
  citycar: "M14 46 Q16 30 34 28 L52 18 Q60 14 74 16 L92 18 Q104 20 110 34 L118 38 Q124 40 124 46 Z",
  berlina: "M6 46 Q8 34 24 32 L44 20 Q52 16 66 16 L90 18 Q100 20 108 30 L126 34 Q134 36 134 46 Z",
  suv: "M8 46 L8 30 Q10 24 20 24 L36 14 Q42 10 54 10 L98 10 Q108 10 114 20 L126 24 Q132 26 132 36 L132 46 Z",
};
const carName = (v) => `${v.brand} ${v.model} ${v.version}`;

function silhouette(v) {
  const path = SILHOUETTES[String(v.body_type).toLowerCase()] || SILHOUETTES.berlina;
  const color = v.kind === "bev" ? P5Theme.electric : P5Theme.thermal;
  return `<svg viewBox="0 0 140 56" role="img" aria-label="Silhouette ${escapeHtml(v.body_type)}"><path d="${path}" fill="${color}"/>
    <circle cx="38" cy="46" r="8" fill="#0B1220"/><circle cx="104" cy="46" r="8" fill="#0B1220"/>
    <circle cx="38" cy="46" r="3" fill="#9FB0C8"/><circle cx="104" cy="46" r="3" fill="#9FB0C8"/></svg>`;
}

function initCatalog() {
  const c = state.catalog;
  $("catalog-demo").hidden = !c.is_demo;
  const segments = [...new Set(c.vehicles.map((v) => v.segment))].sort();
  fillSelect("f_segment", [["", "Tutti"], ...segments.map((x) => [x, `Segmento ${x}`])], "");
  fillPowertrains();
  document.querySelectorAll(".slot").forEach((b) => b.addEventListener("click", () => setActive(b.dataset.kind)));
  $("suggest").addEventListener("click", suggest);
  $("manual").addEventListener("click", () => unpick(state.active));
  renderCatalog();
}

function fillPowertrains() {
  const pts = [...new Map(state.catalog.vehicles.filter((v) => v.kind === state.active)
    .map((v) => [v.powertrain, v.powertrain_label])).entries()];
  fillSelect("f_powertrain", [["", "Tutte"], ...pts], "");
}

function setActive(kind) {
  state.active = kind;
  document.querySelectorAll(".slot").forEach((b) => {
    const on = b.dataset.kind === kind;
    b.classList.toggle("active", on);
    b.setAttribute("aria-selected", String(on));
  });
  $("suggest-note").hidden = true;
  fillPowertrains();
  renderCatalog();
}

function renderCatalog() {
  const seg = $("f_segment").value, pt = $("f_powertrain").value, price = $("f_price").value;
  const [lo, hi] = price ? price.split("-").map(Number) : [0, Infinity];
  const route = $("route").value;
  const unit = state.active === "ice" ? "l/100 km" : "kWh/100 km";
  const list = state.catalog.vehicles.filter((v) => v.kind === state.active && (!seg || v.segment === seg)
    && (!pt || v.powertrain === pt) && (!price || (v.price != null && v.price >= lo && v.price <= hi)));
  const picked = state.picked[state.active];
  $("car-grid").innerHTML = list.length ? list.map((v) => {
    const isPicked = picked && picked.id === v.id;
    const cons = v.consumption ? `${nf(1).format(v.consumption[route])} ${unit} · percorso ${state.presets.routes[route].label.toLowerCase()}` : "";
    return `<article class="car${isPicked ? " picked" : ""}${v.error ? " blocked" : ""}">
      <div class="car-img">${v.image ? `<img src="${escapeHtml(v.image)}" alt="${escapeHtml(carName(v))}">` : silhouette(v)}</div>
      <h4>${escapeHtml(v.brand)} ${escapeHtml(v.model)}</h4>
      <span class="version">${escapeHtml(v.version)}</span>
      <div class="badges"><span class="badge ${v.kind}">${escapeHtml(v.powertrain_label)}</span><span class="badge">Segmento ${escapeHtml(v.segment)}</span></div>
      <span class="price">${v.price != null ? eur(v.price, 0) : "Prezzo mancante"}</span>
      ${cons ? `<span class="cons">${cons}</span>` : ""}
      ${v.notes.map((n) => `<span class="flag">${escapeHtml(n[0].toUpperCase() + n.slice(1))}</span>`).join("")}
      ${v.error ? `<span class="flag">Dato mancante: ${escapeHtml(v.error)}</span>` : ""}
      ${v.image_credit ? `<span class="cons">Foto: ${escapeHtml(v.image_credit)}</span>` : ""}
      <button type="button" class="btn ${isPicked ? "btn-sage picked-btn" : "btn-outline"}" data-id="${escapeHtml(v.id)}"
        ${v.error ? "disabled" : ""}>${isPicked ? "Scelta" : v.error ? "Non disponibile" : "Scegli"}</button>
    </article>`;
  }).join("") : `<p class="note">Nessuna auto corrisponde ai filtri.</p>`;
  $("car-grid").querySelectorAll("button[data-id]").forEach((b) => b.addEventListener("click", () => {
    pick(state.catalog.vehicles.find((v) => v.id === b.dataset.id));
  }));
}

function setConsumptionLock(kind, locked) {
  const input = $(`${kind}_consumption`);
  input.readOnly = locked;
  let hint = input.parentElement.querySelector(".from-catalog");
  if (locked && !hint) {
    hint = document.createElement("span");
    hint.className = "from-catalog";
    input.parentElement.appendChild(hint);
  }
  if (hint) {
    hint.hidden = !locked;
    hint.textContent = "Dal catalogo per il percorso scelto. Per cambiarlo usa «Inserisci a mano».";
  }
}

function updateSlot(kind) {
  const v = state.picked[kind];
  $(`slot-${kind}-name`).textContent = v ? carName(v) : "Inserita a mano";
  $(`slot-${kind}-meta`).textContent = v ? `${v.powertrain_label} · segmento ${v.segment} · ${eur(v.price, 0)}`
    : "Valori dello scenario di partenza";
}

function refreshPickedConsumption() {
  const route = $("route").value;
  for (const kind of ["ice", "bev"]) {
    const v = state.picked[kind];
    if (v) $(`${kind}_consumption`).value = +v.consumption[route].toFixed(2);
  }
  renderCatalog();
}

function pick(v) {
  if (!v || v.error) return;
  const kind = v.kind;
  state.picked[kind] = v;
  $(`${kind}_price`).value = v.price;
  $(`${kind}_consumption`).value = +v.consumption[$("route").value].toFixed(2);
  setConsumptionLock(kind, true);
  if (kind === "ice") {
    const t = state.presets.tariffs;
    $("fuel_price").value = v.powertrain === "ice_diesel" ? t.fuel_diesel.value : t.fuel_petrol.value;
  }
  const share = state.presets.sourced[kind === "ice" ? "residual_ice_5y" : "residual_bev_5y"].value;
  $(`${kind}_resale_net`).value = Math.round(v.price * share);
  updateSlot(kind);
  renderCatalog();
  schedule();
}

function unpick(kind) {
  state.picked[kind] = null;
  setConsumptionLock(kind, false);
  applyCarType();
  updateSlot(kind);
  renderCatalog();
  schedule();
}

function suggest() {
  const kind = state.active, other = state.picked[kind === "ice" ? "bev" : "ice"];
  const note = $("suggest-note");
  note.hidden = false;
  if (!other) {
    note.textContent = `Scegli prima l'auto ${kind === "ice" ? "elettrica" : "termica"}: suggerisco l'equivalente dell'altra alimentazione.`;
    return;
  }
  const candidates = state.catalog.vehicles.filter((v) => v.kind === kind && !v.error);
  if (!candidates.length) { note.textContent = "Nel catalogo non ci sono auto disponibili di questa alimentazione."; return; }
  const score = (v) => [v.segment !== other.segment, v.body_type !== other.body_type, Math.abs((v.price ?? 1e9) - other.price)];
  candidates.sort((a, b) => { const x = score(a), y = score(b); return x[0] - y[0] || x[1] - y[1] || x[2] - y[2]; });
  pick(candidates[0]);
  note.textContent = `Suggerita: ${carName(candidates[0])} (stesso segmento, poi carrozzeria, poi prezzo più vicino a ${carName(other)}).`;
}

// ── Raccolta dei dati ───────────────────────────────────────────────────────
// I cinque stati del pareggio (C2), con la stessa classificazione del modello dell'intervista.
function breakevenSentence(be) {
  const out = be.root_outside_km != null ? ` Il pareggio cadrebbe a circa ${km(be.root_outside_km)} km/anno, fuori dall'intervallo del grafico.` : "";
  switch (be.status) {
    case "ev_always_cheaper": return "Nessun pareggio: l'elettrico costa meno a ogni percorrenza, perché costa meno sia di costi fissi sia per km.";
    case "ev_never_cheaper": return be.parallel
      ? "Nessun pareggio: le due rette sono parallele e il termico resta sotto a ogni percorrenza."
      : "Nessun pareggio: il termico costa meno a ogni percorrenza, perché costa meno sia di costi fissi sia per km.";
    case "equal": return "Le due auto costano uguale a ogni percorrenza: stessi costi fissi e stesso costo per km.";
    case "ev_cheaper_above": return `L'elettrico conviene sopra il pareggio.${out}`;
    case "ev_cheaper_below": return `L'elettrico conviene sotto il pareggio.${out}`;
    default: return "";
  }
}

function collect() {
  const years = parseInt($("years").value, 10);
  const car = (c) => {
    const out = {};
    for (const [key] of VEHICLE_FIELDS) out[key] = num(`${c}_${key}`);
    out.extraordinary_year = Math.max(1, Math.round(out.extraordinary_year));
    out.road_tax = Array.from({ length: years }, (_, i) => num(`tax_${c}_${i + 1}`));
    out.loan = Object.fromEntries(LOAN_FIELDS.map(([k]) => [k, num(`loan_${c}_${k}`)]));
    out.loan.years = Math.round(out.loan.years);
    out.catalog_id = state.picked[c] ? state.picked[c].id : null;
    return out;
  };
  return {
    years,
    annual_km: num("annual_km"),
    discount_rate_pct: num("discount_rate_pct"),
    maintenance_km_share_pct: num("maintenance_km_share_pct"),
    maintenance_km_ref: num("maintenance_km_ref"),
    public_share_pct: num("public_share"),
    price_home: num("price_home"),
    price_public: num("price_public"),
    fuel_price: num("fuel_price"),
    charging_efficiency_pct: num("charging_efficiency_pct"),
    route: $("route").value,
    season: $("season").value,
    consumption_is_real: $("consumption_is_real").checked,
    bev_measured_at_grid: $("bev_measured_at_grid").checked,
    financing_enabled: $("financing_enabled").checked,
    ice: car("ice"),
    bev: car("bev"),
    wallbox: { cost: num("wb_cost"), installation: num("wb_installation"), contribution: num("wb_contribution"),
               share_pct: num("wb_share_pct"), terminal_value: num("wb_terminal_value") },
  };
}

let timer = null;
function schedule() { clearTimeout(timer); timer = setTimeout(compute, 250); }

async function compute() {
  const seq = ++state.seq;
  const body = collect();
  try {
    const result = await api("/api/compute", body);
    if (seq !== state.seq) return;
    state.result = result;
    state.lastInputs = body;
    $("form-error").hidden = true;
    render();
  } catch (err) {
    if (seq !== state.seq) return;
    $("form-error").hidden = false;
    $("form-error").textContent = `Il confronto non si può calcolare: ${err.message}.`;
  }
}

// ── Risultati ───────────────────────────────────────────────────────────────
function render() {
  const r = state.result, p = state.presets;
  const years = parseInt($("years").value, 10);
  const ice = r.ice, bev = r.bev, be = r.breakeven;
  const typeLabel = p.car_types[$("car_type").value].label;
  const names = ["ice", "bev"].map((k) => state.picked[k] ? carName(state.picked[k]) : null);
  const carsLabel = names.some(Boolean)
    ? `${names[0] || "Termica inserita a mano"} vs ${names[1] || "elettrica inserita a mano"}` : typeLabel;
  $("result-meta").textContent = `${carsLabel} · ${years} anni · ${km(num("annual_km"))} km/anno · tasso ${nf(1).format(num("discount_rate_pct"))}% · analisi ${$("analysis_date").value}`;

  $("kpi-ice").textContent = eur(ice.tco_pv);
  $("kpi-bev").textContent = eur(bev.tco_pv);
  $("kpi-delta").textContent = eur(Math.abs(r.delta_pv));
  $("kpi-delta-sub").textContent = Math.abs(r.delta_pv) < 0.005 ? "Costi equivalenti" : r.delta_pv > 0 ? "A favore del termico" : "A favore dell'elettrico";
  if (be.km != null) {
    $("kpi-breakeven").textContent = `${km(be.km)} km/anno`;
    $("kpi-breakeven-sub").textContent = `Durata fissa: ${years} anni`;
  } else {
    $("kpi-breakeven").textContent = be.root_outside_km != null ? `${km(be.root_outside_km)} km/anno` : "Nessun pareggio";
    $("kpi-breakeven-sub").textContent = be.root_outside_km != null
      ? `Fuori dal grafico, che va da ${km(be.range[0])} a ${km(be.range[1])} km/anno` : breakevenSentence(be);
  }

  const winner = r.delta_pv > 0 ? "termico" : "elettrico";
  $("verdict").innerHTML = Math.abs(r.delta_pv) < 0.005
    ? `Su ${years} anni i due veicoli hanno lo stesso TCO attualizzato.`
    : `Su ${years} anni, il veicolo ${winner} ha un TCO attualizzato inferiore di <strong>${eur(Math.abs(r.delta_pv))}</strong>. ` +
      "Il confronto riguarda i costi monetari: autonomia e accessibilità alla ricarica restano verifiche separate.";

  const incentives = ["ice", "bev"].some((c) => ["incentive_national", "incentive_regional", "incentive_municipal"].some((k) => num(`${c}_${k}`) > 0));
  $("disclaimer").textContent = [
    $("tax_verified").checked ? "Bollo verificato dall'utente per il territorio e le annualità indicate."
      : "Bollo non verificato: gli importi inseriti sono ipotesi e gli zeri non certificano esenzioni.",
    incentives ? "Incentivi inseriti dall'utente come certi." : "Nessun bonus applicato automaticamente.",
    "Tariffe costanti, residui fissati dall'utente; prezzi e consumi per segmento sono dimostrativi.",
  ].join(" ");

  renderItems();
  renderComposition();
  renderBreakeven();

  const c = r.consumption;
  $("consumption-note").textContent =
    `Consumi applicati: ${nf(2).format(c.ice_l_100km)} L/100 km e ${nf(2).format(c.bev_kwh_100km_grid)} kWh/100 km acquistati alla rete. ` +
    `Tariffa elettrica media: ${nf(2).format(c.electricity_tariff)} €/kWh. ` +
    ($("consumption_is_real").checked ? "Consumi dichiarati reali: nessun correttivo applicato."
      : (state.picked.ice || state.picked.bev)
        ? "Per le auto del catalogo il consumo è già quello del percorso scelto: si aggiunge solo il correttivo di stagione."
        : "Percorso e stagione usano i correttivi dimostrativi dichiarati nel metodo.");
  $("financing-note").textContent = $("financing_enabled").checked
    ? "Acquisto con prestito: capitale ricevuto, rate, spese e debito residuo entrano nei flussi. Il tasso di attualizzazione resta il costo opportunità del capitale."
    : "Acquisto senza prestito. Il tasso di attualizzazione rappresenta il costo opportunità del capitale, senza aggiungere interessi fittizi.";
}

function renderItems() {
  const r = state.result, p = state.presets;
  const key = state.view === "pv" ? "items_pv" : "items_nominal";
  $("items-body").innerHTML = p.items.map(({ key: k, label }) => {
    const a = r.ice[key][k], b = r.bev[key][k];
    const zero = Math.abs(a) < 0.005 && Math.abs(b) < 0.005;
    return `<tr class="${zero ? "zero" : ""}"><td>${escapeHtml(label)}</td><td>${eur(a)}</td><td>${eur(b)}</td><td>${eur(b - a)}</td></tr>`;
  }).join("");
  const row = (label, a, b, fmt) => `<tr><td>${label}</td><td>${fmt(a)}</td><td>${fmt(b)}</td><td>${fmt(b - a)}</td></tr>`;
  $("items-foot").innerHTML =
    row("TCO nominale", r.ice.tco_nominal, r.bev.tco_nominal, eur) +
    row("TCO attualizzato", r.ice.tco_pv, r.bev.tco_pv, eur) +
    row("EAC · annualità equivalente", r.ice.eac, r.bev.eac, (v) => `${nf(2).format(v)} €/anno`) +
    row("Costo nominale per km", r.ice.cost_per_km, r.bev.cost_per_km, (v) => `${nf(2).format(v)} €/km`);
}

const GROUP_COLORS = P5Theme.seq;
const CHART_TEXT = P5Theme.text;
const GRID = P5Theme.grid;
const eurTick = (v) => `${nf(0).format(v)} €`;

function upsert(id, config) {
  if (typeof Chart === "undefined") return;
  const old = state.charts[id];
  if (old) old.destroy();
  state.charts[id] = new Chart($(id), config);
}

function renderComposition() {
  const r = state.result, p = state.presets;
  const key = state.view === "pv" ? "groups_pv" : "groups_nominal";
  upsert("chart-composition", {
    type: "bar",
    data: {
      labels: ["Termico", "Elettrico"],
      datasets: p.groups.map((g, i) => ({
        label: g.label, data: [r.ice[key][g.key], r.bev[key][g.key]], backgroundColor: GROUP_COLORS[i],
        borderRadius: 4, borderSkipped: false,
      })),
    },
    options: {
      indexAxis: "y", responsive: true, maintainAspectRatio: false, animation: { duration: 250 },
      scales: {
        x: { stacked: true, ticks: { callback: eurTick, color: CHART_TEXT }, grid: { color: GRID }, title: P5Theme.title("costo nel periodo di possesso (€)") },
        y: { stacked: true, ticks: { color: CHART_TEXT, font: { weight: "600" } }, grid: { display: false } },
      },
      plugins: {
        legend: { position: "bottom", labels: { color: CHART_TEXT, boxWidth: 12, boxHeight: 12 } },
        tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${eur(c.parsed.x)}` } },
      },
    },
  });
}

function renderBreakeven() {
  const r = state.result, be = r.breakeven;
  const years = parseInt($("years").value, 10);
  const datasets = [
    { label: "Termico", data: r.curve.map((p) => ({ x: p.km, y: p.ice })), borderColor: P5Theme.thermal, backgroundColor: P5Theme.thermal, borderWidth: 2.5, pointRadius: 0, showLine: true },
    { label: "Elettrico", data: r.curve.map((p) => ({ x: p.km, y: p.bev })), borderColor: P5Theme.electric, backgroundColor: P5Theme.electric, borderWidth: 2.5, pointRadius: 0, showLine: true },
  ];
  if (be.km != null) {
    const near = r.curve.reduce((a, b) => (Math.abs(b.km - be.km) < Math.abs(a.km - be.km) ? b : a));
    const y = near.ice + (near.bev - near.ice) / 2;
    datasets.push({ label: "Pareggio", data: [{ x: be.km, y }], backgroundColor: P5Theme.accent, borderColor: P5Theme.accent, pointRadius: 6, pointHoverRadius: 8 });
  }
  upsert("chart-breakeven", {
    type: "scatter",
    data: { datasets },
    options: {
      responsive: true, maintainAspectRatio: false, animation: { duration: 250 },
      scales: {
        x: { type: "linear", title: P5Theme.title("chilometri all'anno (km/anno)"),
             ticks: { callback: (v) => `${km(v)} km`, color: CHART_TEXT }, grid: { display: false } },
        y: { ticks: { callback: eurTick, color: CHART_TEXT }, grid: { color: GRID }, title: P5Theme.title("costo nel periodo di possesso (€)") },
      },
      plugins: {
        legend: { position: "bottom", labels: { color: CHART_TEXT, boxWidth: 12, boxHeight: 12 } },
        tooltip: { callbacks: { label: (c) => c.dataset.label === "Pareggio" ? `Pareggio: ${km(c.parsed.x)} km/anno`
          : `${c.dataset.label}: ${eur(c.parsed.y, 0)} a ${km(c.parsed.x)} km/anno` } },
      },
    },
  });
  const range = `Grafico tra ${km(be.range[0])} e ${km(be.range[1])} km/anno.`;
  if (be.km != null) {
    const above = be.status === "ev_cheaper_above";
    $("breakeven-text").textContent = `Pareggio a circa ${km(be.km)} km/anno, pari a ${km(be.total_km)} km complessivi in ${years} anni. ` +
      `Metodo: D* = ΔF / Δc, la stessa formula dell'intervista. ${above ? "Sopra" : "Sotto"} la soglia è favorito l'elettrico; ${above ? "sotto" : "sopra"} la soglia vale il contrario, mantenendo invariati gli altri parametri.`;
  } else {
    $("breakeven-text").textContent = breakevenSentence(be);
  }
  $("breakeven-note").textContent = `${range} La soglia è condizionata al valore residuo inserito: un diverso chilometraggio può richiedere ` +
    "una nuova quotazione dell'usato. Non equivale a un numero di anni necessario a recuperare l'investimento.";
}

// ── Contenuti statici dai dati ───────────────────────────────────────────────
function renderStatic() {
  const p = state.presets;
  $("stat-groups").textContent = COST_GROUPS.length;
  $("stat-cars").textContent = Object.keys(p.car_types).length;
  $("stat-routes").textContent = Object.keys(p.routes).length;
  $("cost-grid").innerHTML = COST_GROUPS.map(([phase, title, text]) =>
    `<article class="cost-card"><span class="phase">${phase}</span><h3>${title}</h3><p>${text}</p></article>`).join("");
  const sources = [
    ...Object.values(p.tariffs).map((t) => t.source),
    ...Object.values(p.sourced).map((t) => t.source),
    p.car_types_source, p.correctives_source,
  ];
  $("sources-list").innerHTML = [...new Set(sources)].map((s) => `<li>${escapeHtml(s)}</li>`).join("");
}

// ── Report ──────────────────────────────────────────────────────────────────
async function sendReport(ev) {
  ev.preventDefault();
  const status = $("report-status");
  const name = $("r_name").value.trim(), email = $("r_email").value.trim();
  status.className = "form-status";
  if (!name || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
    status.className = "form-status error-text";
    status.textContent = "Inserisci il tuo nome e un indirizzo email valido.";
    return;
  }
  const btn = ev.submitter || ev.target.querySelector("button");
  btn.disabled = true;
  try {
    const r = state.result;
    await api("/api/report", {
      name, email, message: $("r_message").value,
      snapshot: {
        inputs: state.lastInputs, scenario: $("car_type").value, region: $("region").value,
        analysis_date: $("analysis_date").value, tax_verified: $("tax_verified").checked,
        sources_note: $("sources_note").value,
        results: r && { ice_tco_pv: r.ice.tco_pv, bev_tco_pv: r.bev.tco_pv, delta_pv: r.delta_pv, breakeven: r.breakeven },
      },
    });
    status.textContent = "Richiesta registrata con la simulazione corrente. Ti risponderemo all'indirizzo indicato.";
    ev.target.reset();
  } catch (err) {
    status.className = "form-status error-text";
    status.textContent = `Invio non riuscito: ${err.message}.`;
  } finally {
    btn.disabled = false;
  }
}

// ── Avvio ───────────────────────────────────────────────────────────────────
async function init() {
  buildVehicleFields();
  const [presets, territory, catalog] = await Promise.all([api("/api/presets"), api("/api/territory"), api("/api/catalog")]);
  state.presets = presets;
  state.territory = territory;
  state.catalog = catalog;
  fillSelect("car_type", Object.entries(presets.car_types).map(([k, v]) => [k, v.label]), "citycar");
  fillSelect("route", Object.entries(presets.routes).map(([k, v]) => [k, v.label]), "misto");
  fillSelect("season", Object.entries(presets.seasons).map(([k, v]) => [k, v.label]), "media");
  fillSelect("region", [["", "Seleziona la Regione"], ...territory.regions.map((r) => [r, r])], "");
  applyDefaults();
  buildTaxRows();
  updateRanges();
  setLoanEnabled();
  renderStatic();
  initCatalog();

  const form = $("calc-form");
  form.addEventListener("input", (ev) => {
    if (["years", "analysis_date"].includes(ev.target.id)) buildTaxRows();
    if (ev.target.type === "range") updateRanges();
    schedule();
  });
  form.addEventListener("change", (ev) => {
    if (ev.target.id === "car_type") applyCarType();
    if (ev.target.id === "route") refreshPickedConsumption();
    if (["f_segment", "f_powertrain", "f_price"].includes(ev.target.id)) { renderCatalog(); return; }
    if (ev.target.id === "financing_enabled") setLoanEnabled();
    if (ev.target.id === "region") regionRule();
    if (ev.target.id === "tax_verified" && state.result) render();
    schedule();
  });
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    await compute();
    $("confronto").scrollIntoView();
  });
  document.querySelectorAll('input[name="view"]').forEach((r) => r.addEventListener("change", () => {
    state.view = r.value;
    if (state.result) { renderItems(); renderComposition(); }
  }));
  $("report-form").addEventListener("submit", sendReport);
  $("menu-toggle").addEventListener("click", () => {
    const nav = $("main-nav");
    const open = nav.classList.toggle("open");
    $("menu-toggle").setAttribute("aria-expanded", String(open));
  });
  $("main-nav").addEventListener("click", (ev) => {
    if (ev.target.tagName === "A") { $("main-nav").classList.remove("open"); $("menu-toggle").setAttribute("aria-expanded", "false"); }
  });
  compute();
}

document.addEventListener("DOMContentLoaded", () => {
  init().catch((err) => {
    $("form-error").hidden = false;
    $("form-error").textContent = `Impossibile caricare i dati iniziali: ${err.message}.`;
  });
});
