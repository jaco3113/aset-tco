"""Rischio in euro (richiesta del 13/12, §1.1): rimpianto atteso e valore dell'informazione.

La confidenza dice in quanti scenari il verdetto regge, ma non quanto costa sbagliare. Qui si usano gli
stessi scenari della confidenza (stesse variabili incerte, stessa triangolare, stesso seme) e per
ognuno si guarda quanto si spende in più rispetto all'auto che in quello scenario costa meno.

    costo_j(s)       = costo annuo dell'auto j nello scenario s                 [€/anno]
    scelta           = auto con il costo medio più basso sugli scenari
    rimpianto(s)     = costo_scelta(s) − min_j costo_j(s)                       (≥ 0)
    rimpianto atteso = media dei rimpianti                                       (= EVPI)
    EVPPI_p          = min_j E[costo_j] − E_p[ min_j E[costo_j | p] ]           (≥ 0, ≤ EVPI)

EVPPI_p è quanto varrebbe sapere con certezza il parametro p. È approssimato sugli stessi campioni:
si ordinano gli scenari per valore di p e si dividono in `bins` gruppi di uguale numerosità (intervalli
di quantili); dentro ogni gruppo il valore di p è considerato noto. Con pochi campioni per gruppo la
stima tende a essere un po' più alta del vero (rumore): è un'approssimazione dichiarata.

Tutte le funzioni sono pure: nessun numero è scritto qui, percentile e numero di gruppi arrivano da
chi chiama (in `data/parameters.yaml`: experience.regret_percentile, experience.evppi_bins).
"""
from __future__ import annotations

import math
from typing import Mapping, Optional, Sequence

from .experience import InterviewState, nel, scenario_samples
from .model import annual_tco

CARS = ("thermal", "electric")
_TOL = 1e-9


def percentile(values: Sequence[float], q: float) -> float:
    """Percentile q (tra 0 e 1) con interpolazione lineare tra i ranghi vicini (come numpy, metodo «linear»)."""
    if not values:
        raise ValueError("servono valori per il percentile")
    if not 0 <= q <= 1:
        raise ValueError(f"il percentile deve essere tra 0 e 1 (ricevuto {q})")
    xs = sorted(values)
    pos = (len(xs) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def _check(costs: Mapping[str, Sequence[float]]) -> tuple[list[str], int]:
    cars = sorted(costs)
    if len(cars) < 2:
        raise ValueError("servono almeno due auto")
    lengths = {len(costs[j]) for j in cars}
    if len(lengths) != 1 or 0 in lengths:
        raise ValueError("ogni auto deve avere lo stesso numero, non nullo, di scenari")
    return cars, lengths.pop()


def regret_from_costs(costs: Mapping[str, Sequence[float]], q: float) -> dict:
    """Rimpianto dai costi per scenario: {auto: [costo nello scenario 1, 2, …]}.

    `chosen` è l'auto con il costo medio più basso (a parità, la prima in ordine alfabetico).
    Per ogni auto anche: quota di scenari in cui è la migliore, rimpianto medio e rimpianto medio
    negli scenari in cui non è la migliore.
    """
    cars, n = _check(costs)
    means = {j: sum(costs[j]) / n for j in cars}
    chosen = min(cars, key=lambda j: (means[j], j))
    best = [min(costs[j][s] for j in cars) for s in range(n)]
    per_car = {}
    for j in cars:
        regret = [costs[j][s] - best[s] for s in range(n)]
        worse = [r for r in regret if r > _TOL]
        per_car[j] = {"mean_cost": means[j], "expected_regret": sum(regret) / n,
                      "p_best": 1 - len(worse) / n, "extra_when_not_best": sum(worse) / len(worse) if worse else 0.0,
                      "regret_percentile": percentile(regret, q)}
    c = per_car[chosen]
    return {"chosen": chosen, "expected_regret": c["expected_regret"], "regret_p90": c["regret_percentile"],
            "p_chosen_best": c["p_best"], "percentile": q, "n": n, "per_car": per_car}


def evppi_from_costs(costs: Mapping[str, Sequence[float]], values: Sequence[float], bins: int) -> float:
    """EVPPI di un parametro: `values[s]` è il suo valore nello scenario s (intervalli di quantili)."""
    cars, n = _check(costs)
    if len(values) != n:
        raise ValueError("serve un valore del parametro per ogni scenario")
    if bins < 1:
        raise ValueError("serve almeno un gruppo")
    bins = min(bins, n)
    order = sorted(range(n), key=lambda s: (values[s], s))
    prior = min(sum(costs[j]) / n for j in cars)
    known, start = 0.0, 0
    for b in range(bins):
        size = n // bins + (1 if b < n % bins else 0)
        group = order[start:start + size]
        start += size
        known += size / n * min(sum(costs[j][s] for s in group) / size for j in cars)
    return max(0.0, prior - known)


def scenario_costs(state: InterviewState, n: int, seed: int) -> tuple[dict, list[dict], int]:
    """Costo annuo delle due auto negli scenari della confidenza; gli scenari non validi sono scartati."""
    costs = {j: [] for j in CARS}
    kept, invalid = [], 0
    for sample in scenario_samples(state, n, seed):
        try:
            thermal, electric, common = state.build(sample)
            t, e = annual_tco(thermal, common), annual_tco(electric, common)
        except ValueError:
            invalid += 1
            continue
        costs["thermal"].append(t)
        costs["electric"].append(e)
        kept.append(sample)
    return costs, kept, invalid


def regret_summary(state: InterviewState, n: int, seed: int, q: float) -> Optional[dict]:
    """Rimpianto sugli scenari della confidenza; None se nessuno scenario è valido."""
    costs, _, invalid = scenario_costs(state, n, seed)
    if not costs["thermal"]:
        return None
    out = regret_from_costs(costs, q)
    out["invalid"] = invalid
    return out


def value_of_information(state: InterviewState, n: int, seed: int, bins: int) -> list[dict]:
    """EVPPI di ogni variabile incerta, dalla più alla meno preziosa da conoscere."""
    costs, samples, _ = scenario_costs(state, n, seed)
    if not samples:
        return []
    rows = [{"key": k, "evppi": evppi_from_costs(costs, [s[k] for s in samples], bins)} for k in sorted(samples[0])]
    rows.sort(key=lambda r: (-r["evppi"], r["key"]))
    return rows


_NAMES = {"thermal": "la termica", "electric": "l'elettrica"}
_OF = {"thermal": "della termica", "electric": "dell'elettrica"}


def _eur(v: float) -> str:
    return f"{v:,.0f}".replace(",", ".")


def risk_sentence(summary: Optional[dict], verdict: str) -> str:
    """Frase per l'interfaccia: quanto si rischia scegliendo l'auto del verdetto."""
    if summary is None or verdict not in CARS:
        return ""
    car = summary["per_car"][verdict]
    other = _OF["electric" if verdict == "thermal" else "thermal"]
    lose = 1 - car["p_best"]
    if lose <= _TOL:
        text = f"Se scegli {_NAMES[verdict]}, in nessuno scenario spenderesti più {other}."
    else:
        text = (f"Se scegli {_NAMES[verdict]}, {nel(f"{lose * 100:.0f}%")} degli scenari spenderesti in media "
                f"{_eur(car['extra_when_not_best'])} €/anno in più {other}.")
    if summary["chosen"] != verdict:
        text += (f" In media sugli scenari costa meno {_NAMES[summary['chosen']]}: il verdetto usa i valori più "
                 "probabili, la media pesa anche quelli meno probabili.")
    return text
