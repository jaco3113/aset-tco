"""Incertezza e analisi del risultato (specifica v2, §10.4–§10.7, milestone M4).

- `sensitivity`: un parametro alla volta al suo min e max, spostamento di D* e di ΔTCO (tornado);
- `spider`: ΔTCO al variare di ogni parametro tra min, base e max;
- `scenario_verdict`: scenari favorevole / base / sfavorevole all'elettrica e verdetto robusto;
- `monte_carlo`: campionamento triangolare (min, base, max), estensione facoltativa;
- `winter_feasibility`: autonomia d'inverno sul viaggio più lungo;
- `home_charging_value`: quanto vale poter ricaricare a casa.

Tutte le funzioni lavorano sui parametri con un intervallo `min`/`max` nei file YAML:
un parametro senza intervallo resta fisso.
"""
from __future__ import annotations

import math
import random
from dataclasses import replace
from typing import Optional

from .catalog import CatalogEntry, road_class_consumption
from .cashflow import tco_summary
from .model import MissingDataError, annual_tco, breakeven
from .parameters import Parameters

VERDICTS = ("ev_always", "depends", "thermal_always")
VERDICT_TEXT = {
    "ev_always": "L'elettrica conviene in tutti gli scenari",
    "depends": "Dipende: il risultato cambia tra gli scenari",
    "thermal_always": "La termica conviene in tutti gli scenari",
}


def evaluate(thermal_entry: CatalogEntry, electric_entry: CatalogEntry, answers, params: Parameters,
             profiles) -> dict:
    """D* e ΔTCO attualizzato (elettrica − termica) per un insieme di parametri."""
    from .configurator import build_common, build_vehicle, fuel_for   # import locale: evita il ciclo
    setup = build_common(answers, params, profiles, fuel_for(thermal_entry))
    thermal, _, _ = build_vehicle(thermal_entry, setup, answers, params)
    electric, _, _ = build_vehicle(electric_entry, setup, answers, params)
    be = breakeven(thermal, electric, setup.common)
    t, e = tco_summary(thermal, setup.common), tco_summary(electric, setup.common)
    return {"d_star": be.d_star, "status": be.status,
            "delta_tco": e["tco_pv"] - t["tco_pv"],
            "tco_thermal": t["tco_pv"], "tco_electric": e["tco_pv"],
            "annual_thermal": annual_tco(thermal, setup.common),
            "annual_electric": annual_tco(electric, setup.common)}


def _order(entry_a: CatalogEntry, entry_b: CatalogEntry):
    if entry_a.is_electric == entry_b.is_electric:
        raise ValueError("serve un'auto termica (o ibrida) e un'auto elettrica")
    return (entry_b, entry_a) if entry_a.is_electric else (entry_a, entry_b)


def _relevant(params: Parameters) -> list:
    return [s for s in params.ranged()]


# ---------------------------------------------------------------------------
# Sensibilità un parametro alla volta (§10.5)
# ---------------------------------------------------------------------------

def sensitivity(entry_a: CatalogEntry, entry_b: CatalogEntry, answers, params: Parameters, profiles) -> dict:
    thermal, electric = _order(entry_a, entry_b)
    base = evaluate(thermal, electric, answers, params, profiles)
    rows = []
    for spec in _relevant(params):
        row = {"key": spec.key, "unit": spec.unit, "base_value": spec.base,
               "low_value": spec.min, "high_value": spec.max}
        for tag, value in (("low", spec.min), ("high", spec.max)):
            try:
                res = evaluate(thermal, electric, answers, params.with_base(spec.key, value), profiles)
                row[f"{tag}_d_star"] = res["d_star"]
                row[f"{tag}_status"] = res["status"]
                row[f"{tag}_d_shift"] = (None if res["d_star"] is None or base["d_star"] is None
                                         else res["d_star"] - base["d_star"])
                row[f"{tag}_delta_tco"] = res["delta_tco"]
                row[f"{tag}_tco_shift"] = res["delta_tco"] - base["delta_tco"]
                row[f"{tag}_error"] = None
            except (ValueError, MissingDataError) as exc:
                row.update({f"{tag}_d_star": None, f"{tag}_status": None, f"{tag}_d_shift": None,
                            f"{tag}_delta_tco": None, f"{tag}_tco_shift": None, f"{tag}_error": str(exc)})
        d = [abs(v) for v in (row["low_d_shift"], row["high_d_shift"]) if v is not None]
        c = [abs(v) for v in (row["low_tco_shift"], row["high_tco_shift"]) if v is not None]
        row["impact_d_star"] = max(d) if d else 0.0
        row["impact_tco"] = max(c) if c else 0.0
        row["status_change"] = any(s is not None and s != base["status"] for s in (row["low_status"], row["high_status"]))
        rows.append(row)
    rows.sort(key=lambda r: (not r["status_change"], -r["impact_d_star"]))
    return {"base": base, "rows": rows}


def spider(entry_a: CatalogEntry, entry_b: CatalogEntry, answers, params: Parameters, profiles,
           steps: int = 2, top: int = 8) -> dict:
    """ΔTCO quando un parametro va da min (−1) a base (0) a max (+1)."""
    thermal, electric = _order(entry_a, entry_b)
    base = evaluate(thermal, electric, answers, params, profiles)["delta_tco"]
    positions = [i / steps for i in range(-steps, steps + 1)]
    series = []
    for spec in _relevant(params):
        points = []
        for p in positions:
            value = spec.base + p * ((spec.base - spec.min) if p < 0 else (spec.max - spec.base))
            try:
                delta = evaluate(thermal, electric, answers, params.with_base(spec.key, value), profiles)["delta_tco"]
            except (ValueError, MissingDataError):
                delta = None
            points.append({"position": p, "value": value, "delta_tco": delta})
        finite = [pt["delta_tco"] for pt in points if pt["delta_tco"] is not None]
        spread = max(finite) - min(finite) if finite else 0.0
        if spread > 1e-6:
            series.append({"key": spec.key, "spread": spread, "points": points})
    series.sort(key=lambda s: -s["spread"])
    return {"base_delta_tco": base, "series": series[:top]}


# ---------------------------------------------------------------------------
# Scenari e verdetto robusto (§10.4)
# ---------------------------------------------------------------------------

def scenario_verdict(entry_a: CatalogEntry, entry_b: CatalogEntry, answers, params: Parameters, profiles) -> dict:
    """Tre scenari: ogni parametro al min o al max nella direzione favorevole o sfavorevole all'elettrica.

    La direzione di ogni parametro si ricava dal suo effetto su ΔTCO (un parametro alla volta).
    Il verdetto confronta il segno di ΔTCO nei tre scenari.
    """
    thermal, electric = _order(entry_a, entry_b)
    base = evaluate(thermal, electric, answers, params, profiles)
    favourable, unfavourable, moved = params, params, []
    for spec in _relevant(params):
        try:
            low = evaluate(thermal, electric, answers, params.with_base(spec.key, spec.min), profiles)["delta_tco"]
            high = evaluate(thermal, electric, answers, params.with_base(spec.key, spec.max), profiles)["delta_tco"]
        except (ValueError, MissingDataError):
            continue
        if abs(low - high) < 1e-9:
            continue
        good, bad = (spec.min, spec.max) if low < high else (spec.max, spec.min)
        favourable = favourable.with_base(spec.key, good)
        unfavourable = unfavourable.with_base(spec.key, bad)
        moved.append(spec.key)
    fav = evaluate(thermal, electric, answers, favourable, profiles)
    unfav = evaluate(thermal, electric, answers, unfavourable, profiles)
    deltas = [fav["delta_tco"], base["delta_tco"], unfav["delta_tco"]]
    if all(d < 0 for d in deltas):
        verdict = "ev_always"
    elif all(d > 0 for d in deltas):
        verdict = "thermal_always"
    else:
        verdict = "depends"
    return {"favourable": fav, "base": base, "unfavourable": unfav, "verdict": verdict,
            "verdict_text": VERDICT_TEXT[verdict], "moved": moved,
            "interval": (min(deltas), max(deltas))}


# ---------------------------------------------------------------------------
# Monte Carlo (estensione)
# ---------------------------------------------------------------------------

def monte_carlo(entry_a: CatalogEntry, entry_b: CatalogEntry, answers, params: Parameters, profiles,
                samples: int = 500, seed: int = 1, bins: int = 30) -> dict:
    """Ogni parametro con intervallo da una triangolare (min, base, max), indipendenti tra loro."""
    if not 10 <= samples <= 20000:
        raise ValueError("i campioni devono essere tra 10 e 20000")
    thermal, electric = _order(entry_a, entry_b)
    rng = random.Random(seed)
    specs = _relevant(params)
    deltas, d_stars, invalid = [], [], 0
    for _ in range(samples):
        trial = params
        for spec in specs:
            mode = min(max(spec.base, spec.min), spec.max)
            trial = trial.with_base(spec.key, rng.triangular(spec.min, spec.max, mode))
        try:
            res = evaluate(thermal, electric, answers, trial, profiles)
        except (ValueError, MissingDataError):
            invalid += 1
            continue
        deltas.append(res["delta_tco"])
        if res["d_star"] is not None:
            d_stars.append(res["d_star"])
    if not deltas:
        raise ValueError("nessun campione valido: controlla gli intervalli dei parametri")
    deltas.sort()
    d_stars.sort()
    lo, hi = deltas[0], deltas[-1]
    width = (hi - lo) / bins if hi > lo else 1.0
    counts = [0] * bins
    for d in deltas:
        counts[min(int((d - lo) / width), bins - 1)] += 1
    return {
        "samples": samples, "valid": len(deltas), "invalid": invalid, "parameters": [s.key for s in specs],
        "prob_ev_cheaper": sum(d < 0 for d in deltas) / len(deltas),
        "delta_tco": {f"p{q}": _percentile(deltas, q) for q in (5, 25, 50, 75, 95)},
        "d_star": {f"p{q}": _percentile(d_stars, q) for q in (5, 50, 95)} if d_stars else None,
        "histogram": {"edges": [lo + i * width for i in range(bins + 1)], "counts": counts},
    }


def _percentile(values: list[float], q: float) -> float:
    pos = (len(values) - 1) * q / 100
    lo = math.floor(pos)
    hi = min(lo + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (pos - lo)


# ---------------------------------------------------------------------------
# Fattibilità invernale (§10.6) e valore della ricarica a casa (§10.7)
# ---------------------------------------------------------------------------

def winter_range_km(battery_usable_kwh: float, cold_wh_per_km: float) -> float:
    """range_winter_km = battery_usable_kwh · 1000 / consumo freddo [Wh/km]."""
    if not cold_wh_per_km > 0:
        raise ValueError("il consumo freddo deve essere positivo")
    return battery_usable_kwh * 1000.0 / cold_wh_per_km


def winter_feasibility(electric_entry: CatalogEntry, longest_trip_km: float, params: Parameters,
                       trip_alphas: Optional[dict] = None) -> dict:
    """Serve ricaricare durante il viaggio più lungo, d'inverno?

    Il consumo freddo è pesato sulle classi di strada del viaggio (di default tutto in autostrada).
    """
    battery = electric_entry.get("battery_usable_kwh")
    if battery is None:
        raise MissingDataError(f"capacità utile della batteria mancante per {electric_entry.display_name}")
    cons = road_class_consumption(electric_entry, params)
    if cons.cold is None:
        raise MissingDataError(f"consumo con il freddo mancante per {electric_entry.display_name}")
    alphas = trip_alphas or {"urban": 0.0, "extra": 0.0, "highway": 1.0}
    cold_wh_km = sum(alphas[k] * cons.cold[k] for k in alphas) * 10.0    # kWh/100 km → Wh/km
    rng = winter_range_km(battery, cold_wh_km)
    reserve = params.value("model.winter_reserve")
    usable = reserve * rng
    return {"range_winter_km": rng, "usable_km": usable, "reserve": reserve,
            "cold_wh_km": cold_wh_km, "longest_trip_km": longest_trip_km,
            "needs_charging": longest_trip_km > usable,
            "stops": max(0, math.ceil(longest_trip_km / usable) - 1) if usable > 0 else None}


def home_charging_value(entry_a: CatalogEntry, entry_b: CatalogEntry, answers, params: Parameters, profiles) -> dict:
    """Differenza di costo dell'elettrica tra la ricarica indicata e nessuna ricarica a casa (§10.7)."""
    from .configurator import build_common, build_vehicle, fuel_for
    thermal, electric = _order(entry_a, entry_b)
    with_home = build_common(answers, params, profiles, fuel_for(thermal))
    vehicle, _, _ = build_vehicle(electric, with_home, answers, params)
    no_home_answers = replace(answers, parking="street", work_charging=False, wallbox=False)
    no_home = build_common(no_home_answers, params, profiles, fuel_for(thermal))
    vehicle_0, _, _ = build_vehicle(electric, no_home, no_home_answers, params)
    annual_with = annual_tco(vehicle, with_home.common)
    annual_without = annual_tco(vehicle_0, no_home.common)
    return {"beta": with_home.common.beta, "annual_with": annual_with, "annual_without": annual_without,
            "annual_value": annual_without - annual_with,
            "total_value": (annual_without - annual_with) * with_home.common.T}
