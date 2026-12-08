"""8/12 punto 1: ogni formula mostrata nella pagina a scroll coincide con il codice del modello.

La stessa espressione (`Formula.expr`), con i nomi dei simboli del codice e di parameters.yaml, viene valutata
sui numeri di un caso e confrontata con la funzione del modello.
"""
import dataclasses
from pathlib import Path

import pytest
import yaml

from p5.experience import cumulative_cost, flip_requirement, delta, monte_carlo_cloud, confidence, temperature_factor
from p5.formulas import DERIVED, FORMULAS, STEP_TEXT, as_dict
from p5.interview import build_interview_state
from p5.model import (annual_tco, annuity_factor, breakeven, capital_cost, effective_electricity_price, energy_per_km,
                      fixed_costs, maintenance_split, purchase_price, road_tax_equivalent, variable_cost)
from web.interview_api import _data

ROOT = Path(__file__).resolve().parents[1]
REL = 1e-12


@pytest.fixture(scope="module")
def case():
    params, borrowed, catalog, _, profiles = _data()
    built = build_interview_state(catalog.by_id("test_suv_petrol"), catalog.by_id("test_bev_a"),
                                  {"km": 10250, "roads": "mixed", "parking": "private_box", "years": 5},
                                  params, profiles, set(borrowed))
    t, e, c = built.state.build()
    return built.state, t, e, c


def ev(fid, **ns):
    # i nomi stanno nei globali: le espressioni con sum(... for ...) li vedono
    return eval(FORMULAS[fid].expr, {"sum": sum, "range": range, "int": int, "min": min, **ns})


def common_ns(c):
    return {f.name: getattr(c, f.name) for f in dataclasses.fields(c)}


def vehicle_ns(v):
    ns = {f.name: getattr(v, f.name) for f in dataclasses.fields(v)}
    ns.update({f"fe_{k}": x for k, x in v.fe.items()})
    return ns


def test_annuity(case):
    _, _, _, c = case
    assert ev("annuity", r=c.r, T=c.T) == pytest.approx(annuity_factor(c.r, c.T), rel=REL)


def test_purchase_and_fixed(case):
    _, t, e, c = case
    for v in (t, e):
        ns = {**common_ns(c), **vehicle_ns(v)}
        if not (v.is_electric and c.beta > 0 and v.wallbox_status == "to_buy"):
            ns["wallbox_cost"] = 0.0
        assert ev("purchase", **ns) == pytest.approx(purchase_price(v, c), rel=REL)
        ns.update(P=purchase_price(v, c), a=annuity_factor(c.r, c.T),
                  road_tax_eq=road_tax_equivalent(v.road_tax_schedule, c.r, c.T))
        assert ev("fixed", **ns) == pytest.approx(fixed_costs(v, c), rel=REL)


def test_road_tax_schedule():
    sched, r, T = [0, 0, 0, 0, 0, 25, 25, 25], 0.03, 8
    assert ev("road_tax", a=annuity_factor(r, T), road_tax=sched, r=r, T=T) == pytest.approx(road_tax_equivalent(sched, r, T), rel=REL)


def test_maintenance():
    got = ev("maintenance", maintenance_km_share=0.5, maintenance_annual_ref=314, maintenance_km_ref=12000)
    assert got == pytest.approx(maintenance_split(314, 12000, 0.5), rel=REL)


def test_variable_costs(case):
    _, t, e, c = case
    ns = {**common_ns(c), **vehicle_ns(t)}
    assert ev("variable_thermal", **ns) == pytest.approx(variable_cost(t, c), rel=REL)
    ns = {**common_ns(c), **vehicle_ns(e), "price_eff": effective_electricity_price(c), "g_urban": 1, "g_extra": 1, "g_highway": 1}
    assert ev("price_eff", **ns) == pytest.approx(effective_electricity_price(c), rel=REL)
    assert ev("variable_electric", **ns) == pytest.approx(variable_cost(e, c), rel=REL)
    g = {"urban": 1.2, "extra": 1.1, "highway": 1.05}
    ns.update({f"g_{k}": x for k, x in g.items()})
    assert ev("variable_electric", **ns) - e.maintenance_per_km == pytest.approx(energy_per_km(e, c, temperature_factors=g), rel=REL)


def test_tco_delta_breakeven(case):
    state, t, e, c = case
    F_T, F_E, c_T, c_E = fixed_costs(t, c), fixed_costs(e, c), variable_cost(t, c), variable_cost(e, c)
    assert ev("tco", F=F_T, c=c_T, adt_km=c.adt_km) == pytest.approx(annual_tco(t, c), rel=REL)
    assert ev("delta", tco_E=annual_tco(e, c), tco_T=annual_tco(t, c)) == pytest.approx(delta(state), rel=1e-9)
    assert ev("breakeven", F_E=F_E, F_T=F_T, c_T=c_T, c_E=c_E) == pytest.approx(breakeven(t, e, c).d_star, rel=REL)


def test_season():
    temps = [5, 6, 10, 14, 18, 23, 20, 19, 16, 12, 8, -10]           # tutte ≤ 23 °C: vale il ramo del freddo
    assert ev("season", cold_ratio=1.5, temp=temps) == pytest.approx(temperature_factor(1.5, temps, 1.12), rel=REL)


def test_confidence(case):
    state = case[0]
    cloud = monte_carlo_cloud(state, 400, 1)
    base_ev = delta(state) < 0
    same = [(p["delta"] < 0) == base_ev for p in cloud]
    assert ev("confidence", same_winner=same, N=len(same)) == pytest.approx(confidence(state, 400, 1), rel=REL)


def test_cumulative(case):
    state, t, e, c = case
    cum = cumulative_cost(state, 60)
    from p5.experience import _yearly_running
    for v, key in ((t, "thermal"), (e, "electric")):
        running = [_yearly_running(v, c, y) for y in range(1, 6)]
        for m in (0, 1, 13, 60):
            got = ev("cumulative", P=purchase_price(v, c), incentive=v.incentive, running=running, month=m)
            assert got == pytest.approx(cum[key][m], rel=1e-9)


def test_flip(case):
    state = case[0]
    x = flip_requirement(state, "common.fuel_price")
    assert ev("flip", x_flip=x) == x and delta(state, {"common.fuel_price": x}) == pytest.approx(0, abs=1e-6)


def test_every_formula_is_checked():
    names = {n[len("test_"):] for n in globals() if n.startswith("test_")}
    checked = {"annuity", "purchase", "fixed", "road_tax", "maintenance", "variable_thermal", "variable_electric",
               "price_eff", "tco", "delta", "breakeven", "season", "confidence", "cumulative", "flip"}
    assert set(FORMULAS) == checked
    assert names


def test_symbol_names_match_code_and_parameters():
    """Ogni simbolo ha il nome di un parametro di parameters.yaml, di un campo del modello o di una grandezza calcolata."""
    from p5.model import CommonParams, VehicleParams
    data = yaml.safe_load((ROOT / "data" / "parameters.yaml").read_text(encoding="utf-8"))
    yaml_names = {name for group in data.values() for name in group}
    yaml_names |= {n.rsplit("_", 1)[0] for n in yaml_names if n.endswith(("_ice", "_bev"))}   # insurance_ice → insurance
    fields = {f.name for f in dataclasses.fields(CommonParams)} | {f.name for f in dataclasses.fields(VehicleParams)}
    for f in FORMULAS.values():
        assert f.symbols, f.id
        for s in f.symbols:
            assert s.name in yaml_names | fields | DERIVED, (f.id, s.name)
            assert s.meaning and s.unit, (f.id, s.name)


def test_minimum_formulas_and_steps():
    """TCO = F + c·km, annualità, D* = ΔF/Δc, confidenza; ogni passo dice cosa entra, cosa esce e perché."""
    assert {"tco", "annuity", "breakeven", "confidence"} <= set(FORMULAS)
    d = as_dict()
    for step, t in STEP_TEXT.items():
        if step == "hypotheses":
            continue
        assert t["in"] and t["out"] and t["why"] and t["formulas"], step
        assert all(fid in d["formulas"] for fid in t["formulas"])
    units = {s["unit"] for f in d["formulas"].values() for s in f["symbols"]}
    assert {"€", "€/anno", "km/anno", "€/km", "l/100 km", "kWh/100 km", "anni"} <= units
