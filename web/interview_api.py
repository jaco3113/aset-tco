"""API dell'intervista con Volta (specifica v3, §9). Tutti i numeri vengono dal modello."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional

import yaml
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from p5.analysis import winter_feasibility
from p5.catalog import load_catalog, road_class_consumption
from p5.configurator import load_profiles, merge_parameters
from p5.experience import (
    HYPOTHESES,
    Range,
    _label,
    STAGES,
    bet_gap,
    confidence,
    confidence_display,
    confidence_explanation,
    cumulative_cost,
    delta,
    export_story_json,
    flip_requirement,
    progress,
    scenario_band,
    residual_sensitivity,
    volta_mood,
    winner,
)
from p5.weekly import LongTrip, Trip, long_trips_from_dicts, trips_from_dicts
from p5.bias import bill_bands
from p5.interview import SPINE, build_interview_state, next_adaptive_question
from p5.model import (
    ROAD_CLASSES,
    MissingDataError,
    annual_tco,
    breakeven,
    capital_cost,
    effective_electricity_price,
    energy_per_km,
    fixed_costs,
    variable_cost,
)
from p5.parameters import load_parameters, needs_check
from p5.engine import engine_summary
from p5.impact import charging_stops_per_year, co2_annual, simulate_years, year_summary
from p5.levers import behavioural_levers, flip_in_habits, life_scenario
from p5.ranking import DECLARED as DECLARED_RANKING, rank_catalog
from p5.risk import regret_summary, risk_sentence

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
router = APIRouter(prefix="/api/interview")


def use_demo_catalog() -> bool:
    """Auto di prova forzate: solo per i test e gli script sulla coppia d'esempio (variabile P5_CATALOG_DEMO=1)."""
    return os.environ.get("P5_CATALOG_DEMO") == "1"


def _data():
    real = load_parameters(DATA / "parameters.yaml")
    params, borrowed = merge_parameters(real, load_parameters(DATA / "demo" / "parameters_demo.yaml"))
    catalog = load_catalog(DATA / "catalog.yaml")
    is_demo = len(catalog) == 0 or use_demo_catalog()
    if is_demo:
        catalog = load_catalog(DATA / "demo" / "catalog_demo.yaml")
    return params, borrowed, catalog, is_demo, load_profiles(DATA / "profiles.yaml")


class Bet(BaseModel):
    ev_wins: Optional[str] = None          # "si" | "no" | "non_so"
    km: Optional[float] = None


class InterviewIn(BaseModel):
    level: int = 1                         # 1 verdetto, 2 «perché questo numero?», 3 esperto
    overrides: dict[str, float] = Field(default_factory=dict)   # livello 3: valori base modificati
    thermal_id: str
    electric_id: str
    answers: dict[str, Any] = Field(default_factory=dict)
    bet: Bet = Field(default_factory=Bet)
    progress_max: int = 0
    current_stage: int = 0
    final: bool = False
    story: bool = False


def _thresholds(params) -> dict:
    return {k: params.value(f"experience.{k}") for k in ("volta_low", "volta_high", "gap_surprise", "robust_threshold",
                                                         "ready_hide_threshold")}


ADAPTIVE_LABELS = {"wallbox": "la wallbox", "incentive": "l'incentivo", "work": "la ricarica al lavoro",
                   "trips": "i viaggi lunghi", "pv": "il fotovoltaico"}


def suggested_pair(catalog, params, profiles, borrowed) -> Optional[dict]:
    """B7: la coppia termica–elettrica con il pareggio più vicino ai km tipici, senza risposte.

    Così l'esempio non dà un verdetto scontato. Calcolata dal modello, non scritta a mano.
    """
    typical = float(profiles.data["uncertainty"]["adt_km"]["base"])
    best = None
    thermals = [e for e in catalog.entries if not e.is_electric]
    electrics = [e for e in catalog.entries if e.is_electric]
    for t in thermals:
        for e in electrics:
            try:
                st = build_interview_state(t, e, {}, params, profiles, borrowed).state
                tt, ee, cc = st.build()
                be = breakeven(tt, ee, cc)
            except (ValueError, MissingDataError):
                continue
            if be.d_star is None:
                continue
            gap = abs(be.d_star - typical)
            if best is None or gap < best["gap_km"]:
                best = {"thermal_id": t.id, "electric_id": e.id, "d_star": be.d_star, "typical_km": typical, "gap_km": gap}
    return best


def _monthly_temps(place: Optional[str]) -> Optional[list]:
    """Temperature mensili del comune dal CSV; None se mancano (oggi ci sono solo le medie annue)."""
    if not place:
        return None
    import csv
    with (DATA / "climate_monthly_temp.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["comune"].lower() == str(place).lower():
                months = [row[m] for m in ("gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic")]
                return [float(v) for v in months] if all(months) else None
    return None


# C4: variabili che il tornado deve mostrare; se non hanno un intervallo lo si dichiara.
TORNADO_REQUIRED = ("common.fuel_price", "common.price_home", "common.price_public", "common.adt_km", "common.T", "common.r",
                    "thermal.residual_value", "electric.residual_value", "electric.fe_urban", "thermal.fe_urban",
                    "common.beta", "common.maintenance_km_share")


def scenario_ranges(state, params) -> dict:
    """C4: durata e tasso come scenari del tornado, con estremi da parameters.yaml e base = valore attuale."""
    out = {}
    for key, name in (("common.T", "experience.scenario_years"), ("common.r", "experience.scenario_rate")):
        spec = params.spec(name)
        cur = state.values.get(key)
        if cur is None or spec.min is None or spec.max is None:
            continue
        lo, hi = min(spec.min, cur), max(spec.max, cur)
        out[key] = Range(lo, cur, hi, spec.source)
    return out


def _km(v) -> str:
    return f"{v:,.0f}".replace(",", ".")


def _pct(v) -> str:
    return f"{v * 100:.0f}%".replace(".", ",")


def _pct1(v) -> str:
    return f"{v * 100:+.1f}%".replace(".", ",")


def validation_limit(params) -> dict:
    """Richiesta dell'8/12, punto 8: soglie di velocità provvisorie ed esito della settimana con le tracce GPS."""
    v = yaml.safe_load((DATA / "validazione.yaml").read_text(encoding="utf-8"))
    lo, hi = params.value("validation.speed_urban_max"), params.value("validation.speed_highway_min")
    win = params.value("validation.speed_window_s")
    errs = sorted(x["error"] for x in v["gps_vs_dashboard"])
    shares = {x["threshold_kmh"]: x["share"] for x in v["highway_share_by_threshold"]}
    share_txt = " e ".join(f"{_pct(sh)} con soglia {t:.0f} km/h" for t, sh in sorted(shares.items()))
    return {"title": "Tracce GPS e tipi di strada: soglie provvisorie",
            "text": f"Nelle tracce i km sono divisi per tipo di strada con la velocità media su finestre di {win:.0f} secondi: "
                    f"città fino a {lo:.0f} km/h, autostrada oltre {hi:.0f} km/h. Sono soglie provvisorie e contano molto: "
                    f"nelle tracce del gruppo ({v['tracks']} tracce, {v['km_total']} km) la quota di autostrada è {share_txt}. "
                    f"Il GPS è preciso (da {_pct1(errs[0])} a {_pct1(errs[-1])} rispetto al cruscotto); i km mancanti nascono "
                    "dalle registrazioni non avviate, quindi la sottostima dei km resta 0 finché la validazione non è chiusa."}


def declared_limits(params, borrowed) -> list[dict]:
    """E1: limiti dichiarati del modello, con i valori presi da parameters.yaml (nessun numero scritto qui)."""
    w, q, km_ref = params.spec("experience.weeks_per_year"), params.spec("category.maintenance_km_share"), params.spec("category.maintenance_km_ref")
    under = params.spec("experience.km_underestimation")
    n_example = len(borrowed)
    return [
        {"title": "Il valore residuo non dipende dai km",
         "text": "Il valore dell'auto a fine possesso è una quota del listino che cambia con gli anni ma non con la percorrenza. "
                 "Chi fa molti km avrà probabilmente un residuo più basso: quando basta poco a ribaltare il verdetto, il risultato lo dice."},
        {"title": "Coefficienti non calibrati",
         "text": "I correttivi del consumo (interpolazione tra città e 110 km/h, effetto del freddo e del caldo) sono ipotesi della "
                 "specifica o vengono da studi pubblicati, non da misure su queste auto: non sono stati calibrati con dati di guida reale."},
        {"title": "Settimane l'anno: un'ipotesi",
         "text": f"La settimana tipo diventa un anno moltiplicandola per {w.base:.0f} settimane (tra {w.min:.0f} e {w.max:.0f}). "
                 f"La sottostima dei km dichiarati vale {_pct(under.base)}, con un massimo di {_pct(under.max)}, "
                 "finché la validazione con le tracce GPS non darà un valore."},
        {"title": "Manutenzione e km: un'ipotesi",
         "text": f"La quota della manutenzione che cresce con i km (q) vale {_pct(q.base)}, tra {_pct(q.min)} e {_pct(q.max)}, "
                 f"e i km a cui si riferisce la media annua sono {_km(km_ref.base)} (tra {_km(km_ref.min)} e {_km(km_ref.max)}). "
                 "Sono valori provvisori da decidere dal gruppo."},
        validation_limit(params),
        {"title": "Valori provvisori",
         "text": (f"{n_example} parametri non hanno ancora un dato reale e usano un valore provvisorio, segnato «provvisorio» nella tabella. "
                  "Anche il catalogo delle auto è di prova finché non viene compilato.") if n_example else
                 "Tutti i parametri hanno un dato reale."},
    ]


@router.get("/setup")
def setup() -> dict:
    params, borrowed, catalog, is_demo, profiles = _data()
    terr_path = DATA / "territory.yaml"
    terr = yaml.safe_load(terr_path.read_text(encoding="utf-8"))
    return {
        "is_demo_catalog": is_demo,
        "stages": list(STAGES),
        "spine": list(SPINE),
        "km_bands": profiles.options("km_bands"),
        "road_mix": profiles.options("road_mix"),
        "parking": profiles.options("parking"),
        "years": profiles.data["years"]["options"],
        "uncertainty": profiles.data["uncertainty"],
        "municipalities": terr["municipalities"],
        "thresholds": _thresholds(params),
        "borrowed_count": len(borrowed),
        "week_templates": yaml.safe_load((DATA / "week_templates.yaml").read_text(encoding="utf-8")),
        "weeks_per_year": params.value("experience.weeks_per_year"),
        "km_reference": params.spec("experience.km_reference_it").base,
        "monte_carlo": {"samples": int(params.value("experience.mc_samples")), "seed": int(params.value("experience.mc_seed"))},
        "suggested_pair": suggested_pair(catalog, params, profiles, set(borrowed)),
        # File del 16/12: budget delle domande e fasce dei giochi «Indovina» (solo per le domande, mai nel calcolo)
        "max_adaptive": int(params.value("bias.max_adaptive")),
        "question_budget": int(params.value("bias.question_budget")),
        "bias": {"fuel_bill": bill_bands(params, "fuel_bill"), "power_bill": bill_bands(params, "power_bill")},
    }


@router.post("")
def evaluate(body: InterviewIn) -> dict:
    params, borrowed, catalog, is_demo, profiles = _data()
    try:
        thermal_entry, electric_entry = catalog.by_id(body.thermal_id), catalog.by_id(body.electric_id)
        built = build_interview_state(thermal_entry, electric_entry, body.answers, params, profiles, set(borrowed))
        state = built.state
        if body.overrides:
            unknown = set(body.overrides) - set(state.values)
            if unknown:
                raise ValueError(f"parametri sconosciuti: {', '.join(sorted(unknown))}")
            from dataclasses import replace as _replace
            state = _replace(state, values={**state.values, **{k: float(v) for k, v in body.overrides.items()}})
            built.example_keys -= set(body.overrides)
        thermal, electric, common = state.build()
    except KeyError as exc:
        raise HTTPException(status_code=422, detail=f"auto non in catalogo: {exc}") from exc
    except (ValueError, MissingDataError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    th = _thresholds(params)
    n, seed = int(params.value("experience.mc_samples")), int(params.value("experience.mc_seed"))
    shown = confidence_display(state, n, seed, built.example_keys)
    conf = shown["value"] if shown else 1.0
    d = delta(state)
    be = breakeven(thermal, electric, common)
    gap = bet_gap(body.bet.km, be.d_star)
    bet_wrong = body.bet.ev_wins in ("si", "no") and ((body.bet.ev_wins == "si") != (d < 0))
    mood = volta_mood(conf, th, bet_gap=gap if (gap is not None and body.current_stage >= len(STAGES) - 1) else None,
                      final=body.final)
    if bet_wrong and body.current_stage >= len(STAGES) - 1 and not body.final:
        mood = "sorpreso"
    prog = progress(body.progress_max, body.current_stage, conf, th["robust_threshold"])
    spine_done = all(k in body.answers for k in SPINE)
    # anche a confidenza robusta si può continuare ad affinare (B2): la domanda successiva c'è sempre
    nxt = next_adaptive_question(thermal_entry, electric_entry, body.answers, params, profiles, set(borrowed),
                                 profiles.data.get("next_question_criterion", "swing")) \
        if spine_done else None
    conf_text = confidence_explanation(state, shown["value"] if shown else None, th,
                                       ADAPTIVE_LABELS.get(nxt) if nxt else None)
    example = bool(built.example_keys)
    risk = regret_summary(state, n, seed, params.value("experience.regret_percentile")) if shown else None

    # ── Dati per i grafici (uno per domanda, §9.4) ──────────────────────────
    years = int(common.T)
    charts: dict = {}
    cap_t, cap_e = capital_cost(thermal, common), capital_cost(electric, common)
    charts["auto"] = {"years": years, "thermal": {"price": thermal.list_price, "residual": thermal.residual_value},
                      "electric": {"price": electric.list_price, "residual": electric.residual_value},
                      "example": any(k.endswith("residual_value") for k in built.example_keys)}
    km_points = [2000 * i for i in range(1, 21)]
    charts["km"] = {"km": km_points,
                    "thermal": [annual_tco(thermal, common, k) / k for k in km_points],
                    "electric": [annual_tco(electric, common, k) / k for k in km_points],
                    "user_km": common.adt_km, "example": "common.adt_km" in built.example_keys}
    per_class = {}
    for c in ROAD_CLASSES:
        only = {k: (1.0 if k == c else 0.0) for k in ROAD_CLASSES}
        per_class[c] = {"thermal_l": thermal.fe[c], "electric_kwh": electric.fe[c],
                        "thermal_eur_100km": energy_per_km(thermal, common, only) * 100,
                        "electric_eur_100km": energy_per_km(electric, common, only) * 100}
    charts["roads"] = {"classes": per_class, "alphas": common.alphas, "example": example}
    kwh_km = sum(common.alphas[k] * electric.fe[k] for k in ROAD_CLASSES) / 100
    month_km = common.adt_km / 12
    from dataclasses import replace as dc_replace
    home_only = dc_replace(common, beta=1.0)
    public_only = dc_replace(common, beta=0.0)
    charts["charging"] = {
        "monthly_home": kwh_km * month_km * effective_electricity_price(home_only),
        "monthly_public": kwh_km * month_km * effective_electricity_price(public_only),
        "monthly_yours": kwh_km * month_km * effective_electricity_price(common),
        "beta": common.beta, "wallbox_cost": electric.wallbox_cost, "example": example,
    }
    temps = _monthly_temps(body.answers.get("place"))
    try:
        trip = body.answers.get("trips") or {}
        leg = float(trip.get("km", 0)) / 2 if isinstance(trip, dict) else 0
        if built.weekly:
            leg = built.weekly["longest_trip_km"]
        wf = winter_feasibility(electric_entry, leg or 200, params)
        winter = {"range_km": wf["range_winter_km"], "usable_km": wf["usable_km"], "leg_km": leg or 200,
                  "needs_charging": wf["needs_charging"], "default_leg": not leg}
    except (MissingDataError, ValueError) as exc:
        winter = {"error": str(exc)}
    charts["place"] = {"monthly_temps": temps, "winter": winter,
                       "note": None if temps else "Per ora il comune non cambia il risultato: la stagione non è considerata."}
    if built.weekly:
        w = built.weekly
        charts["week"] = {"day_km": w["day_km"], "annual_km": w["annual_km"], "adt_km": w["adt_km"],
                          "adt_km_range": w["adt_km_range"], "longest_trip_km": w["longest_trip_km"],
                          "alphas": {"urban": w["alpha_urban"], "extra": w["alpha_extra"], "highway": w["alpha_highway"]},
                          "winter": winter}
    cum = cumulative_cost(state, years * 12)
    charts["years"] = {k: cum[k] for k in ("months", "thermal", "electric", "crossover_month",
                                           "crossover_within_horizon", "net_at_horizon", "horizon_months")}
    band = scenario_band(state)
    km_max = max(common.adt_km * 2, (be.d_star or 0) * 1.4, 20000)
    lines = {key: {"F": fixed_costs(v, common), "c": variable_cost(v, common)} for key, v in
             (("thermal", thermal), ("electric", electric))}
    flips = {}
    for p in ("common.fuel_price", "electric.incentive", "electric.discount", "common.adt_km"):
        flips[p] = {"current": state.values.get(p), "flip": flip_requirement(state, p)}
    residual = residual_sensitivity(state, params.value("experience.residual_sensitive_share"))
    if residual["sensitive"]:
        built.notes.append("Il verdetto dipende molto dal valore residuo, che qui non tiene conto dei km percorsi: "
                           "con molti km l'usato vale meno e il confronto può cambiare.")
    charts["verdict"] = {"residual": residual, "lines": lines, "km_max": km_max, "d_star": be.d_star, "status": be.status,
                         "user_km": common.adt_km, "band": band, "flips": flips,
                         "bet": {"ev_wins": body.bet.ev_wins, "km": body.bet.km, "gap": gap, "wrong": bet_wrong}}

    out = {
        "summary": {"annual_thermal": annual_tco(thermal, common), "annual_electric": annual_tco(electric, common),
                    "delta": d, "winner": winner(d), "confidence": shown["value"] if shown else None,
                    "confidence_example": bool(shown and shown["example"]), "confidence_text": conf_text,
                    "risk": None if risk is None else {"expected_regret": risk["expected_regret"], "regret_p90": risk["regret_p90"],
                                                       "chosen": risk["chosen"], "per_car": risk["per_car"],
                                                       "text": risk_sentence(risk, winner(d))},
                    "d_star": be.d_star, "status": be.status,
                    "years": years, "km": common.adt_km},
        "explain": explain_items(state, built, params) if body.level >= 2 else None,
        "parameters": parameter_panel(state, built) if body.level >= 3 else None,
        "mood": mood,
        "progress": prog,
        "next_question": nxt,
        "robust": conf >= th["robust_threshold"],
        "charts": charts,
        "notes": built.notes,
        "example": example,
        "is_demo_catalog": is_demo,
        "names": {"thermal": thermal_entry.display_name, "electric": electric_entry.display_name},
    }
    if body.story:
        verified = [k for k in state.values if k not in built.example_keys]
        cold_ratio = None
        cons = road_class_consumption(electric_entry, params)
        if cons.cold:
            cold_ratio = cons.cold["urban"] / cons.mild["urban"]
        scen = scenario_ranges(state, params)
        out["story"] = export_story_json(state, seed=seed, samples=n, monthly_temps=temps,
                                         cold_ratio=cold_ratio, hot_factor=params.value("experience.hot_factor"),
                                         verified_keys=verified, extra_ranges=scen,
                                         thresholds=th)
        out["story"]["tornado_missing"] = [_label(k) for k in TORNADO_REQUIRED
                                           if k in state.values and k not in state.ranges and k not in scen
                                           and k not in state.answered]
        out["story"]["tornado_answered"] = [_label(k) for k in TORNADO_REQUIRED
                                            if k in state.answered and k not in scen]
        out["ranges"] = {k: {"min": r.min, "base": r.base, "max": r.max, "source": r.source,
                             "current": state.values.get(k), "answered": k in state.answered}
                         for k, r in sorted(state.ranges.items())}
    return out


@router.post("/best")
def best_for_you(body: InterviewIn) -> dict:
    """«Migliore per te» (richiesta del 13/12, §1.2): tutte le auto del catalogo dello stesso segmento, con le
    risposte date. La classifica viene solo dalle formule del modello."""
    params, borrowed, catalog, is_demo, profiles = _data()
    try:
        chosen = [catalog.by_id(body.thermal_id), catalog.by_id(body.electric_id)]
    except KeyError as exc:
        raise HTTPException(status_code=422, detail=f"auto non in catalogo: {exc}") from exc
    segment = chosen[0].get("segment") or chosen[1].get("segment")
    if not segment:
        raise HTTPException(status_code=422, detail="le auto scelte non hanno un segmento")
    trip = body.answers.get("trips") or {}
    leg = float(trip.get("km", 0)) / 2 if isinstance(trip, dict) else 0
    out = rank_catalog(catalog.entries, body.answers, params, profiles, set(borrowed), segment=segment,
                       n=int(params.value("experience.mc_samples")), seed=int(params.value("experience.mc_seed")),
                       q=params.value("experience.regret_percentile"),
                       km_min=params.value("experience.envelope_km_min"),
                       km_max=params.value("experience.envelope_km_max"),
                       longest_trip_km=leg or None)
    out["chosen"] = [e.id for e in chosen]
    out["is_demo_catalog"] = is_demo
    out["other_segment"] = chosen[1].get("segment") if chosen[1].get("segment") != segment else None
    return out


class EngineIn(InterviewIn):
    segment: Optional[str] = None             # segmento della corsa del catalogo; di base quello dell'elettrica
    seed: Optional[int] = Field(None, ge=1, le=999_999)  # «nuovo seme» del pannello; di base quello dell'intervista


@router.post("/engine")
def engine(body: EngineIn) -> dict:
    """Pannello «Motore» (richiesta del 13/12, §5): scenari, convergenza, classifica, rischio. Tutto calcolato ora."""
    params, borrowed, catalog, is_demo, profiles = _data()
    try:
        thermal_entry, electric_entry = catalog.by_id(body.thermal_id), catalog.by_id(body.electric_id)
        state = build_interview_state(thermal_entry, electric_entry, body.answers, params, profiles, set(borrowed)).state
        state.build()
    except KeyError as exc:
        raise HTTPException(status_code=422, detail=f"auto non in catalogo: {exc}") from exc
    except (ValueError, MissingDataError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    n, base_seed = int(params.value("experience.mc_samples")), int(params.value("experience.mc_seed"))
    seed = body.seed or base_seed
    eng = engine_summary(state, n, seed)
    risk = regret_summary(state, n, seed, params.value("experience.regret_percentile")) if eng["trace"] else None
    segment = body.segment or electric_entry.get("segment") or thermal_entry.get("segment")
    ranking = rank_catalog(catalog.entries, body.answers, params, profiles, set(borrowed), segment=segment, n=n,
                           seed=seed, q=params.value("experience.regret_percentile"),
                           km_min=params.value("experience.envelope_km_min"),
                           km_max=params.value("experience.envelope_km_max")) if segment else None
    return {"engine": eng, "ranking": ranking,
            "risk": None if risk is None else {"expected_regret": risk["expected_regret"], "regret_p90": risk["regret_p90"],
                                               "text": risk_sentence(risk, eng["winner"])},
            "names": {"thermal": thermal_entry.display_name, "electric": electric_entry.display_name},
            "km": state.values["common.adt_km"], "is_demo_catalog": is_demo, "replay": False,
            "interview_seed": base_seed,
            "segments": sorted({e.get("segment") for e in catalog.entries if e.get("segment")})}


class HabitsIn(InterviewIn):
    life_from_year: Optional[int] = None      # scenario di vita: dall'anno N…
    life_km_after: Optional[float] = None     # …i km diventano questi


@router.post("/habits")
def habits(body: HabitsIn) -> dict:
    """Leve di comportamento e scenario di vita (richiesta del 13/12, §1.3): il pareggio in abitudini."""
    params, borrowed, catalog, is_demo, profiles = _data()
    try:
        state = build_interview_state(catalog.by_id(body.thermal_id), catalog.by_id(body.electric_id), body.answers,
                                      params, profiles, set(borrowed)).state
        state.build()
    except KeyError as exc:
        raise HTTPException(status_code=422, detail=f"auto non in catalogo: {exc}") from exc
    except (ValueError, MissingDataError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    weeks = params.value("experience.weeks_per_year")
    max_long = params.value("experience.lever_max_long_trips_added")
    week = body.answers.get("week")
    if isinstance(week, dict) and week.get("trips") is not None:
        source = "week"
        trips, long_trips = trips_from_dicts(week.get("trips") or []), long_trips_from_dicts(week.get("long_trips") or [])
    else:
        source = "tiles"           # senza settimana tipo: le tessere del simulatore, da aggiungere
        tiles = yaml.safe_load((DATA / "week_templates.yaml").read_text(encoding="utf-8")).get("tiles", [])
        trips = [Trip(km=float(t["km"]), shares=t["shares"], name=t["name"]) for t in tiles]
        trip = body.answers.get("trips") or {}
        long_trips = []
        if isinstance(trip, dict) and float(trip.get("km", 0) or 0) > 0:
            long_trips = [LongTrip(km=float(trip["km"]) / 2, times_per_year=float(trip.get("per_year", 0) or 0),
                                   name="Viaggio lungo")]
    levers = behavioural_levers(trips, long_trips, weeks, max_long)
    rows = flip_in_habits(state, levers)
    for row, lv in zip(rows, levers):
        row["unit"] = lv["unit"]
        row["current"] = lv["current"]
        if source == "tiles" and row["direction"] == "remove":
            row["possible"] = None    # non sappiamo quante volte le fai oggi
    out = {"source": source, "levers": rows, "delta": delta(state), "winner": winner(delta(state)),
           "km": state.values["common.adt_km"], "years": int(round(state.values["common.T"])), "life": None}
    if body.life_from_year is not None and body.life_km_after is not None:
        try:
            out["life"] = life_scenario(state, float(body.life_km_after), int(body.life_from_year))
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    return out


@router.post("/impact")
def impact(body: InterviewIn) -> dict:
    """Oltre al costo (richiesta del 13/12, §1.4): CO₂ in uso, soste di ricarica in viaggio, km degli anni simulati."""
    params, borrowed, catalog, is_demo, profiles = _data()
    try:
        thermal_entry, electric_entry = catalog.by_id(body.thermal_id), catalog.by_id(body.electric_id)
        state = build_interview_state(thermal_entry, electric_entry, body.answers, params, profiles, set(borrowed)).state
        state.build()
    except KeyError as exc:
        raise HTTPException(status_code=422, detail=f"auto non in catalogo: {exc}") from exc
    except (ValueError, MissingDataError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    fuel = "diesel" if thermal_entry.powertrain == "ice_diesel" else "petrol"
    out = {"co2": co2_annual(state, fuel, params), "stops": None, "years": None}
    try:
        usable = winter_feasibility(electric_entry, 1.0, params)["usable_km"]
    except MissingDataError:
        usable = None
    week = body.answers.get("week")
    if isinstance(week, dict) and week.get("trips") is not None:
        trips, long_trips = trips_from_dicts(week.get("trips") or []), long_trips_from_dicts(week.get("long_trips") or [])
        ws = params.spec("experience.weeks_per_year")
        under = params.spec("experience.km_underestimation")
        years = simulate_years(trips, long_trips, weeks={"min": ws.min, "base": ws.base, "max": ws.max},
                               extra_max=under.max if week.get("forgot") == "maybe" else (under.base or 0.0),
                               n=int(params.value("experience.mc_samples")), seed=int(params.value("experience.mc_seed")))
        out["years"] = year_summary(years, long_trips, usable)
    else:
        trip = body.answers.get("trips") or {}
        long_trips = []
        if isinstance(trip, dict) and float(trip.get("km", 0) or 0) > 0:
            long_trips = [LongTrip(km=float(trip["km"]) / 2, times_per_year=float(trip.get("per_year", 0) or 0))]
    if usable and long_trips:
        out["stops"] = {"per_year": charging_stops_per_year(long_trips, usable), "usable_km": usable,
                        "trips_per_year": sum(t.times_per_year for t in long_trips)}
    return out


# ── Livello 2: «Perché questo numero?» (§9.11) ──────────────────────────────

ITEM_FORMULAS = {
    "depreciation": ("Svalutazione", "(P − R / (1+r)^T) · a, con P = listino − sconto + immatricolazione + wallbox, se va comprata",
                     ("list_price", "registration_cost", "residual_value", "wallbox_cost", "common.r", "common.T")),
    "incentive": ("Incentivo", "− incentivo · a", ("incentive", "common.r", "common.T")),
    "insurance": ("Assicurazione", "premio annuo", ("insurance",)),
    "road_tax": ("Bollo", "a · Σ bollo dell'anno y / (1+r)^y: ogni pagamento attualizzato e ripartito sugli anni", ("road_tax", "common.r", "common.T")),
    "energy": ("Energia", "km · Σ α_k · consumo_k / 100 · prezzo (elettrica: prezzo medio casa e colonnina diviso il rendimento)",
               ("common.adt_km", "common.alpha_urban", "common.alpha_highway", "fe_urban", "fe_extra", "fe_highway",
                "common.fuel_price", "common.price_home", "common.price_public", "common.beta", "common.eta_home", "common.eta_public",
                "common.pv_share")),
    "maintenance": ("Manutenzione", "(1 − q) · M_annua_rif + q · M_annua_rif / km_rif · km",
                    ("maintenance_annual_ref", "common.maintenance_km_ref", "common.maintenance_km_share", "common.adt_km")),
}


def explain_items(state, built, params) -> dict:
    """Per ogni voce di costo e ogni auto: valore annuo, formula, valori usati con fonte e data."""
    from p5.model import breakdown
    thermal, electric, common = state.build()
    out = {}
    for prefix, vehicle in (("thermal", thermal), ("electric", electric)):
        bd = breakdown(vehicle, common)
        items = []
        for item, (label, formula, keys) in ITEM_FORMULAS.items():
            if item == "energy" and prefix == "thermal":
                keys = tuple(k for k in keys if not k.startswith(("common.price", "common.beta", "common.eta", "common.pv")))
            if item == "energy" and prefix == "electric":
                keys = tuple(k for k in keys if k != "common.fuel_price")
            inputs = []
            for k in keys:
                full = k if k.startswith("common.") else f"{prefix}.{k}"
                if full not in state.values:
                    continue
                inputs.append({"key": full, "value": state.values[full], "source": built.sources.get(full, ""),
                               "example": full in built.example_keys})
            items.append({"item": item, "label": label, "annual": bd[item], "formula": formula, "inputs": inputs})
        out[prefix] = items
    return out


def parameter_panel(state, built) -> list:
    """Livello 3: tutte le variabili con valore, intervallo, fonte e stato (risposta, esempio)."""
    rows = []
    for k in sorted(state.values):
        r = state.ranges.get(k)
        rows.append({"key": k, "value": state.values[k], "min": r.min if r else None, "base": r.base if r else None,
                     "max": r.max if r else None, "source": built.sources.get(k, r.source if r else ""),
                     "answered": k in state.answered, "example": k in built.example_keys,
                     "to_check": k not in built.example_keys and k not in state.answered
                     and needs_check(built.sources.get(k, r.source if r else ""))})
    return rows


class BiasIn(BaseModel):
    """File del 16/12, fase 4: risposte dei giochi, lette dalla sessione solo per calcolare i divari dopo il verdetto.

    Non si salvano e non entrano nel verdetto (che si calcola con `POST /api/interview`, senza queste risposte).
    """
    thermal_id: str
    electric_id: str
    answers: dict[str, Any] = Field(default_factory=dict)
    bias: dict[str, Any] = Field(default_factory=dict)


@router.post("/bias")
def bias(body: BiasIn) -> dict:
    from p5.bias import annual_trips, bias_report, real_range_km
    from p5.catalog import road_class_consumption
    from p5.model import breakdown
    from p5.weekly import long_trips_from_dicts, trips_from_dicts
    params, borrowed, catalog, is_demo, profiles = _data()
    try:
        thermal_entry, electric_entry = catalog.by_id(body.thermal_id), catalog.by_id(body.electric_id)
        built = build_interview_state(thermal_entry, electric_entry, body.answers, params, profiles, set(borrowed))
        thermal, electric, common = built.state.build()
    except KeyError as exc:
        raise HTTPException(status_code=422, detail=f"auto non in catalogo: {exc}") from exc
    except (ValueError, MissingDataError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    b = body.bias
    week = body.answers.get("week") if isinstance(body.answers.get("week"), dict) else None
    trips = annual_trips(trips_from_dicts(week.get("trips") or []), long_trips_from_dicts(week.get("long_trips") or []),
                         params.value("experience.weeks_per_year"), b.get("longest_km"), b.get("longest_times")) if week else []
    range_km = b.get("range_guess_km")
    if not isinstance(range_km, (int, float)) or range_km <= 0:   # autonomia mostrata nel gioco; altrimenti dal catalogo
        try:
            cons = road_class_consumption(electric_entry, params)
            range_km = real_range_km(electric_entry.get("battery_usable_kwh"), cons.mild["highway"])
        except MissingDataError:
            range_km = None
    report = bias_report(
        trips=trips, range_km=range_km, reserve=b.get("reserve"), default_share=params.value("bias.usable_share"),
        # 17/12: per ora solo il bias sull'autonomia; le stime sul conto (sviluppo futuro) non entrano nel resoconto
        range_guess=b.get("range_guess"), bill_thermal=None, bill_electric=None,
        fuel_bands=bill_bands(params, "fuel_bill"), power_bands=bill_bands(params, "power_bill"),
        model_thermal=breakdown(thermal, common)["energy"], model_electric=breakdown(electric, common)["energy"],
        range_threshold=params.value("bias.gap_range_threshold"), saving_threshold=params.value("bias.gap_saving_threshold"))
    report["names"] = {"thermal": thermal_entry.display_name, "electric": electric_entry.display_name}
    report["fast_mode"] = week is None
    if report["costs"]:   # intervallo del modello sugli stessi scenari della confidenza
        from p5.experience import energy_range
        report["costs"]["model_range"] = energy_range(built.state, int(params.value("experience.mc_samples")),
                                                      int(params.value("experience.mc_seed")))
    lk, lt = b.get("longest_km"), b.get("longest_times")
    if report["range"] and isinstance(lk, (int, float)) and isinstance(lt, (int, float)) and lk > 0 and lt > 0:
        report["range"]["longest"] = {"km": lk, "times": lt, "covered": lk <= report["range"]["usable_km"]}
    return report


@router.get("/formulas")
def formulas() -> dict:
    """Formule della pagina a scroll, con simboli e unità (richiesta dell'8/12, punto 1)."""
    from p5.formulas import as_dict
    return as_dict()


@router.get("/methodology")
def methodology() -> dict:
    """Pagina Metodologia e fonti: formule, ipotesi, tutti i parametri con la fonte (§9.11, livello 3)."""
    params, borrowed, _, _, profiles = _data()
    rows = [{"key": k, "unit": sp.unit, "min": sp.min, "base": sp.base, "max": sp.max, "source": sp.source,
             "date": sp.date, "note": sp.note, "kind": sp.kind, "territory": sp.territory, "example": k in borrowed,
             "to_check": k not in borrowed and needs_check(sp.source)} for k, sp in sorted(params.specs.items())]
    extra = ["La settimana tipo è estesa a tutto l'anno moltiplicandola per le settimane utili, da 44 a 52; le persone tendono a sottostimare i viaggi occasionali.",
             "I modelli di settimana e gli intervalli di «non so» sono ipotesi del gruppo finché non hanno una fonte.",
             "La confidenza è la quota di scenari plausibili, non una probabilità statistica.",
             "Il rischio in euro usa gli stessi scenari della confidenza: per ogni scenario, quanto si spende in più rispetto all'auto che in quello scenario costa meno (rimpianto). Il valore di conoscere un dato è approssimato dividendo gli scenari in gruppi per valore di quel dato.",
             "«La migliore per te nel catalogo»: ogni auto dello stesso segmento è una retta, costo annuo = F + c · km, con le tue risposte. Gli scenari sono condivisi: ogni dato incerto cade nello stesso punto del proprio intervallo per tutte le auto (stesso prezzo del carburante, stesse tariffe), un'ipotesi dichiarata. Un'auto «mai la più economica» non vince a nessuna percorrenza del grafico dei km."]
    extra += list(DECLARED_RANKING)
    extra += ["Leve di comportamento: ogni abitudine della settimana tipo vale km l'anno con le sue strade (una volta alla settimana = km a tratta · 2 · settimane utili). Il costo è lineare nei km di ogni tipo di strada, quindi il numero di volte che ribalta il verdetto si ricava in forma chiusa.",
              "CO₂ in uso: termica = km · consumo · densità · fattore del carburante; elettrica = km · consumo · energia prelevata dalla rete · fattore ISPRA dei consumi elettrici. La quota da fotovoltaico proprio conta come a emissione nulla; non è contata la costruzione dell'auto e della batteria.",
              "Soste di ricarica in viaggio: per ogni tratta lunga, autonomia invernale usabile e partenza a batteria piena a ogni tratta (ipotesi).",
              "Scenari di vita: se i km cambiano negli anni, il confronto usa il km equivalente scontato, Σ km_y (1+r)^−y / Σ (1+r)^−y; le quote di strada restano quelle di oggi. Gli scenari sono scelti da te, non sono previsioni."]
    return {"hypotheses": list(HYPOTHESES) + extra, "parameters": rows, "limits": declared_limits(params, borrowed),
            "profiles_source": profiles.source, "uncertainty": profiles.data["uncertainty"]}
