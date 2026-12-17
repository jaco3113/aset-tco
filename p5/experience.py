"""Funzioni per l'esperienza a intervista (specifica v3, §9.5–§9.7).

Lo stato dell'intervista è un insieme piatto di variabili ("thermal.list_price", "common.fuel_price",
"common.adt_km", ...) con, per quelle incerte, un intervallo (min, base, max). Un `builder` trasforma le
variabili nei dataclass del modello. Tutte le funzioni sono pure e non dipendono dall'interfaccia.

Il verdetto confronta il costo annuo equivalente ai km dell'utente: Δ = TCO_E − TCO_T (< 0 → conviene
l'elettrica).
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field, replace
from typing import Callable, Mapping, Optional, Sequence

from .model import (
    ROAD_CLASSES,
    CommonParams,
    VehicleParams,
    annual_tco,
    breakeven,
    capital_cost,
    energy_per_km,
    fixed_costs,
    maintenance_split,
    purchase_price,
    sweep_alpha,
    variable_cost,
)

Builder = Callable[[Mapping[str, float]], tuple]

_VEHICLE_FIELDS = ("list_price", "registration_cost", "residual_value", "insurance", "road_tax",
                   "maintenance_per_km", "maintenance_fixed", "discount", "wallbox_cost", "incentive")
_COMMON_FIELDS = ("r", "T", "adt_km", "alpha_urban", "alpha_extra", "alpha_highway", "beta", "pv_share",
                  "fuel_price", "price_home", "price_public", "eta_home", "eta_public")


# ---------------------------------------------------------------------------
# Stato
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Range:
    min: float
    base: float
    max: float
    source: str = ""

    def __post_init__(self) -> None:
        if not self.min <= self.base <= self.max:
            raise ValueError(f"intervallo non valido: min {self.min}, base {self.base}, max {self.max}")


def flat_builder(values: Mapping[str, float]):
    """Builder standard: variabili "thermal.*", "electric.*", "common.*" → (termica, elettrica, comuni).

    I consumi sono "thermal.fe_urban", "thermal.fe_extra", "thermal.fe_highway" (idem per "electric.").
    Se manca "common.alpha_extra" vale 1 − urbano − autostrada (così la quota urbana si può far variare).
    """
    common = {k.split(".", 1)[1]: v for k, v in values.items() if k.startswith("common.")}
    if "alpha_extra" not in common:
        common["alpha_extra"] = 1.0 - common.get("alpha_urban", 0.0) - common.get("alpha_highway", 0.0)
        if -1e-9 < common["alpha_extra"] < 0:      # arrotondamento: tutto in città e autostrada
            common["alpha_extra"] = 0.0
    common.setdefault("alpha_highway", 0.0)
    if "T" in common:
        common["T"] = float(round(common["T"]))
    cars = []
    for kind, prefix in (("thermal", "thermal."), ("electric", "electric.")):
        raw = {k[len(prefix):]: v for k, v in values.items() if k.startswith(prefix)}
        fe = {c: raw.pop(f"fe_{c}") for c in ROAD_CLASSES if f"fe_{c}" in raw}
        road_tax = raw.pop("road_tax", 0.0)
        # A1: manutenzione da M_annua_rif, km_rif e q (comuni alle due auto)
        if "maintenance_annual_ref" in raw:
            fixed, per_km = maintenance_split(raw.pop("maintenance_annual_ref"),
                                              common.get("maintenance_km_ref", values.get("common.maintenance_km_ref")),
                                              common.get("maintenance_km_share", values.get("common.maintenance_km_share")))
            raw["maintenance_fixed"], raw["maintenance_per_km"] = fixed, per_km
        cars.append(VehicleParams(kind=kind, fe=fe, road_tax_schedule=road_tax,
                                  **{k: v for k, v in raw.items() if k in _VEHICLE_FIELDS}))
    return cars[0], cars[1], CommonParams(**{k: v for k, v in common.items() if k in _COMMON_FIELDS})


@dataclass(frozen=True)
class InterviewState:
    values: Mapping[str, float]                       # valori correnti (risposte dell'utente o base)
    ranges: Mapping[str, Range] = field(default_factory=dict)   # incertezza delle variabili
    answered: frozenset = frozenset()                 # variabili fissate dall'utente
    builder: Builder = flat_builder

    def build(self, overrides: Optional[Mapping[str, float]] = None):
        values = dict(self.values)
        values.update(overrides or {})
        return self.builder(values)

    def with_values(self, **updates) -> "InterviewState":
        values = dict(self.values)
        values.update({k.replace("__", "."): v for k, v in updates.items()})
        return replace(self, values=values)

    def answer(self, key: str, value: float) -> "InterviewState":
        values = dict(self.values)
        values[key] = value
        return replace(self, values=values, answered=self.answered | {key})


def delta(state: InterviewState, overrides: Optional[Mapping[str, float]] = None) -> float:
    """Δ = TCO_E − TCO_T in €/anno ai km dell'utente (negativo → conviene l'elettrica)."""
    thermal, electric, common = state.build(overrides)
    return annual_tco(electric, common) - annual_tco(thermal, common)


def winner(d: float) -> str:
    return "electric" if d < 0 else "thermal" if d > 0 else "equal"


# ---------------------------------------------------------------------------
# Confidenza (§9.5)
# ---------------------------------------------------------------------------

def confidence(state: InterviewState, n: int, seed: int) -> float:
    """Quota di `n` scenari in cui conviene la stessa auto del caso base.

    Le variabili già risposte restano fisse; le altre con un intervallo sono estratte da una
    triangolare (min, base, max), in ordine alfabetico di chiave: il risultato non dipende
    dall'ordine dei parametri e, con lo stesso `seed`, è riproducibile.
    Non è una probabilità statistica: è la quota di scenari plausibili in cui il verdetto non cambia.
    """
    if n < 1:
        raise ValueError("servono almeno un campione")
    base = winner(delta(state))
    uncertain = sorted(k for k, r in state.ranges.items() if k not in state.answered and r.max > r.min)
    if not uncertain:
        return 1.0
    rng = random.Random(seed)
    same = 0
    for _ in range(n):
        sample = {k: rng.triangular(state.ranges[k].min, state.ranges[k].max, state.ranges[k].base) for k in uncertain}
        try:
            same += winner(delta(state, sample)) == base
        except ValueError:
            pass        # combinazione non valida: conta come scenario in cui il verdetto non regge
    return same / n


def nel(number_text: str) -> str:
    """«nel 16%», ma «nell'84%», «nell'8%», «nell'11%»: articolo davanti a un numero che si legge con vocale."""
    head = number_text.split(",")[0].rstrip("%")
    vowel = head.startswith("8") or head in ("1", "11")
    return f"nell'{number_text}" if vowel else f"nel {number_text}"


def scenario_samples(state: InterviewState, n: int, seed: int) -> list[dict]:
    """Gli `n` scenari di `confidence`: stesse variabili incerte, stesso ordine di estrazione, stesso seme.

    Senza variabili incerte ogni scenario è vuoto (tutti i valori restano quelli correnti).
    """
    if n < 1:
        raise ValueError("servono almeno un campione")
    uncertain = sorted(k for k, r in state.ranges.items() if k not in state.answered and r.max > r.min)
    rng = random.Random(seed)
    return [{k: rng.triangular(state.ranges[k].min, state.ranges[k].max, state.ranges[k].base) for k in uncertain}
            for _ in range(n)]


def monte_carlo_cloud(state: InterviewState, n: int, seed: int) -> list[dict]:
    """Campioni per la «nuvola di scenari»: Δ e D* di ciascuno (stesse regole di `confidence`)."""
    uncertain = sorted(k for k, r in state.ranges.items() if k not in state.answered and r.max > r.min)
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        sample = {k: rng.triangular(state.ranges[k].min, state.ranges[k].max, state.ranges[k].base) for k in uncertain}
        try:
            thermal, electric, common = state.build(sample)
        except ValueError:
            continue
        be = breakeven(thermal, electric, common)
        out.append({"delta": annual_tco(electric, common) - annual_tco(thermal, common), "d_star": be.d_star})
    return out


# ---------------------------------------------------------------------------
# Domanda successiva (§9.7)
# ---------------------------------------------------------------------------

def next_question(state: InterviewState, candidates: Sequence[str]) -> Optional[str]:
    """Tra le domande adattive non ancora risposte, quella che fa oscillare di più il verdetto.

    Per ogni candidata: |Δ(max) − Δ(min)| con gli altri valori correnti. A parità vince l'ordine
    di `candidates` (quello dichiarato nei parametri). None se non resta nulla da chiedere.
    """
    best, best_swing = None, -1.0
    for key in candidates:
        if key in state.answered or key not in state.ranges:
            continue
        r = state.ranges[key]
        try:
            swing = abs(delta(state, {key: r.max}) - delta(state, {key: r.min}))
        except ValueError:
            continue
        if swing > best_swing + 1e-9:
            best, best_swing = key, swing
    return best


# ---------------------------------------------------------------------------
# Ribalta il verdetto (§9.7)
# ---------------------------------------------------------------------------

FLIP_PARAMS = ("common.fuel_price", "electric.discount", "electric.incentive", "common.adt_km",
               "thermal.residual_value", "electric.residual_value")


def flip_requirement(state: InterviewState, param: str) -> Optional[float]:
    """Valore di `param` a cui Δ si annulla (il verdetto cambia), o None se non esiste.

    Δ è lineare in carburante, sconto, incentivo e km annui: la soluzione è chiusa. Per i km annui
    coincide con il pareggio D*. None anche quando il valore richiesto non è fisicamente possibile
    (negativo, o sconto/incentivo oltre il prezzo).
    """
    if param not in FLIP_PARAMS:
        raise ValueError(f"parametro non previsto per il puzzle: {param}")
    if param == "common.adt_km":
        thermal, electric, common = state.build()
        be = breakeven(thermal, electric, common)
        return be.d_star if be.status in ("ev_cheaper_above", "ev_cheaper_below") else None
    x0 = state.values.get(param, 0.0)
    x1 = x0 + 1.0
    d0, d1 = delta(state, {param: x0}), delta(state, {param: x1})
    slope = d1 - d0
    if abs(slope) < 1e-12:
        return None
    root = x0 - d0 / slope
    if root < 0:
        return None
    if param.endswith(".residual_value"):
        car = param.split(".")[0]
        if root > state.values.get(f"{car}.list_price", math.inf):
            return None   # un valore residuo sopra il prezzo non è possibile
    if param in ("electric.discount", "electric.incentive"):
        price = state.values.get("electric.list_price", math.inf)
        other = "electric.incentive" if param == "electric.discount" else "electric.discount"
        if root + state.values.get(other, 0.0) > price:
            return None
    return root


# ---------------------------------------------------------------------------
# Costo cumulato e gara (§9.4)
# ---------------------------------------------------------------------------

def _initial_outlay(vehicle: VehicleParams, common: CommonParams) -> float:
    return purchase_price(vehicle, common) - vehicle.incentive


def _yearly_running(vehicle: VehicleParams, common: CommonParams, year: int) -> float:
    schedule = vehicle.road_tax_schedule
    if isinstance(schedule, (int, float)):
        tax = float(schedule)
    else:
        values = list(schedule)
        tax = values[min(year, len(values)) - 1]
    km = common.adt_km
    return (vehicle.insurance + tax + energy_per_km(vehicle, common) * km
            + vehicle.maintenance_fixed + vehicle.maintenance_per_km * km)


def cumulative_cost(state: InterviewState, months: int, search_limit_months: int = 1200) -> dict:
    """Esborso cumulato mese per mese, senza sconto finanziario né valore residuo.

    Restituisce le due serie (mese 0…months), il mese del sorpasso «di cassa» dell'elettrica
    (anche oltre `months`, fino a `search_limit_months`) e `net_at_horizon`, che sottrae il valore
    residuo a fine orizzonte (T anni). Il sorpasso di cassa non coincide con D*, che usa l'annualità.
    """
    thermal, electric, common = state.build()
    horizon_months = int(round(common.T * 12))

    def series(vehicle, last):
        out, total = [], _initial_outlay(vehicle, common)
        out.append(total)
        for m in range(1, last + 1):
            year = (m - 1) // 12 + 1
            total += _yearly_running(vehicle, common, year) / 12
            out.append(total)
        return out

    t_series, e_series = series(thermal, months), series(electric, months)
    t_long, e_long = series(thermal, search_limit_months), series(electric, search_limit_months)
    crossover = next((m for m in range(search_limit_months + 1) if e_long[m] <= t_long[m]), None)
    net = {}
    for key, vehicle in (("thermal", thermal), ("electric", electric)):
        running = sum(_yearly_running(vehicle, common, y) for y in range(1, int(round(common.T)) + 1))
        net[key] = _initial_outlay(vehicle, common) + running - vehicle.residual_value
    return {
        "months": list(range(months + 1)),
        "thermal": t_series,
        "electric": e_series,
        "initial": {"thermal": t_series[0], "electric": e_series[0]},
        "annual_running": {"thermal": _yearly_running(thermal, common, 1),
                           "electric": _yearly_running(electric, common, 1)},
        "crossover_month": crossover,
        "crossover_within_horizon": crossover is not None and crossover <= horizon_months,
        "horizon_months": horizon_months,
        "net_at_horizon": net,
    }


# ---------------------------------------------------------------------------
# Volta e avanzamento (§9.5)
# ---------------------------------------------------------------------------

def volta_mood(conf: float, thresholds: Mapping[str, float], bet_gap: Optional[float] = None,
               final: bool = False) -> str:
    """Stato di Volta: incerto, pensa, sicuro; sorpreso se la scommessa è lontana; festa alla fine."""
    if final:
        return "festa"
    if bet_gap is not None and bet_gap > thresholds["gap_surprise"]:
        return "sorpreso"
    if conf < thresholds["volta_low"]:
        return "incerto"
    if conf < thresholds["volta_high"]:
        return "pensa"
    return "sicuro"


def bet_gap(bet_km: Optional[float], d_star: Optional[float]) -> Optional[float]:
    """Distanza relativa tra il pareggio scommesso e quello calcolato: |bet − D*| / D*."""
    if bet_km is None or d_star is None or d_star <= 0:
        return None
    return abs(bet_km - d_star) / d_star


STAGES = ("Auto", "Km", "Strade", "Ricarica", "Luogo", "Anni", "Dettagli", "Verdetto")


def progress(previous_max: int, current: int, conf: float, robust_threshold: float) -> dict:
    """Barra di avanzamento: non arretra; salta al Verdetto quando la confidenza è sopra soglia."""
    verdict = len(STAGES) - 1
    reached = max(previous_max, current)
    jumped = conf >= robust_threshold and reached < verdict
    if conf >= robust_threshold:
        reached = verdict
    return {"index": reached, "stage": STAGES[reached], "fraction": reached / verdict, "jumped": jumped}


# ---------------------------------------------------------------------------
# Fattore di temperatura (§5.6), usato dal racconto
# ---------------------------------------------------------------------------

def temperature_factor(cold_ratio: float, monthly_temps: Sequence[float], hot_factor: float,
                       month_weights: Optional[Sequence[float]] = None,
                       mild_temp: float = 23.0, cold_temp: float = -10.0, hot_temp: float = 35.0) -> float:
    """g_k = Σ_m w_m · g_k(T_m), lineare tra 23 °C e −10 °C (rapporto freddo/mite) e tra 23 °C e 35 °C (H).

    Le temperature di ancoraggio sono quelle delle misure del catalogo (EV Database) e dello studio
    sul caldo: sono argomenti, con i valori della specifica come predefiniti.
    """
    if len(monthly_temps) != 12:
        raise ValueError("servono 12 temperature mensili")
    weights = month_weights or [1 / 12] * 12
    if len(weights) != 12 or abs(sum(weights) - 1) > 1e-9:
        raise ValueError("servono 12 pesi mensili che sommano a 1")
    total = 0.0
    for t, w in zip(monthly_temps, weights):
        if t <= mild_temp:
            g = 1 + (cold_ratio - 1) * min(1.0, (mild_temp - t) / (mild_temp - cold_temp))
        else:
            g = 1 + (hot_factor - 1) * min(1.0, (t - mild_temp) / (hot_temp - mild_temp))
        total += w * g
    return total


# ---------------------------------------------------------------------------
# Racconto «Come è stato calcolato» (§9.6)
# ---------------------------------------------------------------------------

HYPOTHESES = (
    "Prezzi e tariffe costanti nel tempo.",
    "Costi operativi costanti negli anni, tranne il bollo.",
    "L'assicurazione non dipende dai km; la manutenzione è un costo per km, uguale su ogni tipo di strada.",
    "Il valore residuo non dipende dai km percorsi: è un limite dichiarato del modello.",
    "Il bollo di ogni anno è attualizzato e ripartito sugli anni come il capitale.",
    "La quota di ricarica a casa è una quota dell'energia che entra nella batteria, non dei km.",
    "I correttivi per tipo di strada e per temperatura non sono ancora calibrati su misure.",
    "Il fattore di temperatura è lineare tra i punti di ancoraggio; la termica non ne ha.",
    "Il consumo extraurbano dell'elettrica è un'interpolazione tra città e 110 km/h.",
    "Il fotovoltaico azzera il costo dell'energia autoconsumata.",
)


def _it(v: float, digits: int = 0, sign: bool = False) -> str:
    """Numero in formato italiano (1.234,5), per i testi del racconto."""
    text = f"{abs(v):,.{digits}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if v < 0:
        return "−" + text
    return ("+" if sign and v > 0 else "") + text


_STORY_LABELS = {
    "common.fuel_price": "prezzo del carburante", "common.price_home": "elettricità a casa",
    "common.price_public": "ricarica pubblica", "common.eta_home": "rendimento a casa",
    "common.eta_public": "rendimento pubblico", "common.r": "tasso di sconto", "common.adt_km": "km annui",
    "common.alpha_urban": "quota in città", "common.alpha_highway": "quota in autostrada", "common.beta": "ricarica a casa",
    "common.pv_share": "fotovoltaico", "electric.incentive": "incentivo", "electric.wallbox_cost": "wallbox",
    "electric.fe_extra": "consumo extraurbano dell'elettrica",
    "common.maintenance_km_share": "quota della manutenzione che dipende dai km",
    "common.maintenance_km_ref": "km di riferimento della manutenzione", "common.T": "anni di possesso",
}


def _label(key: str) -> str:
    if key in _STORY_LABELS:
        return _STORY_LABELS[key]
    car, _, name = key.partition(".")
    names = {"insurance": "assicurazione", "road_tax": "bollo", "maintenance_per_km": "manutenzione", "maintenance_annual_ref": "manutenzione annua",
             "residual_value": "valore residuo", "registration_cost": "immatricolazione", "list_price": "prezzo",
             "discount": "sconto", "fe_urban": "consumo in città", "fe_extra": "consumo extraurbano",
             "fe_highway": "consumo in autostrada", "maintenance_fixed": "manutenzione fissa"}
    who = {"thermal": "della termica", "electric": "dell'elettrica"}.get(car, "")
    return f"{names.get(name, name)} {who}".strip()


def _lines(thermal, electric, common, km_max: float) -> dict:
    out = {}
    for key, v in (("thermal", thermal), ("electric", electric)):
        f, c = fixed_costs(v, common), variable_cost(v, common)
        out[key] = {"F": f, "c": c, "points": [[0.0, f], [km_max, f + c * km_max]]}
    return out


def export_story_json(state: InterviewState, seed: int = 1, samples: int = 300,
                      monthly_temps: Optional[Sequence[float]] = None, cold_ratio: Optional[float] = None,
                      hot_factor: Optional[float] = None, incentive_example: Optional[float] = None,
                      verified_keys: Sequence[str] = (), extra_ranges: Optional[Mapping[str, Range]] = None,
                      thresholds: Optional[Mapping[str, float]] = None, sources: Optional[Mapping[str, str]] = None) -> dict:
    """Dati per la pagina a scroll: 13 passi con id, testo, grafico (tipo e serie) e qualità del dato.

    Rispetto alla §9.6 (11 passi) la lista del 4/12 (C1) aggiunge il costo cumulato e «cosa cambierebbe
    il verdetto»; le ipotesi restano l'ultimo passo.

    Ogni numero viene dal modello. `data_quality` è "esempio" quando il passo usa parametri non
    verificati (non in `verified_keys`), "dato" altrimenti.
    """
    thermal, electric, common = state.build()
    be = breakeven(thermal, electric, common)
    km = common.adt_km
    km_max = max(km * 2, (be.d_star or 0) * 1.5, 20000.0)
    lines = _lines(thermal, electric, common, km_max)
    d = annual_tco(electric, common) - annual_tco(thermal, common)
    quality = "dato" if verified_keys and all(k in verified_keys for k in state.values) else "esempio"

    def step(i, sid, text, chart, q=quality):
        return {"step": i, "id": sid, "text": text, "chart": chart, "data_quality": q}

    steps = [
        step(1, "thermal_line", f"La termica parte da {_it(lines['thermal']['F'])} €/anno di costi fissi e aggiunge "
             f"{_it(lines['thermal']['c'], 3)} € per ogni km.", {"type": "lines", "series": {"thermal": lines["thermal"]}}),
        step(2, "electric_line", f"L'elettrica parte {'più in alto' if lines['electric']['F'] > lines['thermal']['F'] else 'più in basso'}, {_it(lines['electric']['F'])} €/anno, "
             f"e sale di {_it(lines['electric']['c'], 3)} €/km.", {"type": "lines", "series": lines}),
        step(3, "breakeven", breakeven_sentence(be.status, be.d_star),
             {"type": "lines", "series": lines, "d_star": be.d_star, "status": be.status}),
        step(4, "you_are_here", f"Con {_it(km)} km/anno la differenza (elettrica − termica) è {_it(d, sign=True)} €/anno: conviene "
             f"{'l elettrica' if d < 0 else 'la termica' if d > 0 else 'indifferentemente'}.".replace("l elettrica", "l'elettrica"),
             {"type": "lines", "series": lines, "d_star": be.d_star, "user_km": km, "delta": d}),
    ]

    inc = incentive_example if incentive_example is not None else (
        state.ranges["electric.incentive"].max if "electric.incentive" in state.ranges else None)
    if inc:
        t2, e2, c2 = state.build({"electric.incentive": inc})
        be2 = breakeven(t2, e2, c2)
        steps.append(step(5, "incentive", f"Con un incentivo di {_it(inc)} € la retta dell'elettrica scende di "
                          f"{_it(capital_cost(e2, c2).incentive_annual)} €/anno e il pareggio va a "
                          + (f"{_it(be2.d_star)} km/anno." if be2.d_star is not None else "nessun valore."),
                          {"type": "lines", "series": _lines(t2, e2, c2, km_max), "d_star": be2.d_star,
                           "incentive": inc}))
    else:
        steps.append(step(5, "incentive", "Nessun incentivo da provare: l'intervallo dell'incentivo non è definito.",
                          {"type": "lines", "series": lines}, "esempio"))

    if monthly_temps is not None and cold_ratio is not None and hot_factor is not None:
        monthly = [temperature_factor(cold_ratio, [t] * 12, hot_factor) for t in monthly_temps]
        g = temperature_factor(cold_ratio, monthly_temps, hot_factor)
        base_kwh = sum(common.alphas[k] * electric.fe[k] for k in ROAD_CLASSES)
        tf = {k: g for k in ROAD_CLASSES}
        be_season = breakeven(thermal, electric, common, temperature_factors=tf)
        steps.append(step(6, "season", f"Con le temperature del tuo comune il consumo medio dell'elettrica aumenta "
                          f"del {_it((g - 1) * 100)}%; il pareggio diventa "
                          + (f"{_it(be_season.d_star)} km/anno." if be_season.d_star is not None else "assente."),
                          {"type": "monthly", "series": {"factor": monthly, "kwh_100km": [base_kwh * m for m in monthly]},
                           "g": g, "d_star": be_season.d_star}))
    else:
        steps.append(step(6, "season", "Le temperature mensili del comune non sono ancora disponibili: "
                          "la stagione non è considerata.", {"type": "monthly", "series": {}}, "esempio"))

    sv = scenario_band(state)
    steps.append(step(7, "scenarios", f"Nei tre scenari la differenza va da {_it(sv['favourable'], sign=True)} a "
                      f"{_it(sv['unfavourable'], sign=True)} €/anno: {sv['verdict_text']}.",
                      {"type": "band", "series": sv}))

    tornado = sensitivity_d_star(state, extra_ranges)
    top = tornado[:5]
    steps.append(step(8, "tornado", "I parametri che spostano di più il pareggio: "
                      + ", ".join(f"{_label(r['key'])} ({_it(r['impact'])} km)" for r in top) + "." if top
                      else "Nessun parametro con intervallo sposta il pareggio.",
                      {"type": "tornado", "series": tornado}))

    curve = sweep_alpha(thermal, electric, common, 21)
    steps.append(step(9, "alpha", "Più strade di città, pareggio più basso: l'elettrica consuma meno in città.",
                      {"type": "alpha", "series": curve}))

    cloud = monte_carlo_cloud(state, samples, seed)
    conf = confidence(state, samples, seed)
    pct = conf * 100
    why = confidence_explanation(state, conf, thresholds or {"volta_high": 0.6})
    base_car, other_car = ("l'elettrica", "la termica") if d < 0 else ("la termica", "l'elettrica")
    cloud_text = (f"Conviene {base_car} {nel(_it(pct) + '%')} degli scenari che considero plausibili. " if conf >= 0.5 else
                  f"Con i valori base conviene {base_car}, ma solo {nel(_it(pct) + '%')} degli scenari plausibili: "
                  f"negli altri vince {other_car}. ")
    steps.append(step(10, "cloud", cloud_text + why,
                      {"type": "cloud", "series": cloud, "confidence": conf,
                       "drivers": confidence_drivers(state)[:5]}))

    months = int(round(common.T)) * 12
    cum = cumulative_cost(state, months)
    cross = cum["crossover_month"]
    cash_ev = cum["electric"][-1] < cum["thermal"][-1]
    cum_text = cumulative_sentence(cum, months)
    if cash_ev != (d < 0) and d != 0:
        cum_text += " Il verdetto è diverso perché conta anche il valore residuo e l'attualizzazione."
    steps.append(step(11, "cumulative", cum_text,
                      {"type": "cumulative", "series": {k: cum[k] for k in ("months", "thermal", "electric")},
                       "crossover_month": cross, "within_horizon": cum["crossover_within_horizon"]}))

    flips = {p: {"current": state.values.get(p), "flip": flip_requirement(state, p)} for p in FLIP_PARAMS}
    possible = [(p, f) for p, f in flips.items() if f["flip"] is not None]
    steps.append(step(12, "flip", "Cosa cambierebbe il verdetto, una cosa alla volta: "
                      + "; ".join(f"{_label(p)} a {_it(f['flip'], 3 if abs(f['flip']) < 10 else 0)} {_FLIP_UNITS.get(p, '€')}".rstrip()
                                  for p, f in possible) + "."
                      if possible else "Nessun singolo valore possibile cambia il verdetto.",
                      {"type": "flip", "series": flips}))

    used = sorted({(sources or {}).get(k) or (state.ranges[k].source if k in state.ranges else "") for k in state.values} - {""})
    steps.append(step(13, "hypotheses", "Ipotesi del modello e fonti dei parametri.",
                      {"type": "list", "series": {"hypotheses": list(HYPOTHESES), "sources": used}}))
    return {"steps": steps, "summary": {"delta": d, "d_star": be.d_star, "status": be.status, "confidence": conf,
                                        "samples": samples, "seed": seed}}


# ---------------------------------------------------------------------------
# Scenari e sensibilità sullo stato dell'intervista (§10.4–§10.5)
# ---------------------------------------------------------------------------

def scenario_band(state: InterviewState) -> dict:
    """Δ negli scenari favorevole, base e sfavorevole all'elettrica (variabili non risposte al min o max)."""
    fav, unfav = {}, {}
    for key, r in sorted(state.ranges.items()):
        if key in state.answered or r.max == r.min:
            continue
        try:
            lo, hi = delta(state, {key: r.min}), delta(state, {key: r.max})
        except ValueError:
            continue
        if lo == hi:
            continue
        good, bad = (r.min, r.max) if lo < hi else (r.max, r.min)
        fav[key], unfav[key] = good, bad
    d_fav, d_base, d_unfav = delta(state, fav), delta(state, {}), delta(state, unfav)
    if d_fav < 0 and d_base < 0 and d_unfav < 0:
        text = "l'elettrica conviene in tutti gli scenari"
    elif d_fav > 0 and d_base > 0 and d_unfav > 0:
        text = "la termica conviene in tutti gli scenari"
    else:
        text = "dipende dagli scenari"
    return {"favourable": d_fav, "base": d_base, "unfavourable": d_unfav, "verdict_text": text}


def sensitivity_d_star(state: InterviewState, extra_ranges: Optional[Mapping[str, Range]] = None) -> list[dict]:
    """Spostamento di D* portando ogni variabile con intervallo al min e al max (tornado), per impatto.

    `extra_ranges` aggiunge intervalli usati solo come scenari di sensibilità (C4: durata 4–10 anni,
    tasso 0–6%), anche per variabili a cui l'utente ha risposto.
    """
    thermal, electric, common = state.build()
    base = breakeven(thermal, electric, common).d_star
    rows = []
    all_ranges = dict(state.ranges)
    all_ranges.update(extra_ranges or {})
    for key, r in sorted(all_ranges.items()):
        if r.max == r.min or base is None:
            continue
        shifts = []
        for value in (r.min, r.max):
            try:
                t, e, c = state.build({key: value})
                d = breakeven(t, e, c).d_star
            except ValueError:
                d = None
            shifts.append(None if d is None else d - base)
        finite = [abs(s) for s in shifts if s is not None]
        rows.append({"key": key, "low_shift": shifts[0], "high_shift": shifts[1],
                     "impact": max(finite) if finite else 0.0})
    rows.sort(key=lambda row: -row["impact"])
    return rows


def confidence_display(state: InterviewState, n: int, seed: int, example_keys=()) -> Optional[dict]:
    """Confidenza da mostrare (§9.15): None se nessun parametro del verdetto ha un intervallo.

    Altrimenti {"value": confidenza, "example": True se un parametro usato è un valore di esempio}.
    """
    has_range = any(r.max > r.min for k, r in state.ranges.items() if k not in state.answered)
    if not has_range:
        return None
    return {"value": confidence(state, n, seed), "example": any(k in state.values for k in example_keys)}


def residual_sensitivity(state: InterviewState, share: float) -> dict:
    """A4: il verdetto è sensibile al valore residuo se basta cambiarlo di meno di `share` per ribaltarlo.

    Il valore residuo non dipende dai km (limite dichiarato): quando conta, il risultato lo deve dire.
    """
    out = {}
    for car in ("thermal", "electric"):
        key = f"{car}.residual_value"
        current = state.values.get(key)
        flip = flip_requirement(state, key) if current else None
        change = abs(flip - current) / current if (flip is not None and current) else None
        out[car] = {"current": current, "flip": flip, "change": change}
    out["sensitive"] = any(v["change"] is not None and v["change"] <= share for v in (out["thermal"], out["electric"]))
    return out


def confidence_drivers(state: InterviewState) -> list[dict]:
    """B3: i dati ancora incerti (non risposti, con intervallo) ordinati per quanto spostano Δ.

    Per ognuno: escursione |Δ(max) − Δ(min)| e se ai due estremi il vincitore cambia.
    """
    rows = []
    for key, r in sorted(state.ranges.items()):
        if key in state.answered or r.max == r.min:
            continue
        try:
            lo, hi = delta(state, {key: r.min}), delta(state, {key: r.max})
        except ValueError:
            continue
        rows.append({"key": key, "swing": abs(hi - lo), "flips": (lo < 0) != (hi < 0)})
    rows.sort(key=lambda x: -x["swing"])
    return rows


def confidence_explanation(state: InterviewState, conf: Optional[float], thresholds: Mapping[str, float],
                           next_label: Optional[str] = None) -> str:
    """B3: una frase su cosa rende alta la confidenza, o su cosa manca e quale domanda la alza di più."""
    drivers = confidence_drivers(state)
    if conf is None or not drivers:
        return "Ancora nessuna incertezza dichiarata: i dati usati sono tutti fissati."
    names = [_label(d["key"]) for d in drivers[:2]]
    joined = " e ".join(names)
    if conf >= thresholds["volta_high"]:
        if not any(d["flips"] for d in drivers):
            return (f"È alta perché nessun dato ancora incerto, nemmeno {joined}, basta da solo a cambiare il verdetto.")
        return (f"È alta perché il verdetto cambia solo in pochi scenari: i dati incerti che pesano di più sono {joined}.")
    text = f"Manca soprattutto {names[0]}: è il dato incerto che sposta di più il risultato."
    if next_label:
        text += f" La prossima domanda, su {next_label}, è quella che la alza di più."
    return text


def breakeven_sentence(status: str, d_star: Optional[float]) -> str:
    """C2: una frase per ciascuno dei cinque stati del pareggio (§5.3)."""
    if status == "ev_cheaper_above":
        return f"Le rette si incrociano a D* = {_it(d_star)} km/anno: sopra conviene l'elettrica, sotto la termica."
    if status == "ev_cheaper_below":
        return f"Le rette si incrociano a D* = {_it(d_star)} km/anno: sotto conviene l'elettrica, sopra la termica."
    if status == "ev_always_cheaper":
        return "Le rette non si incrociano: l'elettrica costa meno a ogni percorrenza, sia di costi fissi sia per km."
    if status == "ev_never_cheaper":
        return "Le rette non si incrociano: la termica costa meno a ogni percorrenza, sia di costi fissi sia per km."
    if status == "equal":
        return "Le due rette coincidono: le auto costano uguale a ogni percorrenza."
    raise ValueError(f"stato del pareggio sconosciuto: {status}")


_FLIP_UNITS = {"common.fuel_price": "€/l", "common.price_home": "€/kWh", "common.price_public": "€/kWh",
               "common.adt_km": "km/anno", "common.beta": "", "common.alpha_urban": ""}


def cumulative_sentence(cum: dict, months: int) -> str:
    """C1: frase del costo cumulato (cassa, senza attualizzazione né valore residuo)."""
    t, e = cum["thermal"], cum["electric"]
    start = ("l'elettrica costa di più all'acquisto" if e[0] > t[0] else "l'elettrica costa meno già all'acquisto"
             if e[0] < t[0] else "all'acquisto costano uguale")
    head = "Spesa cumulata mese per mese, senza attualizzazione né valore residuo: " + start
    cross = cum["crossover_month"]
    if e[0] > t[0]:
        if cross is not None and cum["crossover_within_horizon"]:
            return f"{head} e la recupera al mese {cross}."
        if cross is not None:
            return f"{head} e la recupererebbe al mese {cross}, dopo i {months} mesi di possesso."
        return f"{head} e non la recupera."
    if e[-1] <= t[-1]:
        return f"{head} e resta sotto per tutti i {months} mesi."
    over = next(m for m in range(len(e)) if e[m] > t[m])
    return f"{head}, ma dal mese {over} la termica ha speso meno."


def energy_range(state: InterviewState, n: int, seed: int) -> dict:
    """File del 16/12, fase 4: intervallo della spesa annua di energia sugli stessi `n` scenari della confidenza
    (stesse variabili incerte, stesso seme) più il caso base. Minimo e massimo, senza soglie nuove."""
    from p5.model import breakdown
    vals: dict = {"thermal": [], "electric": []}
    for sample in [{}] + scenario_samples(state, n, seed):   # {} = caso base: l'intervallo lo contiene sempre
        try:
            thermal, electric, common = state.build(sample)
            vals["thermal"].append(breakdown(thermal, common)["energy"])
            vals["electric"].append(breakdown(electric, common)["energy"])
        except ValueError:
            continue
    return {k: {"min": min(v), "max": max(v)} if v else None for k, v in vals.items()}
