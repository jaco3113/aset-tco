// Domande a coppie, esperimenti e contributo con consenso (richiesta del 13/12, §3–§4).
// Usa le funzioni di interview.js ($, S, api, eur, esc, nf, km, save, payload). Niente si salva senza consenso.
"use strict";

const TOKEN_KEY = "p5_contrib_token";
const SENT_KEY = "p5_contrib_sent";   // l'ultimo contributo inviato con il consenso, solo in questa sessione
function readToken() { try { return localStorage.getItem(TOKEN_KEY); } catch (_) { return null; } }
function writeToken(t) { try { if (t) localStorage.setItem(TOKEN_KEY, t); else localStorage.removeItem(TOKEN_KEY); } catch (_) { /* */ } }
function newToken() {
  if (crypto.randomUUID) return crypto.randomUUID().replace(/-/g, "") + crypto.randomUUID().replace(/-/g, "");
  const a = new Uint8Array(32); crypto.getRandomValues(a); return Array.from(a, (b) => b.toString(16).padStart(2, "0")).join("");
}

// Coppia episodio → stima per i km (§3.2bis A)
function episodeText(derived) {
  return `Ti risulta circa ${km(derived)} km all'anno. Ti sembra giusto? Se no, correggi con il cursore.`;
}

// Ancoraggio (§3.2, punto 2): dove parte il cursore dei km, prima che l'utente lo tocchi. Non è una risposta.
function anchorKm() {
  const arm = S.arms && S.arms.anchoring;
  const bands = Object.values(S.setup.km_bands);
  const vals = bands.map((b) => b[0] ?? b.adt_km).filter((v) => typeof v === "number");
  if (arm === "low" && vals.length) return Math.min(...vals);
  if (arm === "high" && vals.length) return Math.max(...vals);
  return null;
}

// Formulazione (§3.2, punto 3): lo stesso risultato in €/mese, €/anno o kg di CO₂
async function renderFraming() {
  const el = $("framing");
  const r = S.result;
  if (!el || !r) return;
  const s = r.summary;
  const arm = S.arms && S.arms.framing;
  const who = s.winner === "electric" ? "l'elettrica" : "la termica";
  if (arm === "month") {
    el.textContent = `In altre parole: con ${who} spendi circa ${eur(Math.abs(s.delta) / 12)} al mese in meno.`;
  } else if (arm === "co2") {
    let m = S.impact;
    if (!m) { try { m = await api("/api/interview/impact", payload()); S.impact = m; } catch (_) { el.textContent = ""; return; } }
    const d = m.co2.difference_kg;
    const less = d < 0 ? "l'elettrica" : "la termica";
    el.textContent = `In altre parole: ${less} emette circa ${nf(0).format(Math.round(Math.abs(d) / 10) * 10)} kg di CO₂ in meno ogni anno.`;
  } else {
    el.textContent = `In altre parole: con ${who} spendi circa ${eur(Math.abs(s.delta))} l'anno in meno.`;
  }
}

// Contributo facoltativo dopo il verdetto (§4) e blocco di domande per l'analisi (§3.2bis C)
const OPTIONAL_QUESTIONS = [
  ["office_days", "Quanti giorni a settimana vai in sede (lavoro o studio)?", [[0, "0"], [1, "1"], [2, "2"], [3, "3"], [4, "4"], [5, "5"], [6, "6 o più"]]],
  ["trip_planning", "Prima di un viaggio lungo pianifichi le soste o decidi strada facendo?", [["pianifico", "Pianifico"], ["strada_facendo", "Strada facendo"], ["non_so", "Non so"]]],
  ["weighs_more", "Cosa ti pesa di più?", [["iniziale", "La spesa iniziale"], ["mensile", "La spesa mensile"], ["uguale", "Uguale"]]],
  ["refuel_habit", "Di solito fai il pieno quando la spia è accesa o prima?", [["spia", "Con la spia accesa"], ["prima", "Prima"], ["non_so", "Non so"]]],
];

async function renderContrib(box) {
  if (!box) return;
  let cfg;
  try { cfg = await api("/api/contrib/setup"); } catch (_) { return; }
  const token = readToken();
  if (!cfg.active) { box.innerHTML = ""; return; }
  const c = cfg.consent;
  box.innerHTML = `<div class="contrib">
      <h2>${esc(c.title)}</h2>
      <p class="help">${esc(c.lead)}</p>
      <ul class="contrib-points">${c.points.map((p) => `<li>${esc(p)}</li>`).join("")}</ul>
      <div class="contrib-questions">${Object.entries(cfg.demographics || {}).map(([name, q]) => `
        <div class="contrib-q"><p>${esc(q.label)} <span class="help">(facoltativo)</span></p>
          <div class="choices choices-small" role="group">${q.options.map(([v, l]) =>
            `<button type="button" class="choice" data-demo="${name}" data-v="${esc(v)}" aria-pressed="${(S.demo || {})[name] === v}">${esc(l)}</button>`).join("")}</div></div>`).join("")}${OPTIONAL_QUESTIONS.map(([name, label, opts]) => `
        <div class="contrib-q"><p>${esc(label)} <span class="help">(facoltativo)</span></p>
          <div class="choices choices-small" role="group">${opts.map(([v, l]) =>
            `<button type="button" class="choice" data-opt="${name}" data-v="${esc(JSON.stringify(v))}" aria-pressed="${JSON.stringify(S.extra[name]) === JSON.stringify(v)}">${esc(l)}</button>`).join("")}</div></div>`).join("")}
        <div class="contrib-q"><label for="opt-payback">Se un'auto costasse di più ma ti facesse risparmiare ogni mese, dopo quanti anni dovrebbe ripagarsi perché ti convenga? <span class="help">(facoltativo)</span></label>
          <div class="episode-row"><input type="number" id="opt-payback" min="0" max="30" step="1" value="${S.extra.payback_years ?? ""}"> <span>anni</span></div></div>
      </div>
      <label class="contrib-consent"><input type="checkbox" id="contrib-ok"> ${esc(c.checkbox)}</label>
      <div class="row-buttons">
        <button type="button" class="btn btn-sage" id="contrib-send" disabled>Invia in forma anonima</button>
        <button type="button" class="btn btn-outline" id="contrib-delete" ${token ? "" : "hidden"}>Cancella le mie risposte</button>
      </div>
      <p class="help contrib-retention">${esc(c.retention)}</p>
      <p class="note" id="contrib-msg" aria-live="polite"></p>
    </div>`;
  box.querySelectorAll("[data-opt]").forEach((b) => b.addEventListener("click", () => {
    S.extra[b.dataset.opt] = JSON.parse(b.dataset.v);
    box.querySelectorAll(`[data-opt="${b.dataset.opt}"]`).forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    save();
  }));
  box.querySelectorAll("[data-demo]").forEach((b) => b.addEventListener("click", () => {
    S.demo = { ...(S.demo || {}), [b.dataset.demo]: b.dataset.v };
    box.querySelectorAll(`[data-demo="${b.dataset.demo}"]`).forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    save();
  }));
  $("opt-payback").addEventListener("change", (e) => { const v = Number(e.target.value);
    S.extra.payback_years = e.target.value !== "" && v >= 0 ? v : undefined; save(); });
  $("contrib-ok").addEventListener("change", (e) => { $("contrib-send").disabled = !e.target.checked; });
  $("contrib-send").addEventListener("click", async () => {
    if (!$("contrib-ok").checked) return;
    const t = readToken() || newToken();
    try {
      const body = { token: t, consent: true, interview: payload(), arms: S.arms || {},
        episodes: S.episodes || {}, extra: S.extra || {}, duration_s: S.started ? Math.round((Date.now() - S.started) / 1000) : null,
        bias: { ...(S.bias || {}), tyre_self_efficacy: S.tyre_self_efficacy }, demo: S.demo || {} };
      const res = await api("/api/contrib", body);
      // con il consenso dato, la pagina del calcolo può aggiornare le stesse risposte dopo la seconda stima
      try { const { token: _t, ...rest } = body; sessionStorage.setItem(SENT_KEY, JSON.stringify(rest)); } catch (_) { /* */ }
      writeToken(t);
      $("contrib-delete").hidden = false;
      const until = new Date(res.expires).toLocaleDateString("it-IT");
      $("contrib-msg").textContent = `Grazie! Le tue risposte restano fino al ${until}. Puoi cancellarle quando vuoi da questo browser.`;
      showOthers();
    } catch (err) { $("contrib-msg").textContent = `Non sono riuscito a salvare: ${err.message}.`; }
  });
  $("contrib-delete").addEventListener("click", async () => {
    const t = readToken();
    if (!t) return;
    try {
      await api("/api/contrib/delete", { token: t });
      writeToken(null);
      try { sessionStorage.removeItem(SENT_KEY); } catch (_) { /* */ }
      $("contrib-delete").hidden = true;
      $("contrib-msg").textContent = "Fatto: le tue risposte sono state cancellate.";
    } catch (err) { $("contrib-msg").textContent = `Non sono riuscito a cancellare: ${err.message}.`; }
  });
}

async function showOthers() {
  let st;
  try { st = await fetch("/api/contrib/stats").then((r) => r.json()); } catch (_) { return; }
  const msg = $("contrib-msg");
  if (!st.active || !st.bet_km) {
    msg.textContent += " Quando avremo le risposte di almeno 5 persone ti mostreremo come hanno scommesso gli altri.";
    return;
  }
  const mine = S.bet && S.bet.km != null ? ` Tu avevi detto ${km(S.bet.km)} km.` : "";
  msg.textContent += ` Tra le ${st.bet_km.n} persone che hanno risposto, contando anche te, la scommessa mediana sul pareggio è ${km(st.bet_km.median)} km l'anno.${mine}`;
}
