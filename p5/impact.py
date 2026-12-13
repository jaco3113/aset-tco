"""Output oltre al costo (richiesta del 13/12, §1.4): generatore di anni, CO₂ in uso, soste di ricarica in viaggio.

Funzioni pure. Nessuna di queste decide il verdetto: il verdetto resta quello delle formule di costo.

CO₂ (solo in uso, non il ciclo di vita dell'auto o della batteria):

    termica:   kg_CO2 = km · fe/100 · densità · EF_combustibile        [fe in l/100 km, EF in t CO₂ / t]
    elettrica: kg_CO2 = km · fe/100 · E_rete · EF_rete                 [fe in kWh/100 km, EF in kg CO₂ / kWh]
               E_rete = β · (1 − pv) / η_casa + (1 − β) / η_colonnina  (kWh prelevati dalla rete per kWh in batteria)

La quota da fotovoltaico proprio conta come a emissione nulla in uso. Il fattore della rete è quello ISPRA per i
consumi elettrici: include perdite di rete e importazioni, ma all'energia importata non sono attribuite emissioni.

Soste di ricarica: per ogni tratta lunga, ⌈km_tratta / (riserva · autonomia invernale)⌉ − 1, con partenza a batteria
piena a ogni tratta (ipotesi dichiarata).

Generatore di anni: dalla settimana tipo, ogni anno simulato ha un numero di settimane utili (triangolare sul
parametro delle settimane), un numero di viaggi lunghi per ciascun viaggio (Poisson con la media indicata) e una
quota di km non descritti (uniforme tra 0 e il massimo della correzione dei km). Seme fisso. Stagioni e ferie non
sono modellate oltre le settimane utili (ipotesi dichiarata).
"""
from __future__ import annotations

import math
import random
from typing import Iterable, Mapping, Optional, Sequence

from .weekly import ROAD_CLASSES, LongTrip, Trip


# ── CO₂ ─────────────────────────────────────────────────────────────────────

def co2_thermal_kg(km: float, fe_l_100km: float, density_kg_l: float, ef_t_per_t: float) -> float:
    if min(km, fe_l_100km, density_kg_l, ef_t_per_t) < 0:
        raise ValueError("km, consumo, densità e fattore di emissione non possono essere negativi")
    return km * fe_l_100km / 100.0 * density_kg_l * ef_t_per_t


def grid_kwh_per_battery_kwh(beta: float, pv_share: float, eta_home: float, eta_public: float) -> float:
    if not (0 <= beta <= 1 and 0 <= pv_share <= 1) or eta_home <= 0 or eta_public <= 0:
        raise ValueError("quote tra 0 e 1 e rendimenti positivi")
    return beta * (1.0 - pv_share) / eta_home + (1.0 - beta) / eta_public


def co2_electric_kg(km: float, fe_kwh_100km: float, grid_factor: float, ef_grid_kg_kwh: float) -> float:
    if min(km, fe_kwh_100km, grid_factor, ef_grid_kg_kwh) < 0:
        raise ValueError("km, consumo e fattore di emissione non possono essere negativi")
    return km * fe_kwh_100km / 100.0 * grid_factor * ef_grid_kg_kwh


def co2_annual(state, fuel: str, params) -> dict:
    """kg di CO₂ l'anno in uso per le due auto, ai km e sulle strade dello stato dell'intervista."""
    if fuel not in ("petrol", "diesel"):
        raise ValueError(f"carburante sconosciuto: {fuel}")
    thermal, electric, common = state.build()
    a = common.alphas
    fe_t = sum(a[k] * thermal.fe[k] for k in ROAD_CLASSES)
    fe_e = sum(a[k] * electric.fe[k] for k in ROAD_CLASSES)
    grid = grid_kwh_per_battery_kwh(common.beta, common.pv_share, common.eta_home, common.eta_public)
    kg_t = co2_thermal_kg(common.adt_km, fe_t, params.value(f"emissions.density_{fuel}"),
                          params.value(f"emissions.ef_{fuel}"))
    kg_e = co2_electric_kg(common.adt_km, fe_e, grid, params.value("emissions.ef_grid"))
    return {"thermal_kg": kg_t, "electric_kg": kg_e, "difference_kg": kg_e - kg_t, "km": common.adt_km,
            "fuel": fuel, "grid_factor": grid}


# ── Soste di ricarica in viaggio ────────────────────────────────────────────

def stops_per_leg(leg_km: float, usable_km: float) -> int:
    if usable_km <= 0:
        raise ValueError("l'autonomia usabile deve essere positiva")
    if leg_km <= 0:
        return 0
    return max(0, math.ceil(leg_km / usable_km - 1e-12) - 1)


def charging_stops_per_year(long_trips: Iterable[LongTrip], usable_km: float,
                            counts: Optional[Sequence[float]] = None) -> float:
    """Soste all'anno: Σ soste_per_tratta · tratte (2 se A/R) · volte all'anno (o i conteggi di un anno simulato)."""
    total = 0.0
    for i, t in enumerate(long_trips):
        times = t.times_per_year if counts is None else counts[i]
        total += stops_per_leg(t.km, usable_km) * (2 if t.round_trip else 1) * times
    return total


# ── Generatore di anni ──────────────────────────────────────────────────────

def _poisson(rng: random.Random, mean: float) -> int:
    """Poisson con il metodo di Knuth (medie piccole, come i viaggi lunghi in un anno)."""
    if mean <= 0:
        return 0
    limit, k, p = math.exp(-mean), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


def simulate_years(trips: Sequence[Trip], long_trips: Sequence[LongTrip], *, weeks: Mapping[str, float],
                   extra_max: float, n: int, seed: int) -> list[dict]:
    """Anni simulati dalla settimana tipo. `weeks` = {min, base, max} delle settimane utili; `extra_max` = quota
    massima di km non descritti. Ogni anno: km totali, km per tipo di strada, viaggi lunghi fatti per ciascun viaggio.
    """
    if n <= 0:
        raise ValueError("serve almeno un anno simulato")
    if extra_max < 0:
        raise ValueError("la quota di km non descritti non può essere negativa")
    week = dict.fromkeys(ROAD_CLASSES, 0.0)
    for t in trips:
        per_time = t.km * (2 if t.round_trip else 1) * t.weekly_times
        for k in ROAD_CLASSES:
            week[k] += per_time * float(t.shares.get(k, 0.0))
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        w = round(rng.triangular(weeks["min"], weeks["max"], weeks["base"]))
        extra = rng.uniform(0.0, extra_max) if extra_max > 0 else 0.0
        counts = [_poisson(rng, t.times_per_year) for t in long_trips]
        by_class = {k: w * week[k] * (1.0 + extra) for k in ROAD_CLASSES}
        for t, c in zip(long_trips, counts):
            per_time = t.km * (2 if t.round_trip else 1) * c
            for k in ROAD_CLASSES:
                by_class[k] += per_time * float(t.shares.get(k, 0.0))
        out.append({"weeks": w, "extra": extra, "long_counts": counts, "km_by_class": by_class,
                    "km": sum(by_class.values())})
    return out


def year_summary(years: Sequence[Mapping], long_trips: Sequence[LongTrip] = (),
                 usable_km: Optional[float] = None) -> dict:
    """Media e percentili 10, 50, 90 dei km annui; soste di ricarica medie all'anno, se c'è l'autonomia."""
    from .risk import percentile
    kms = [y["km"] for y in years]
    out = {"mean": sum(kms) / len(kms), "p10": percentile(kms, 0.10), "p50": percentile(kms, 0.50),
           "p90": percentile(kms, 0.90), "n": len(kms)}
    if usable_km and long_trips:
        stops = [charging_stops_per_year(long_trips, usable_km, y["long_counts"]) for y in years]
        out["stops_mean"] = sum(stops) / len(stops)
        out["stops_p90"] = percentile(stops, 0.90)
    return out
