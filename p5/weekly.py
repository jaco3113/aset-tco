"""Simulatore della settimana tipo e scommessa del pubblico (specifica v4, §9.12 e §9.14).

Funzioni pure. La settimana tipo descritta dall'utente diventa km annui, quote per tipo di strada e
viaggio più lungo; la scommessa del pubblico si riassume in conteggi, mediana e stima più vicina a D*.
"""
from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from typing import Iterable, Mapping, Optional, Sequence

ROAD_CLASSES = ("urban", "extra", "highway")
DAYS = ("lun", "mar", "mer", "gio", "ven", "sab", "dom")


@dataclass(frozen=True)
class Trip:
    """Un viaggio della settimana tipo."""

    km: float                                   # km per tratta
    shares: Mapping[str, float]                 # quote urban / extra / highway, somma 1
    times_per_week: float = 0.0
    round_trip: bool = True
    days: Sequence[str] = ()                    # giorni della griglia; se dati, valgono come volte a settimana
    name: str = ""

    @property
    def weekly_times(self) -> float:
        return float(len(self.days)) if self.days else float(self.times_per_week)


@dataclass(frozen=True)
class LongTrip:
    """Un viaggio lungo, non settimanale."""

    km: float                                   # km per tratta
    times_per_year: float
    shares: Mapping[str, float] = field(default_factory=lambda: {"highway": 1.0})
    round_trip: bool = True
    name: str = ""


def _check_shares(shares: Mapping[str, float], where: str) -> dict:
    out = {k: float(shares.get(k, 0.0)) for k in ROAD_CLASSES}
    unknown = set(shares) - set(ROAD_CLASSES)
    if unknown:
        raise ValueError(f"{where}: tipi di strada sconosciuti {sorted(unknown)}")
    if any(v < 0 for v in out.values()) or abs(sum(out.values()) - 1) > 1e-9:
        raise ValueError(f"{where}: le quote di strada devono essere non negative e sommare a 1")
    return out


def weekly_profile_to_params(trips: Iterable[Trip], long_trips: Iterable[LongTrip], weeks_per_year: float,
                             km_underestimation: float = 0.0) -> dict:
    """km annui, quote per tipo di strada e viaggio più lungo dalla settimana tipo (§9.12).

        km_week_k = Σ km_per_tratta · (2 se A/R) · volte_a_settimana · quota_k
        km_long_k = Σ km_per_tratta · (2 se A/R) · volte_l_anno · quota_k
        adt_km    = weeks_per_year · Σ km_week_k + Σ km_long_k
        alpha_k   = (weeks_per_year · km_week_k + km_long_k) / adt_km

    Con `km_underestimation` > 0 l'intervallo di adt_km va da adt_km a adt_km · (1 + km_underestimation);
    le quote non cambiano.
    """
    if not weeks_per_year > 0:
        raise ValueError("le settimane all'anno devono essere positive")
    if km_underestimation < 0:
        raise ValueError("la correzione dei km non può essere negativa")
    week = dict.fromkeys(ROAD_CLASSES, 0.0)
    long_ = dict.fromkeys(ROAD_CLASSES, 0.0)
    longest = 0.0
    day_km = dict.fromkeys(DAYS, 0.0)
    for i, t in enumerate(trips):
        shares = _check_shares(t.shares, f"viaggio {t.name or i + 1}")
        if t.km < 0 or t.weekly_times < 0:
            raise ValueError("km e volte a settimana non possono essere negativi")
        per_time = t.km * (2 if t.round_trip else 1)
        for k in ROAD_CLASSES:
            week[k] += per_time * t.weekly_times * shares[k]
        for d in t.days:
            if d not in DAYS:
                raise ValueError(f"giorno sconosciuto: {d}")
            day_km[d] += per_time
        if t.weekly_times > 0:
            longest = max(longest, t.km)
    for i, t in enumerate(long_trips):
        shares = _check_shares(t.shares, f"viaggio lungo {t.name or i + 1}")
        if t.km < 0 or t.times_per_year < 0:
            raise ValueError("km e volte all'anno non possono essere negativi")
        per_time = t.km * (2 if t.round_trip else 1)
        for k in ROAD_CLASSES:
            long_[k] += per_time * t.times_per_year * shares[k]
        if t.times_per_year > 0:
            longest = max(longest, t.km)
    annual = {k: weeks_per_year * week[k] + long_[k] for k in ROAD_CLASSES}
    adt_km = sum(annual.values())
    if adt_km <= 0:
        raise ValueError("la settimana descritta non ha chilometri")
    return {
        "adt_km": adt_km,
        "alpha_urban": annual["urban"] / adt_km,
        "alpha_extra": annual["extra"] / adt_km,
        "alpha_highway": annual["highway"] / adt_km,
        "longest_trip_km": longest,
        "week_km": week,
        "annual_km": annual,
        "day_km": day_km,
        "adt_km_range": (adt_km, adt_km * (1 + km_underestimation)),
    }


def audience_aggregate(guesses: Sequence[Mapping], d_star: Optional[float]) -> dict:
    """Riassunto della scommessa del pubblico: conteggio per opinione, mediana delle stime, stima più vicina a D*.

    Ogni risposta ha solo due valori: `opinion` ("si", "no", "non_so") e `km`.
    """
    counts = {"si": 0, "no": 0, "non_so": 0}
    kms = []
    for g in guesses:
        opinion = g.get("opinion")
        if opinion in counts:
            counts[opinion] += 1
        km = g.get("km")
        if isinstance(km, (int, float)) and km >= 0:
            kms.append(float(km))
    closest = None
    if kms and d_star is not None:
        best = min(kms, key=lambda k: abs(k - d_star))
        closest = {"km": best, "gap": abs(best - d_star)}
    return {"counts": counts, "n": len(guesses), "median_km": statistics.median(kms) if kms else None,
            "closest": closest}


def trips_from_dicts(trips: Iterable[Mapping]) -> list[Trip]:
    return [Trip(km=float(t.get("km", 0)), shares=t.get("shares") or {"urban": 1.0},
                 times_per_week=float(t.get("times_per_week", 0)), round_trip=bool(t.get("round_trip", True)),
                 days=tuple(t.get("days") or ()), name=str(t.get("name", ""))) for t in trips]


def long_trips_from_dicts(trips: Iterable[Mapping]) -> list[LongTrip]:
    return [LongTrip(km=float(t.get("km", 0)), times_per_year=float(t.get("times_per_year", 0)),
                     shares=t.get("shares") or {"highway": 1.0}, round_trip=bool(t.get("round_trip", True)),
                     name=str(t.get("name", ""))) for t in trips]
