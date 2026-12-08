/* Stile comune dei grafici (richiesta del gruppo dell'8/12, punto 6).
 * Una palette, un carattere, gli stessi assi e tooltip in home esperto, intervista e pagina a scroll.
 * Cambia solo l'aspetto: i dati dei grafici non passano di qui. */
(function (root) {
  "use strict";
  const P = {
    text: "#C9D6EA", muted: "#94A3B8", grid: "rgba(201, 214, 234, 0.09)", axis: "rgba(201, 214, 234, 0.30)",
    thermal: "#A3B1C6",           // termica: grigio ardesia
    electric: "#3B82F6",          // elettrica: blu
    electricSoft: "#93C5FD", electricDark: "#1D4ED8",
    accent: "#FBBF24",            // «tu sei qui» e valori da notare
    point: "#F1F5FB",             // pareggio D*
    neutral: "#64748B",
    seq: ["#1D4ED8", "#3B82F6", "#60A5FA", "#93C5FD", "#64748B"],
  };
  // Titolo d'asse con l'unità, nello stesso stile ovunque
  P.title = (text) => ({ display: true, text, color: P.muted, font: { size: 12, weight: "500" }, padding: { top: 6, bottom: 2 } });
  // Opzioni di base per un grafico: assi con titolo e unità
  P.base = (xTitle, yTitle) => ({
    responsive: true, maintainAspectRatio: false, animation: { duration: 350 },
    plugins: { legend: { labels: { color: P.text } } },
    scales: {
      x: { ticks: { color: P.text }, grid: { color: P.grid }, border: { color: P.axis }, title: xTitle ? P.title(xTitle) : { display: false } },
      y: { ticks: { color: P.text }, grid: { color: P.grid }, border: { color: P.axis }, title: yTitle ? P.title(yTitle) : { display: false } },
    },
  });

  function apply() {
    if (typeof root.Chart === "undefined") return false;
    const d = root.Chart.defaults;
    d.font.family = '"Montserrat", system-ui, -apple-system, "Segoe UI", sans-serif';
    d.font.size = 12;
    d.color = P.text;
    d.borderColor = P.grid;
    d.plugins.legend.position = "top";
    d.plugins.legend.align = "start";
    d.plugins.legend.labels.usePointStyle = true;
    d.plugins.legend.labels.pointStyle = "rectRounded";
    d.plugins.legend.labels.boxWidth = 10;
    d.plugins.legend.labels.boxHeight = 10;
    d.plugins.legend.labels.padding = 14;
    Object.assign(d.plugins.tooltip, {
      backgroundColor: "rgba(10, 18, 32, 0.96)", borderColor: "#2C3F60", borderWidth: 1, padding: 10, cornerRadius: 8,
      titleColor: "#F1F5FB", bodyColor: P.text, titleFont: { weight: "600" }, usePointStyle: true, boxPadding: 4,
    });
    d.elements.line.borderWidth = 2.5;
    d.elements.line.tension = 0;
    d.elements.point.hoverRadius = 6;
    d.elements.bar.borderRadius = 5;
    d.elements.bar.borderSkipped = "start";
    if (root.matchMedia && root.matchMedia("(prefers-reduced-motion: reduce)").matches) d.animation = false;
    return true;
  }
  if (!apply() && root.addEventListener) root.addEventListener("DOMContentLoaded", apply);
  root.P5Theme = P;
})(typeof window !== "undefined" ? window : globalThis);
