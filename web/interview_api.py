"""API dell'intervista con Volta (specifica v3, §9). Tutti i numeri vengono dal modello."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from p5.analysis import winter_feasibility
from p5.catalog import load_catalog, road_class_consumption
from p5.configurator import load_profiles, merge_parameters
from p5.experience import (
    STAGES,
    bet_gap,
    confidence,
    cumulative_cost,
    delta,
    export_story_json,
    flip_requirement,
    progress,
    scenario_band,
    volta_mood,
    winner,
)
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
from p5.parameters import load_parameters

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
router = APIRouter(prefix="/api/interview")


def _data():
    real = load_parameters(DATA / "parameters.yaml")
    params, borrowed = merge_parameters(real, load_parameters(DATA / "demo" / "parameters_demo.yaml"))
    catalog = load_catalog(DATA / "catalog.yaml")
    is_demo = len(catalog) == 0
    if is_demo:
        catalog = load_catalog(DATA / "demo" / "catalog_demo.yaml")
    return params, borrowed, catalog, is_demo, load_profiles(DATA / "profiles.yaml")


class Bet(BaseModel):
    ev_wins: Optional[str] = None          # "si" | "no" | "non_so"
    km: Optional[float] = None


class InterviewIn(BaseModel):
    thermal_id: str
    electric_id: str
    answers: dict[str, Any] = Field(default_factory=dict)
    bet: Bet = Field(default_factory=Bet)
    progress_max: int = 0
    current_stage: int = 0
    final: bool = False
    story: bool = False


def _thresholds(params) -> dict:
    return {k: params.value(f"experience.{k}") for k in ("volta_low", "volta_high", "gap_surprise", "robust_threshold")}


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


@router.get("/setup")
def setup() -> dict:
    params, borrowed, catalog, is_demo, profiles = _data()
    terr_path = DATA / "territory.yaml"
    import yaml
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
    }


@router.post("")
def evaluate(body: InterviewIn) -> dict:
    params, borrowed, catalog, is_demo, profiles = _data()
    try:
        thermal_entry, electric_entry = catalog.by_id(body.thermal_id), catalog.by_id(body.electric_id)
        built = build_interview_state(thermal_entry, electric_entry, body.answers, params, profiles, set(borrowed))
        state = built.state
        thermal, electric, common = state.build()
    except KeyError as exc:
        raise HTTPException(status_code=422, detail=f"auto non in catalogo: {exc}") from exc
    except (ValueError, MissingDataError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    th = _thresholds(params)
    n, seed = int(params.value("experience.mc_samples")), int(params.value("experience.mc_seed"))
    conf = confidence(state, n, seed)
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
    nxt = next_adaptive_question(thermal_entry, electric_entry, body.answers, params, profiles, set(borrowed)) \
        if spine_done and conf < th["robust_threshold"] else None
    example = bool(built.example_keys)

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
        wf = winter_feasibility(electric_entry, leg or 200, params)
        winter = {"range_km": wf["range_winter_km"], "usable_km": wf["usable_km"], "leg_km": leg or 200,
                  "needs_charging": wf["needs_charging"], "default_leg": not leg}
    except (MissingDataError, ValueError) as exc:
        winter = {"error": str(exc)}
    charts["place"] = {"monthly_temps": temps, "winter": winter,
                       "note": None if temps else "Temperature mensili del comune non ancora disponibili: la stagione non è considerata."}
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
    charts["verdict"] = {"lines": lines, "km_max": km_max, "d_star": be.d_star, "status": be.status,
                         "user_km": common.adt_km, "band": band, "flips": flips,
                         "bet": {"ev_wins": body.bet.ev_wins, "km": body.bet.km, "gap": gap, "wrong": bet_wrong}}

    out = {
        "summary": {"annual_thermal": annual_tco(thermal, common), "annual_electric": annual_tco(electric, common),
                    "delta": d, "winner": winner(d), "confidence": conf, "d_star": be.d_star, "status": be.status,
                    "years": years, "km": common.adt_km},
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
        out["story"] = export_story_json(state, seed=seed, samples=min(n, 400), monthly_temps=temps,
                                         cold_ratio=cold_ratio, hot_factor=params.value("experience.hot_factor"),
                                         verified_keys=verified)
        out["ranges"] = {k: {"min": r.min, "base": r.base, "max": r.max, "source": r.source,
                             "current": state.values.get(k), "answered": k in state.answered}
                         for k, r in sorted(state.ranges.items())}
    return out
