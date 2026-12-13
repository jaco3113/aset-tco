"""Leve di comportamento e scenari di vita (richiesta del 13/12, §1.3).

Funzioni pure. Il pareggio si esprime in abitudini invece che in km: ogni tessera della settimana tipo (o ogni
viaggio lungo) vale un certo numero di km l'anno, con le sue quote di strada.

Il costo annuo è lineare nei km di ogni tipo di strada (F + Σ_k km_k · c_k), quindi Δ = TCO_E − TCO_T è lineare nel
numero di unità di una leva: bastano due valutazioni del modello (0 e 1 unità) per sapere quante unità ribaltano il
verdetto. Il conto passa sempre dalle formule del modello (`state.build`), non da una copia.

Scenari di vita: se i km cambiano negli anni (km_y, y = 1..T), il costo attualizzato e annualizzato è quello di una
percorrenza costante pari al **km equivalente scontato**

    km_eff = Σ_y km_y · (1+r)^(−y) / Σ_y (1+r)^(−y)

perché la parte fissa annualizzata non dipende dai km e quella variabile è c · Σ_y km_y (1+r)^(−y) · a, con
a = 1 / Σ_y (1+r)^(−y). Gli scenari sono scelti dall'utente: non sono previsioni.
"""
from __future__ import annotations

import math
from typing import Iterable, Mapping, Optional, Sequence

from .weekly import ROAD_CLASSES, LongTrip, Trip

DAYS_PER_WEEK = 7       # definizione, non un dato


def _shares(shares: Mapping[str, float]) -> dict:
    out = {k: float(shares.get(k, 0.0)) for k in ROAD_CLASSES}
    if any(v < 0 for v in out.values()) or abs(sum(out.values()) - 1) > 1e-9:
        raise ValueError("le quote di strada devono essere non negative e sommare a 1")
    return out


def behavioural_levers(trips: Iterable[Trip], long_trips: Iterable[LongTrip], weeks_per_year: float,
                       max_long_trips_added: float) -> list[dict]:
    """Per ogni tessera della settimana, i km annui di una volta in più o in meno alla settimana; per ogni viaggio
    lungo, i km di un viaggio in più o in meno all'anno.

        tessera:        km_unità = km_tratta · (2 se A/R) · settimane_all'anno
        viaggio lungo:  km_unità = km_tratta · (2 se A/R)

    `max_remove` e `max_add` sono le unità possibili: per una tessera le volte già fatte e i giorni liberi della
    settimana, per un viaggio lungo i viaggi già fatti e `max_long_trips_added` (parametro dichiarato).
    """
    if not weeks_per_year > 0:
        raise ValueError("le settimane all'anno devono essere positive")
    out = []
    for i, t in enumerate(trips):
        if t.km <= 0:
            continue
        times = t.weekly_times
        out.append({"name": t.name or f"Viaggio {i + 1}", "kind": "weekly", "unit": "week",
                    "km_per_unit": t.km * (2 if t.round_trip else 1) * weeks_per_year, "shares": _shares(t.shares),
                    "current": times, "max_remove": times, "max_add": max(0.0, DAYS_PER_WEEK - times)})
    for i, t in enumerate(long_trips):
        if t.km <= 0:
            continue
        out.append({"name": t.name or f"Viaggio lungo {i + 1}", "kind": "long", "unit": "year",
                    "km_per_unit": t.km * (2 if t.round_trip else 1), "shares": _shares(t.shares),
                    "current": t.times_per_year, "max_remove": t.times_per_year, "max_add": float(max_long_trips_added)})
    return out


def _with_units(state, lever: Mapping, units: float) -> dict:
    """Valori di km e quote dopo `units` unità della leva (negative = togliere)."""
    v = state.values
    adt = v["common.adt_km"]
    urban, highway = v.get("common.alpha_urban", 0.0), v.get("common.alpha_highway", 0.0)
    annual = {"urban": adt * urban, "highway": adt * highway, "extra": adt * (1.0 - urban - highway)}
    for k in ROAD_CLASSES:
        annual[k] += units * lever["km_per_unit"] * lever["shares"][k]
    total = sum(annual.values())
    if total <= 0:
        raise ValueError("senza chilometri il confronto non ha senso")
    return {"common.adt_km": total, "common.alpha_urban": annual["urban"] / total,
            "common.alpha_highway": annual["highway"] / total}


def _delta(state, overrides: Optional[Mapping[str, float]] = None) -> float:
    from .model import annual_tco
    thermal, electric, common = state.build(overrides)
    return annual_tco(electric, common) - annual_tco(thermal, common)


def flip_in_habits(state, levers: Sequence[Mapping]) -> list[dict]:
    """Per ogni leva: quante unità servono per ribaltare il verdetto, in che verso, e se sono possibili.

    Δ(u) = Δ(0) + u · s, con s = Δ(1) − Δ(0) (esatto: il costo è lineare nei km di ogni tipo di strada).
    Unità al pareggio: u* = −Δ(0) / s. Se u* > 0 si aggiunge, se u* < 0 si toglie. Le unità sono intere (giorni,
    viaggi): servono ⌈|u*|⌉ unità per passare dall'altra parte (un pareggio esatto conta come ribaltato).
    `possible` è falso se le unità superano quelle disponibili (`max_add` / `max_remove`): «nessuna leva basta».
    """
    d0 = _delta(state)
    out = []
    for lv in levers:
        slope = _delta(state, _with_units(state, lv, 1.0)) - d0
        row = {"name": lv["name"], "kind": lv["kind"], "km_per_unit": lv["km_per_unit"], "delta_per_unit": slope,
               "direction": None, "units": None, "km_change": None, "possible": False}
        if d0 == 0:
            row.update(direction="none", units=0, km_change=0.0, possible=True)
        elif abs(slope) > 1e-12:
            u_star = -d0 / slope
            units = math.ceil(abs(u_star) - 1e-9)
            direction = "add" if u_star > 0 else "remove"
            limit = lv["max_add"] if direction == "add" else lv["max_remove"]
            row.update(direction=direction, units=units, units_exact=abs(u_star),
                       km_change=units * lv["km_per_unit"] * (1 if direction == "add" else -1),
                       possible=units <= limit + 1e-9)
        out.append(row)
    return out


def scenario_km_eff(km_series: Sequence[float], r: float) -> float:
    """km equivalente scontato di una serie di km annui (anno 1..T): Σ km_y (1+r)^(−y) / Σ (1+r)^(−y)."""
    if not km_series:
        raise ValueError("serve almeno un anno di km")
    if any(k < 0 for k in km_series):
        raise ValueError("i km non possono essere negativi")
    if r <= -1:
        raise ValueError("tasso di sconto non valido")
    w = [(1.0 + r) ** (-y) for y in range(1, len(km_series) + 1)]
    return sum(k * wy for k, wy in zip(km_series, w)) / sum(w)


def life_series(km_now: float, km_after: float, from_year: int, years: int) -> list[float]:
    """Serie di km: `km_now` fino all'anno from_year − 1, poi `km_after` (from_year da 1 a years)."""
    if not 1 <= from_year <= years:
        raise ValueError(f"l'anno del cambio deve essere tra 1 e {years}")
    return [km_now if y < from_year else km_after for y in range(1, years + 1)]


def life_scenario(state, km_after: float, from_year: int) -> dict:
    """«Se dall'anno N i km diventano X, la scelta regge?» Verdetto con km_eff al posto dei km costanti.

    Le quote di strada restano quelle attuali (ipotesi dichiarata).
    """
    from .experience import winner
    thermal, electric, common = state.build()
    years = int(round(common.T))
    series = life_series(common.adt_km, km_after, from_year, years)
    km_eff = scenario_km_eff(series, common.r)
    d_now = _delta(state)
    d_eff = _delta(state, {"common.adt_km": km_eff})
    return {"series": series, "km_eff": km_eff, "delta_now": d_now, "delta": d_eff, "winner_now": winner(d_now),
            "winner": winner(d_eff), "holds": winner(d_now) == winner(d_eff)}
