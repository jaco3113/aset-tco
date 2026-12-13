"""«Migliore per te» su tutto il catalogo (richiesta del 13/12, §1.2).

Ogni auto è una retta: costo annuo = F_i + c_i · km. A ogni percorrenza vince la retta più bassa; le auto che
vincono per qualche km formano l'**inviluppo inferiore**, le altre sono **dominate** in quell'intervallo.

Il verdetto e la classifica vengono solo dalle formule del modello (`p5/model.py`), con le risposte dell'utente.

Scenari condivisi. Per ogni scenario si estrae un numero uniforme u per ogni variabile incerta (in ordine
alfabetico di chiave, seme fisso) e ogni auto lo trasforma con la propria triangolare (min, base, max), con la
stessa formula di `random.triangular`. Così una variabile comune (prezzo del carburante, tariffe, r) ha lo stesso
valore per tutte le auto, e una variabile di categoria o di modello con estremi diversi da auto ad auto (per
esempio il consumo extraurbano delle elettriche, che dipende dall'interpolazione tra città e autostrada) cade nello
stesso punto del proprio intervallo: **correlazione piena tra auto, ipotesi dichiarata**. Benzina e gasolio usano
lo stesso u, quindi si muovono insieme. Per una coppia termica–elettrica gli scenari coincidono con quelli della
confidenza.

Limiti da dichiarare nell'interfaccia e nella Metodologia: valore residuo, manutenzione, assicurazione e bollo sono
valori di categoria, quindi dentro uno stesso segmento e alimentazione la classifica dipende soprattutto da prezzo
e consumi; è la migliore del nostro catalogo, non del mercato; conta solo il costo, non comfort o spazio.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Mapping, Optional, Sequence

from .model import MissingDataError, annual_tco, annuity_factor, fixed_costs, variable_cost
from .risk import percentile

GROUPS = {"bev": "electric", "ice_hybrid_mild": "hybrid", "ice_hybrid_full": "hybrid",
          "ice_petrol": "thermal", "ice_diesel": "thermal"}
GROUP_ORDER = ("electric", "hybrid", "thermal")
DECLARED = (
    "Valore residuo, manutenzione, assicurazione e bollo sono valori di categoria: dentro lo stesso segmento e la "
    "stessa alimentazione la classifica dipende soprattutto da prezzo e consumi.",
    "È la migliore del nostro catalogo, non del mercato.",
    "Conta solo il costo: non comfort, spazio o prestazioni.",
)
_TOL = 1e-9


@dataclass(frozen=True)
class Line:
    id: str
    F: float      # €/anno
    c: float      # €/km

    def cost(self, km: float) -> float:
        return self.F + self.c * km


def lower_envelope(lines: Sequence[Line], km_min: float, km_max: float) -> dict:
    """Tratti dell'inviluppo inferiore tra km_min e km_max, punti di incrocio e auto dominate.

    A parità di costo vince la retta con c più basso (resta sotto dopo il pareggio), poi l'id in ordine
    alfabetico: il risultato non dipende dall'ordine delle auto.
    """
    if not lines:
        raise ValueError("serve almeno un'auto")
    if not km_max > km_min >= 0:
        raise ValueError(f"intervallo di km non valido: {km_min}–{km_max}")
    x = km_min
    cur = min(lines, key=lambda l: (l.cost(x), l.c, l.id))
    segments, crossings = [], []
    while True:
        nxt, nxt_x = None, None
        for l in lines:
            if l.c < cur.c - _TOL:
                xi = (l.F - cur.F) / (cur.c - l.c)
                if xi < x - _TOL:
                    continue
                if nxt is None or (xi, l.c, l.id) < (nxt_x, nxt.c, nxt.id):
                    nxt, nxt_x = l, xi
        if nxt is None or nxt_x >= km_max:
            segments.append({"id": cur.id, "from_km": x, "to_km": km_max})
            break
        segments.append({"id": cur.id, "from_km": x, "to_km": nxt_x})
        crossings.append({"from": cur.id, "to": nxt.id, "km": nxt_x})
        cur, x = nxt, nxt_x
    winners = {s["id"] for s in segments}
    return {"km_min": km_min, "km_max": km_max, "segments": segments, "crossings": crossings,
            "dominated": sorted(l.id for l in lines if l.id not in winners)}


def winner_at(envelope: dict, km: float) -> str:
    for s in envelope["segments"]:
        if s["from_km"] - _TOL <= km <= s["to_km"] + _TOL:
            return s["id"]
    raise ValueError(f"{km} km fuori dall'intervallo dell'inviluppo")


def triangular_from_u(u: float, low: float, high: float, mode: float) -> float:
    """Triangolare da un uniforme u ∈ [0, 1), con la stessa formula di `random.triangular` di Python."""
    if high == low:
        return low
    c = (mode - low) / (high - low)
    if u > c:
        u, c, low, high = 1.0 - u, 1.0 - c, high, low
    return low + (high - low) * math.sqrt(u * c)


def flip_to_next(first: Line, second: Line, km: float, r: float, T: float) -> dict:
    """Cosa farebbe passare la seconda davanti alla prima, in forma chiusa tra le due rette.

    km_cross: percorrenza a cui le due rette si incrociano (None se parallele o se l'incrocio è a km ≤ 0).
    discount: sconto sul prezzo d'acquisto della seconda che la porta in pari ai km dell'utente. Lo sconto riduce
    P e quindi la svalutazione annua di sconto · a (il valore residuo è una quota del listino e non cambia):
    sconto = (TCO_2 − TCO_1) / a(r, T).
    """
    gap = second.cost(km) - first.cost(km)
    cross = None
    if abs(first.c - second.c) > _TOL:
        x = (second.F - first.F) / (first.c - second.c)
        cross = x if x > 0 else None
    return {"first": first.id, "second": second.id, "gap_eur_year": gap, "km_cross": cross,
            "discount": gap / annuity_factor(r, T) if gap > 0 else 0.0}


def _car_of(state_build, kind: str):
    thermal, electric, common = state_build
    return (electric if kind == "electric" else thermal), common


def rank_catalog(entries, answers: Mapping, params, profiles, borrowed, *, segment: str,
                 body_type: Optional[str] = None, n: int, seed: int, q: float,
                 km_min: float, km_max: float, longest_trip_km: Optional[float] = None) -> dict:
    """Classifica delle auto del catalogo di un segmento (e carrozzeria, se data) per le risposte date.

    Per ogni auto: costo annuo ai km dell'utente, F e c, percentili 10 e 90 del costo sugli scenari, quota di
    scenari in cui è la migliore del gruppo filtrato, rimpianto al percentile q, auto dominata o no, fattibilità
    del viaggio più lungo d'inverno (solo elettriche). Le auto con dati mancanti escono con il motivo.
    """
    from .analysis import winter_feasibility
    from .interview import build_interview_state

    if not segment:
        raise ValueError("la classifica si fa dentro un segmento: indicane uno")
    pool = [e for e in entries if e.get("segment") == segment and (body_type is None or e.get("body_type") == body_type)
            and e.powertrain in GROUPS]
    thermals = [e for e in entries if not e.is_electric]
    electrics = [e for e in entries if e.is_electric]
    cars, excluded = [], []
    for e in pool:
        partners = thermals if e.is_electric else electrics
        built, reason = None, "nessuna auto di confronto con dati completi"
        for p in partners:
            pair = (p, e) if e.is_electric else (e, p)
            try:
                built = build_interview_state(pair[0], pair[1], answers, params, profiles, borrowed).state
                built.build()
                break
            except (MissingDataError, ValueError) as exc:
                built, reason = None, str(exc)
                if e.display_name in reason or not isinstance(exc, MissingDataError):
                    break               # il dato mancante è dell'auto stessa: inutile cambiare compagna
        if built is None:
            excluded.append({"id": e.id, "name": e.display_name, "reason": reason})
            continue
        kind = "electric" if e.is_electric else "thermal"
        vehicle, common = _car_of(built.build(), kind)
        cars.append({"entry": e, "kind": kind, "state": built, "line": Line(e.id, fixed_costs(vehicle, common),
                                                                           variable_cost(vehicle, common)),
                     "km": common.adt_km, "common": common})
    if not cars:
        return {"segment": segment, "body_type": body_type, "cars": [], "excluded": excluded, "envelope": None,
                "best_by_group": {}, "flip_to_next": None, "declared": list(DECLARED), "scenarios": 0}

    def uncertain(state):
        return {k: r for k, r in state.ranges.items() if k not in state.answered and r.max > r.min}

    keys = sorted(set().union(*(uncertain(c["state"]) for c in cars)))
    rng = random.Random(seed)
    costs = {c["entry"].id: [] for c in cars}
    for _ in range(n):
        us = {k: rng.random() for k in keys}
        row = {}
        for c in cars:
            sample = {k: triangular_from_u(us[k], r.min, r.max, r.base) for k, r in uncertain(c["state"]).items()}
            try:
                vehicle, common = _car_of(c["state"].build(sample), c["kind"])
                row[c["entry"].id] = annual_tco(vehicle, common)
            except ValueError:
                row = None          # scenario non valido per un'auto: si scarta per tutte (confronto alla pari)
                break
        if row is not None:
            for k, v in row.items():
                costs[k].append(v)
    valid = len(next(iter(costs.values())))
    best = [min(costs[k][s] for k in costs) for s in range(valid)]
    km = cars[0]["km"]
    env = lower_envelope([c["line"] for c in cars], min(km_min, km), max(km_max, km))
    rows = []
    for c in cars:
        e, cid = c["entry"], c["entry"].id
        cs = costs[cid]
        regret = [cs[s] - best[s] for s in range(valid)]
        feas = None
        if e.is_electric and longest_trip_km:
            try:
                wf = winter_feasibility(e, longest_trip_km, params)
                feas = {"needs_charging": wf["needs_charging"], "stops": wf["stops"], "usable_km": wf["usable_km"]}
            except MissingDataError as exc:
                feas = {"needs_charging": None, "reason": str(exc)}
        rows.append({"id": cid, "name": e.display_name, "group": GROUPS[e.powertrain], "powertrain": e.powertrain,
                     "F": c["line"].F, "c": c["line"].c, "annual": c["line"].cost(km),
                     "p10": percentile(cs, 0.10) if valid else None, "p90": percentile(cs, 0.90) if valid else None,
                     "p_best": (sum(1 for s in range(valid) if cs[s] <= best[s] + _TOL) / valid) if valid else None,
                     "regret_percentile": percentile(regret, q) if valid else None,
                     "dominated": cid in env["dominated"], "feasibility": feas})
    rows.sort(key=lambda r: (r["annual"], r["id"]))
    lines = {c["entry"].id: c["line"] for c in cars}
    first_common = cars[0]["common"]
    flip = flip_to_next(lines[rows[0]["id"]], lines[rows[1]["id"]], km, first_common.r, first_common.T) \
        if len(rows) > 1 else None
    return {"segment": segment, "body_type": body_type, "km": km, "cars": rows, "excluded": excluded,
            "envelope": env, "winner_at_km": winner_at(env, km),
            "best_by_group": best_by_group(rows), "flip_to_next": flip, "declared": list(DECLARED),
            "scenarios": valid, "percentile": q}


def best_by_group(rows: Sequence[Mapping]) -> dict:
    """La migliore (costo annuo più basso ai km dell'utente) per alimentazione: elettrica, ibrida, termica."""
    out = {}
    for g in GROUP_ORDER:
        group = [r for r in rows if r["group"] == g]
        if group:
            out[g] = min(group, key=lambda r: (r["annual"], r["id"]))["id"]
    return out
