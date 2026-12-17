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

  function costsText(k) {
    const p = k.guess.thermal - k.guess.electric, m = k.model.thermal - k.model.electric;
    const model = m >= 0 ? `con i tuoi km è di circa ${eur(m)} l'anno` : `con i tuoi km l'elettrica spende circa ${eur(-m)} l'anno in più di energia`;
    if (k.state === "entro") return `La tua stima è vicina al calcolo: avevi immaginato un risparmio di circa ${eur(p)} l'anno, ${model}.`;
    return `Avevi immaginato un risparmio sull'energia di circa ${eur(p)} l'anno; ${model}.`;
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

  // ── Fase 4: quattro passi per modulo (gancio, il tuo numero contro il dato, perché capita, una cosa da fare) ──
  // Le animazioni partono quando il passo entra nello schermo; con il movimento ridotto si vedono gli stati finali.
  const SOURCES = {
    range: "Capita a molti: chi non ha mai guidato un'elettrica tende a sottostimare quanti dei propri viaggi l'autonomia copre (Herberz e colleghi, 2022). E chi la guida di solito tiene un margine: usa circa l'80% della batteria prima di ricaricare (Franke e Krems, 2013), lo stesso margine usato qui se non hai risposto alla domanda sulla batteria.",
    costs: "Capita a molti: poche famiglie tengono il conto di quanto spendono di carburante in un anno, e quasi nessuna lo confronta tra auto diverse (Turrentine e Kurani, 2007).",
  };
  const ACTIONS = {
    range: "Una prova semplice: segna i tuoi viaggi per una settimana, con i km di ognuno. Poi rifai il conto.",
    costs: "Una prova semplice: guarda l'ultima bolletta della luce o l'ultimo scontrino del pieno, e moltiplica per un anno.",
  };
  const step = (cls, html) => `<div class="bias-step ${cls}">${html}</div>`;

  function dotRow(label, n, cls, start, gap) {
    const dots = Array.from({ length: 10 }, (_, i) => `<i class="${i < n ? "in" : ""}" style="--d:${(start + i * gap).toFixed(2)}s"></i>`).join("");
    return `<div class="dot-row"><span class="dot-lbl">${label}</span><div class="trip-dots ${cls}" role="img" aria-label="${label}: ${n} su 10">${dots}</div></div>`;
  }

  function rangeModule(rep, saved) {
    const r = rep.range, name = esc(rep.names.electric);
    const g = r.guess, gap = 0.16, t0 = 0.4;
    const t1 = t0 + g * gap + 0.7;                          // la riga del calcolo parte dopo quella della stima
    const tEnd = t1 + r.covered_of_10 * gap + 0.3;
    const c = r.covered_of_10 === 10 && r.coverage < 1 ? "quasi 10" : r.covered_of_10 === 0 && r.coverage > 0 ? "meno di 1" : r.covered_of_10;
    const calm = r.state !== "sovrastima";                   // tranquillo quando la copertura non è sotto la stima
    const said = r.state === "entro" ? `la tua stima è vicina al calcolo: sono ${c} su 10.`
      : r.state === "sovrastima" ? `sono ${c} su 10. I viaggi più lunghi chiedono una sosta per ricaricare.`
        : `i tuoi viaggi che la ${name} fa senza fermarsi sono ${c} su 10.`;
    let longest = "";
    if (r.longest) {
      longest = r.longest.covered
        ? `<p class="bias-line">Anche il tuo viaggio più lungo, ${nf.format(r.longest.km)} km, si fa senza fermarsi.</p>`
        : `<p class="bias-line">Il tuo viaggio più lungo, ${nf.format(r.longest.km)} km: succede ${nf.format(r.longest.times)} ${r.longest.times === 1 ? "volta" : "volte"} l'anno e lì serve una sosta.</p>`;
    }
    const fill = Math.max(0, Math.min(1, r.coverage));
    const battery = `<svg class="battery" viewBox="0 0 40 72" aria-hidden="true"><rect x="14" y="1" width="12" height="6" rx="2" class="bat-cap"/>
      <rect x="2" y="6" width="36" height="64" rx="6" class="bat-body"/>
      <rect x="6" y="${(10 + 56 * (1 - fill)).toFixed(1)}" width="28" height="${(56 * fill).toFixed(1)}" rx="3" class="bat-fill" style="--d:${t1.toFixed(2)}s"/></svg>`;
    const steps = [
      step("hook", `<div class="bias-volta-row"><img class="bias-volta" src="/images/volta/volta_pensa.png" alt="Volta" width="533" height="703">
        <p class="bias-say">Quanti dei tuoi viaggi li fa davvero la ${name}?</p></div>`),
      step("play", `<div class="bias-volta-row"><div class="volta-swap" style="--d:${tEnd.toFixed(2)}s">
          <img class="bias-volta a" src="/images/volta/volta_incerto.png" alt="" width="533" height="703">
          <img class="bias-volta b" src="/images/volta/volta_${calm ? "sicuro" : "pensa"}.png" alt="Volta" width="533" height="703"></div>${battery}
        <div class="dots-box">${dotRow("La tua stima", g, "guess", t0, gap)}${dotRow("Calcolato", r.covered_of_10, "calc", t1, gap)}</div></div>
        <p class="bias-say">Avevi detto ${g} su 10: ${said}</p>${longest}
        <ul class="trip-list">${r.trips.map((t) => `<li class="${t.covered ? "in" : ""}"><span>${nf.format(t.km)} km</span>
          <span>${nf.format(t.times)} tratte l'anno</span><span>${t.covered ? "senza fermarsi" : "serve una sosta"}</span></li>`).join("")}</ul>
        <p class="note">Contati i viaggi della tua settimana tipo e il viaggio più lungo. Una tratta è un pezzo fatto senza ricaricare: un viaggio lungo di andata e ritorno conta due tratte. Autonomia utile: ${nf.format(r.usable_km)} km
          (${nf.format(r.range_km)} km usati fino al ${Math.round(r.usable_share * 100)}% della batteria).</p>`),
    ];
    if (r.state !== "entro") {                               // stima vicina: lo si dice in una riga e non si insiste
      steps.push(step("why", `<p class="bias-why">${r.state === "sottostima" ? SOURCES.range
        : "Qui la tua stima era più alta del calcolo: succede quando i viaggi lunghi pesano più di quanto sembra."}</p>`));
      steps.push(step("act", `<p class="bias-act">${ACTIONS.range}</p>`));
    }
    return `<p class="card-eyebrow">Autonomia</p>${steps.join("")}`;
  }

  function columns(rep) {
    const k = rep.costs, rg = k.model_range || {};
    const cars = [["thermal", `Termica`], ["electric", `Elettrica`]];
    const top = Math.max(...cars.flatMap(([c]) => [k.guess[c], k.model[c], (rg[c] || {}).max || 0])) * 1.12 || 1;
    const H = 170, y = (v) => 12 + H * (1 - v / top);
    const cols = cars.map(([c, label], i) => {
      const x = 40 + i * 150, m = k.model[c], gv = k.guess[c], r = rg[c];
      const whisker = r ? `<g class="whisker"><line x1="${x + 40}" x2="${x + 40}" y1="${y(r.max)}" y2="${y(r.min)}"/>
        <line x1="${x + 30}" x2="${x + 50}" y1="${y(r.max)}" y2="${y(r.max)}"/><line x1="${x + 30}" x2="${x + 50}" y1="${y(r.min)}" y2="${y(r.min)}"/></g>` : "";
      return `<rect class="col ${c}" x="${x + 16}" y="${y(m)}" width="48" height="${(12 + H - y(m)).toFixed(1)}" rx="5"/>${whisker}
        <g class="guess-line"><line x1="${x}" x2="${x + 80}" y1="${y(gv)}" y2="${y(gv)}"/><text x="${x + 84}" y="${y(gv) + 4}">tua stima</text></g>
        <text class="col-lbl" x="${x + 40}" y="${12 + H + 22}" text-anchor="middle">${label}</text>`;
    }).join("");
    return `<svg class="cost-cols" viewBox="0 0 340 214" role="img" aria-label="Spesa di energia in un anno: la tua stima e il calcolo con il suo intervallo">
      <line class="base" x1="24" x2="320" y1="${12 + H}" y2="${12 + H}"/>${cols}</svg>`;
  }

  function costsModule(rep) {
    const k = rep.costs, rg = k.model_range || {};
    const row = (c, label) => {
      const r = rg[c];
      return `<li><span>${label} · ${esc(rep.names[c])}</span><span>stima ${eur(k.guess[c + "_band"].min)} – ${eur(k.guess[c + "_band"].max)}</span>
        <span>calcolato ${eur(k.model[c])}${r && r.max - r.min >= 10 ? ` (da ${eur(r.min)} a ${eur(r.max)})` : ""}</span></li>`;
    };
    const steps = [
      step("hook", `<div class="bias-volta-row"><img class="bias-volta" src="/images/volta/volta_pensa.png" alt="Volta" width="533" height="703">
        <p class="bias-say">Quanto ti costa davvero l'energia in un anno?</p></div>`),
      step("play", `${columns(rep)}<p class="bias-say">${costsText(k)}</p><ul class="cost-list">${row("thermal", "Termica")}${row("electric", "Elettrica")}</ul>
        <p class="note">La linea tratteggiata è la tua stima; la colonna è il calcolo con i tuoi km, la barretta l'intervallo sugli stessi scenari della confidenza.</p>`),
    ];
    if (k.state !== "entro") {
      steps.push(step("why", `<p class="bias-why">${SOURCES.costs}</p>`));
      steps.push(step("act", `<p class="bias-act">${ACTIONS.costs}</p>`));
    }
    return `<p class="card-eyebrow">Energia in un anno</p>${steps.join("")}`;
  }

  function revealSteps(root) {
    const els = root.querySelectorAll(".bias-step");
    const reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced || !("IntersectionObserver" in window)) { els.forEach((e) => e.classList.add("shown")); return; }
    const io = new IntersectionObserver((entries) => entries.forEach((en) => {
      if (en.isIntersecting) { en.target.classList.add("shown"); io.unobserve(en.target); }
    }), { threshold: 0.25 });
    els.forEach((e) => io.observe(e));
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

    if (rep.range) { $("bias-range").hidden = false; $("bias-range").innerHTML = rangeModule(rep, saved); }
    if (rep.costs) { $("bias-costs").hidden = false; $("bias-costs").innerHTML = costsModule(rep); }
    revealSteps(section);
    if (rep.profile && PROFILE_TEXT[rep.profile]) {
      $("bias-profile").hidden = false;
      $("bias-profile").textContent = PROFILE_TEXT[rep.profile];
    }
    renderSecond($("bias-second"), rep, setup, saved);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
