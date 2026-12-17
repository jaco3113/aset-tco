// File del 16/12, fase 5: vista aggregata di dimostrazione. Legge solo /api/contrib/pilot-view (conteggi e medie).
// Numeri interi («12 su 20»), medie arrotondate: niente falsa precisione.
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const nf = (v) => String(Math.round(v)).replace(/\B(?=(\d{3})+(?!\d))/g, ".");

  // Le stime, non le persone (regola 4 del 16/12): mai etichette su chi risponde.
  const PROFILES = [
    ["freno_doppio", "Meno viaggi e meno risparmio del calcolo", "#F59E0B"],
    ["freno_autonomia", "Meno viaggi del calcolo", "#60A5FA"],
    ["freno_costi", "Meno risparmio del calcolo", "#A78BFA"],
    ["stime_realistiche", "Stime vicine al calcolo", "#34D399"],
    ["None", "Profilo non calcolato (risposta mancante o stima sopra il calcolo)", "#475569"],
  ];
  const TYRE = { solo: "Da solo in 10 minuti", youtube: "Con YouTube e un po' di fortuna", aiuto: "Chiamo qualcuno" };

  function dots(n, tot, color) {
    if (tot > 60) return "";
    return `<div class="dots" aria-hidden="true">${Array.from({ length: tot }, (_, i) => `<i class="${i < n ? "on" : ""}" style="--c:${color}"></i>`).join("")}</div>`;
  }
  // viaggi su 10, interi; euro arrotondati a 50
  function rangeText(g) {
    if (g == null) return null;
    const v = Math.round(Math.abs(g) * 10);
    if (v === 0) return "circa gli stessi viaggi su 10 del calcolo";
    return `${v} ${v === 1 ? "viaggio" : "viaggi"} su 10 ${g < 0 ? "in meno" : "in più"} del calcolo`;
  }
  function savingText(g) {
    if (g == null) return null;
    const v = Math.round(Math.abs(g) / 50) * 50;
    if (v === 0) return "circa lo stesso risparmio del calcolo";
    return `un risparmio di ${nf(v)} € l'anno ${g < 0 ? "più basso" : "più alto"} del calcolo`;
  }
  function stack(g) {
    return `<div class="stack" role="img" aria-label="${PROFILES.map(([k, l]) => `${l}: ${g.profili[k]}`).join("; ")}">${PROFILES.map(([k, , c]) =>
      g.profili[k] ? `<i style="width:${(g.profili[k] / g.persone) * 100}%;background:${c}"></i>` : "").join("")}</div>`;
  }
  function table(groups, label) {
    if (!groups.length) return `<p class="none">Nessun gruppo con almeno 5 persone.</p>`;
    return `<div class="table-wrap"><table><thead><tr><th>Gruppo</th><th>Persone</th><th>Meno viaggi del calcolo</th>
      <th>Meno risparmio del calcolo</th><th>In media, viaggi</th><th>In media, risparmio</th></tr></thead><tbody>${groups.map((g) => `<tr>
      <td>${esc(label(g.gruppo))}</td><td>${g.persone}</td><td>${g.sottostima_autonomia} su ${g.persone}</td>
      <td>${g.sottostima_costi} su ${g.persone}</td><td>${esc(rangeText(g.media_gap_range) ?? "—")}</td>
      <td>${esc(savingText(g.media_gap_saving) ?? "—")}</td></tr>`).join("")}</tbody></table></div>`;
  }
  function dealerCards(groups, label) {
    if (!groups.length) return `<p class="none">Nessun gruppo con almeno 5 persone.</p>`;
    return groups.map((g) => {
      const a = g.sottostima_autonomia, c = g.sottostima_costi;
      const first = a === 0 && c === 0 ? "le stime sono già vicine al calcolo: <b>il preventivo completo</b>"
        : a >= c ? `<b>i viaggi che l'auto fa senza fermarsi</b> (${a} su ${g.persone} ne stimano meno)`
          : `<b>il costo dell'energia</b> (${c} su ${g.persone} stimano un risparmio più basso)`;
      return `<div class="dcard"><p class="who">${esc(label(g.gruppo))} <span>· ${g.persone} persone</span></p>${stack(g)}
        <p class="first">Da spiegare per primo: ${first}.</p></div>`;
    }).join("");
  }

  async function init() {
    let d;
    try { const r = await fetch("/api/contrib/pilot-view"); if (!r.ok) throw new Error(); d = await r.json(); }
    catch (_) { $("pv-empty").hidden = false; $("pv-empty").textContent = "La vista non è disponibile in questo momento."; return; }
    const v = d.view;
    $("pv-example").hidden = !d.example;
    if (!v) { $("pv-empty").hidden = false; return; }
    $("pv-lead").textContent = `Prova pilota su ${v.persone} persone${d.example ? " (di esempio)" : ""}: pochi casi, non rappresentativo. Solo conteggi e medie; i gruppi con meno di ${d.min_group} persone non compaiono.`;
    $("pv").hidden = false;

    $("pv-profiles").innerHTML = PROFILES.map(([k, l, c]) => `<div class="tile"><p class="n">${v.profili[k]} <small>su ${v.persone}</small></p>
      ${dots(v.profili[k], v.persone, c)}<p>${esc(l)}</p></div>`).join("");

    const means = [];
    const r = rangeText(v.media_gap_range), s = savingText(v.media_gap_saving);
    if (r) means.push(`<p>Autonomia: in media le persone hanno stimato <strong>${esc(r)}</strong>.</p>`);
    if (s) means.push(`<p>Costi: in media le persone hanno stimato <strong>${esc(s)}</strong>.</p>`);
    $("pv-means").innerHTML = means.join("") || `<p class="none">Nessuna stima completa.</p>`;

    const m = v.spostate, moved = [];
    if (m.autonomia.rifatte) moved.push(`<p>Viaggi: ${m.autonomia.rifatte} persone hanno rifatto la stima; <strong>${m.autonomia.cambiate} l'hanno cambiata</strong>, ${m.autonomia.piu_vicine} si sono avvicinate al calcolo.</p>`);
    if (m.costi.rifatte) moved.push(`<p>Costi: ${m.costi.rifatte} persone hanno rifatto la stima; <strong>${m.costi.cambiate} l'hanno cambiata</strong>, ${m.costi.piu_vicine} si sono avvicinate al calcolo.</p>`);
    $("pv-moved").innerHTML = moved.join("") || `<p class="none">Nessuno ha ancora rifatto le stime.</p>`;

    $("pv-tyre").innerHTML = table(v.per_gomma, (k) => TYRE[k] || k);
    $("pv-age").innerHTML = table(v.per_eta, (k) => (d.labels.age_band || {})[k] || k);
    $("pv-zone").innerHTML = dealerCards(v.concessionario.per_zona, (k) => (d.labels.zone || {})[k] || k);
    $("pv-car").innerHTML = dealerCards(v.concessionario.per_auto, (k) => k);
    $("pv-legend").innerHTML = PROFILES.map(([, l, c]) => `<span style="--c:${c}">${esc(l)}</span>`).join("");
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
