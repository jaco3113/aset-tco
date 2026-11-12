"""Flussi di cassa anno per anno, TCO nominale e attualizzato (vista di dettaglio del modello).

Usa le stesse voci del modello annualizzato (§5.3): acquisto all'anno 0, costi operativi negli
anni 1…T (con il bollo dell'anno y, §5.5), rivendita all'anno T.

    TCO_nom = P − incentivo + Σ_y C_y − R
    TCO_PV  = P − incentivo + Σ_y C_y / (1+r)^y − R / (1+r)^T
    EAC     = TCO_PV · a

Con bollo costante l'EAC coincide con F + c · km della specifica. Con un bollo variabile la
specifica usa la media semplice (1/T)·Σ road_tax_y, mentre qui il bollo di ogni anno è
attualizzato: la differenza è piccola e si annulla con r = 0.
"""
from __future__ import annotations

from typing import Mapping, Optional

from .model import (
    CommonParams,
    VehicleParams,
    _km,
    annuity_factor,
    energy_per_km,
    purchase_price,
)

CASHFLOW_ITEMS = (
    "purchase",      # listino − sconto + immatricolazione (t = 0)
    "wallbox",       # solo E, se beta > 0 (t = 0)
    "incentive",     # − incentivo (t = 0)
    "energy",
    "maintenance",
    "insurance",
    "road_tax",
    "resale",        # − valore residuo (t = T)
)

PHASES = {
    "acquisition": ("purchase", "wallbox", "incentive"),
    "use": ("energy", "maintenance", "insurance", "road_tax"),
    "end_of_ownership": ("resale",),
}


def _road_tax_for_year(vehicle: VehicleParams, year: int) -> float:
    schedule = vehicle.road_tax_schedule
    if isinstance(schedule, (int, float)):
        return float(schedule)
    return float(list(schedule)[year - 1])


def cash_flows(vehicle: VehicleParams, common: CommonParams, km: Optional[float] = None,
               alphas: Optional[Mapping[str, float]] = None,
               temperature_factors: Optional[Mapping[str, float]] = None) -> list[dict]:
    """Una riga per anno t = 0…T: voci, totale, fattore di sconto, attualizzato e cumulati."""
    if not float(common.T).is_integer():
        raise ValueError("per i flussi anno per anno l'orizzonte T deve essere un numero intero di anni")
    years = int(common.T)
    schedule = vehicle.road_tax_schedule
    if not isinstance(schedule, (int, float)) and len(list(schedule)) != years:
        raise ValueError(f"il bollo per anno deve avere {years} valori")
    km = _km(common, km)
    energy = energy_per_km(vehicle, common, alphas, temperature_factors) * km
    wallbox = purchase_price(vehicle, common) - (vehicle.list_price - vehicle.discount + vehicle.registration_cost)

    rows, cum_nom, cum_pv = [], 0.0, 0.0
    for t in range(years + 1):
        row = dict.fromkeys(CASHFLOW_ITEMS, 0.0)
        if t == 0:
            row["purchase"] = vehicle.list_price - vehicle.discount + vehicle.registration_cost
            row["wallbox"] = wallbox
            row["incentive"] = -vehicle.incentive
        else:
            row["energy"] = energy
            row["maintenance"] = vehicle.maintenance_per_km * km
            row["insurance"] = vehicle.insurance
            row["road_tax"] = _road_tax_for_year(vehicle, t)
        if t == years:
            row["resale"] = -vehicle.residual_value
        total = sum(row[k] for k in CASHFLOW_ITEMS)
        df = (1.0 + common.r) ** (-t)
        cum_nom += total
        cum_pv += total * df
        row.update(t=t, km=0.0 if t == 0 else km, total=total, discount_factor=df,
                   discounted=total * df, cumulative_nominal=cum_nom, cumulative_pv=cum_pv)
        rows.append(row)
    return rows


def tco_summary(vehicle: VehicleParams, common: CommonParams, km: Optional[float] = None,
                alphas: Optional[Mapping[str, float]] = None,
                temperature_factors: Optional[Mapping[str, float]] = None) -> dict:
    """TCO nominale e attualizzato, EAC, costo per km, voci e fasi."""
    km = _km(common, km)
    rows = cash_flows(vehicle, common, km, alphas, temperature_factors)
    items_nominal = {k: sum(r[k] for r in rows) for k in CASHFLOW_ITEMS}
    items_pv = {k: sum(r[k] * r["discount_factor"] for r in rows) for k in CASHFLOW_ITEMS}
    tco_nominal, tco_pv = sum(items_nominal.values()), sum(items_pv.values())
    eac = tco_pv * annuity_factor(common.r, common.T)
    return {
        "rows": rows,
        "tco_nominal": tco_nominal,
        "tco_pv": tco_pv,
        "eac": eac,
        "cost_per_km_nominal": tco_nominal / (common.T * km),
        "items_nominal": items_nominal,
        "items_pv": items_pv,
        "phases_nominal": {p: sum(items_nominal[i] for i in its) for p, its in PHASES.items()},
        "phases_pv": {p: sum(items_pv[i] for i in its) for p, its in PHASES.items()},
        "depreciation": items_nominal["purchase"] + items_nominal["wallbox"] + items_nominal["resale"],
    }
