// Logica pura dei fumetti di Volta (lista del 4/12, B2 e B4), senza DOM: si testa con node.
(function (root) {
  "use strict";

  // B2: fumetto «Ho già la risposta per te» con isteresi.
  // Compare quando la confidenza arriva alla soglia `show` (0,90), sparisce sotto `hide` (0,88)
  // e si mostra una sola volta per sessione: dopo che è sparito o è stato chiuso non torna.
  function readyUpdate(st, conf, th) {
    const s = { shown: !!(st && st.shown), visible: !!(st && st.visible), dismissed: !!(st && st.dismissed) };
    if (conf == null || s.dismissed) return { ...s, visible: false };
    if (s.visible) {
      if (conf < th.hide) return { ...s, visible: false, dismissed: true };
      return s;
    }
    if (!s.shown && conf >= th.show) return { ...s, visible: true, shown: true };
    return s;
  }

  function readyDismiss(st) {
    return { shown: true, visible: false, dismissed: true };
  }

  // B4: domande rimaste, stimate: passi fissi che mancano più le domande adattive ancora possibili.
  // 16/12, fase 2: dopo gli anni c'è sempre la domanda sulla batteria; il gioco «Indovina» non conta (come la scommessa)
  const SPINE = ["auto", "km", "roads", "parking", "place", "years", "battery"];
  function remainingQuestions(step, opts) {
    const o = opts || {};
    const adaptiveLeft = Math.max(0, (o.maxAdaptive || 0) - (o.adaptiveAsked || 0));
    if (step === "bet") return SPINE.length + adaptiveLeft;
    const i = SPINE.indexOf(step === "guess" ? "auto" : step);
    if (i >= 0) {
      let left = SPINE.length - 1 - i;
      if (o.skipRoads && i < SPINE.indexOf("roads")) left -= 1;
      return left + adaptiveLeft;
    }
    if (step === "details") return Math.max(0, adaptiveLeft - 1);
    return 0;
  }

  function progressSentence(n) {
    if (n <= 0) return "";
    if (n <= 2) return n === 1 ? "Ci sono quasi: ancora una domanda." : "Ci sono quasi: ancora due domande.";
    return `Ancora circa ${n} domande.`;
  }

  const api = { readyUpdate, readyDismiss, remainingQuestions, progressSentence };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.VoltaLogic = api;
})(typeof window !== "undefined" ? window : globalThis);
