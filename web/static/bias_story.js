// File del 16/12, fase 4: dopo il racconto del calcolo, i due moduli sulle stime (autonomia e costi) e la seconda stima.
// Le risposte vengono dalla memoria di sessione dell'intervista; il server le usa solo per il calcolo dei divari
// (POST /api/interview/bias) e non le salva. Il verdetto non le vede mai.
(function () {
  "use strict";
  const KEY = "p5_interview";
  const $ = (id) => document.getElementById(id);
  // separatore delle migliaia anche a 4 cifre (Intl in italiano scrive «1000»)
  const nf = { format: (v) => String(Math.round(v)).replace(/\B(?=(\d{3})+(?!\d))/g, ".") };
  const eur = (v) => `${nf.format(Math.round(v / 10) * 10)} €`;
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function load() { try { return JSON.parse(sessionStorage.getItem(KEY) || "null"); } catch (_) { return null; } }
  function store(d) { try { sessionStorage.setItem(KEY, JSON.stringify(d)); } catch (_) { /* resta solo nella pagina */ } }

  // Frasi neutre: dicono cosa tende a succedere, non com'è la persona (regola 4 del 16/12).
  const PROFILE_TEXT = {
    freno_doppio: "Capita spesso: senza averla mai guidata, si stimano meno viaggi e meno risparmio di quelli che l'elettrica dà davvero. I numeri sono qui sopra.",
    freno_autonomia: "Capita spesso di stimare meno viaggi di quelli che un'elettrica fa senza fermarsi. I tuoi viaggi sono qui sopra.",
    freno_costi: "Capita spesso di stimare un risparmio sull'energia più piccolo di quello calcolato. I due conti sono qui sopra.",
    stime_realistiche: "Le tue stime erano vicine ai numeri calcolati.",
  };

  function rangeText(r, name) {
    const g = r.guess;
    // arrotondando a 10 viaggi non si dice «10 su 10» se qualche viaggio chiede una sosta, né «0» se qualcuno passa
    const c = r.covered_of_10 === 10 && r.coverage < 1 ? "quasi 10" : r.covered_of_10 === 0 && r.coverage > 0 ? "meno di 1" : r.covered_of_10;
    if (r.state === "entro") return `Avevi detto ${g} su 10: ci sei andato vicino, sono ${c} su 10.`;
    if (r.state === "sovrastima") return `Avevi detto ${g} su 10: sono ${c} su 10. I viaggi più lunghi chiedono una sosta per ricaricare.`;
    return `Avevi detto ${g} su 10: i tuoi viaggi che la ${esc(name)} fa senza fermarsi sono ${c} su 10.`;
  }

  function costsText(k) {
    const p = k.guess.thermal - k.guess.electric, m = k.model.thermal - k.model.electric;
    const model = m >= 0 ? `con i tuoi km è di circa ${eur(m)} l'anno` : `con i tuoi km l'elettrica spende circa ${eur(-m)} l'anno in più di energia`;
    if (k.state === "entro") return `Ci sei andato vicino: avevi immaginato un risparmio di circa ${eur(p)} l'anno, ${model}.`;
    return `Avevi immaginato un risparmio sull'energia di circa ${eur(p)} l'anno; ${model}.`;
  }

  function bar(label, guess, band, model, max) {
    const w = (v) => `${Math.max(2, (v / max) * 100)}%`;
    return `<div class="bias-bar-group"><p class="bias-bar-title">${label}</p>
      <div class="bias-bar"><span class="bias-bar-lbl">La tua stima</span><span class="bias-bar-track"><i class="guess" style="width:${w(guess)}"></i></span>
        <span class="bias-bar-val">${eur(band.min)} – ${eur(band.max)}</span></div>
      <div class="bias-bar"><span class="bias-bar-lbl">Calcolato</span><span class="bias-bar-track"><i class="model" style="width:${w(model)}"></i></span>
        <span class="bias-bar-val">${eur(model)}</span></div></div>`;
  }

  function choicesHtml(name, options) {
    return `<div class="choices" role="group">${options.map(([v, l]) =>
      `<button type="button" class="choice" data-name="${name}" data-value="${v}" aria-pressed="false">${esc(l)}</button>`).join("")}</div>`;
  }
  function bandLabels(bands) {
    return bands.map((b, i) => [i, i === 0 ? `fino a ${eur(b.max)}` : i === bands.length - 1 ? `oltre ${eur(b.min)}` : `${eur(b.min)} – ${eur(b.max)}`]);
  }

  function renderSecond(box, rep, setup, saved) {
    const qs = [];
    if (rep.range) qs.push(`<h3>Su 10 dei tuoi viaggi, quanti farebbe un'auto con ${nf.format(rep.range.range_km)} km di autonomia senza fermarsi?</h3>
      ${choicesHtml("range_guess", Array.from({ length: 11 }, (_, i) => [i, String(i)]))}`);
    if (rep.costs) qs.push(`<h3>Quanto spendi di carburante in un anno?</h3>${choicesHtml("bill_thermal", bandLabels(setup.bias.fuel_bill))}
      <h3>E quanto spenderesti con l'elettrica?</h3>${choicesHtml("bill_electric", bandLabels(setup.bias.power_bill))}`);
    box.innerHTML = `<p class="eyebrow">E adesso?</p><h2>Riproviamo, senza guardare sopra.</h2>
      <p class="section-lead">Stesse domande dell'inizio. Ci serve per capire se i numeri cambiano l'idea, non per darti un voto.</p>
      ${qs.join("")}<p class="note" id="second-done" hidden>Fatto: le due stime restano solo in questa pagina.</p>`;
    const post = { ...((saved.bias || {}).post || {}) };
    box.querySelectorAll(".choice").forEach((b) => b.addEventListener("click", () => {
      box.querySelectorAll(`.choice[data-name="${b.dataset.name}"]`).forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
      post[b.dataset.name] = Number(b.dataset.value);
      const d = load() || saved;
      const pre = { range_guess: d.bias.range_guess, bill_thermal: d.bias.bill_thermal, bill_electric: d.bias.bill_electric };
      d.bias = { ...d.bias, pre, post };   // pre e post per misurare quanto cambia la stima
      store(d);
      const need = [rep.range && "range_guess", rep.costs && "bill_thermal", rep.costs && "bill_electric"].filter(Boolean);
      const done = need.every((k) => k in post);
      $("second-done").hidden = !done;
      if (done) resend(d.bias);
    }));
  }

  // Fase 5: se la persona ha già dato il consenso in questa sessione, la seconda stima aggiorna le stesse risposte.
  // Senza consenso (nessun contributo inviato) non parte nessuna richiesta.
  async function resend(bias) {
    let sent, token;
    try { sent = JSON.parse(sessionStorage.getItem("p5_contrib_sent") || "null"); token = localStorage.getItem("p5_contrib_token"); }
    catch (_) { return; }
    if (!sent || !token || sent.consent !== true) return;
    const body = { ...sent, token, bias: { ...sent.bias, ...bias } };
    try {
      const r = await fetch("/api/contrib", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      if (r.ok) {
        sessionStorage.setItem("p5_contrib_sent", JSON.stringify({ ...sent, bias: body.bias }));
        $("second-done").textContent = "Fatto: abbiamo aggiornato le tue risposte anonime con la seconda stima.";
      }
    } catch (_) { /* resta come prima */ }
  }

  async function init() {
    const saved = load();
    const section = $("bias-section");
    if (!section || !saved || !saved.thermal || !saved.electric || !saved.bias) return;
    let rep, setup;
    try {
      const [r1, r2] = await Promise.all([
        fetch("/api/interview/bias", { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ thermal_id: saved.thermal, electric_id: saved.electric, answers: saved.answers || {}, bias: saved.bias }) }),
        fetch("/api/interview/setup")]);
      if (!r1.ok || !r2.ok) return;
      rep = await r1.json(); setup = await r2.json();
    } catch (_) { return; }
    if (!rep.range && !rep.costs) return;   // il profilo non prevede moduli: non si mostra nulla
    section.hidden = false;

    if (rep.range) {
      const r = rep.range;
      const dots = Array.from({ length: 10 }, (_, i) => `<i class="${i < r.covered_of_10 ? "in" : ""}" style="--d:${i * 0.18}s"></i>`).join("");
      $("bias-range").hidden = false;
      $("bias-range").innerHTML = `<p class="card-eyebrow">Autonomia</p>
        <div class="bias-volta-row"><img class="bias-volta" src="/images/volta/volta_${r.state === "sottostima" ? "sorpreso" : "sicuro"}.png" alt="Volta" width="533" height="703">
          <div><p class="bias-say">${rangeText(r, rep.names.electric)}</p>
          <div class="trip-dots" aria-label="${r.covered_of_10} viaggi su 10 senza ricaricare">${dots}</div></div></div>
        <ul class="trip-list">${r.trips.map((t) => `<li class="${t.covered ? "in" : ""}"><span>${nf.format(t.km)} km</span>
          <span>${nf.format(t.times)} volte l'anno</span><span>${t.covered ? "senza fermarsi" : "serve una sosta"}</span></li>`).join("")}</ul>
        <p class="note">Contati i viaggi della tua settimana tipo e il viaggio più lungo. Autonomia utile: ${nf.format(r.usable_km)} km
          (${nf.format(r.range_km)} km usati fino al ${Math.round(r.usable_share * 100)}% della batteria).</p>`;
    }
    if (rep.costs) {
      const k = rep.costs;
      const max = Math.max(k.guess.thermal_band.max, k.guess.electric_band.max, k.model.thermal, k.model.electric);
      $("bias-costs").hidden = false;
      $("bias-costs").innerHTML = `<p class="card-eyebrow">Energia in un anno</p>
        <p class="bias-say">${costsText(k)}</p>
        ${bar(`Termica · ${esc(rep.names.thermal)}`, k.guess.thermal, k.guess.thermal_band, k.model.thermal, max)}
        ${bar(`Elettrica · ${esc(rep.names.electric)}`, k.guess.electric, k.guess.electric_band, k.model.electric, max)}`;
    }
    if (rep.profile && PROFILE_TEXT[rep.profile]) {
      $("bias-profile").hidden = false;
      $("bias-profile").textContent = PROFILE_TEXT[rep.profile];
    }
    renderSecond($("bias-second"), rep, setup, saved);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
