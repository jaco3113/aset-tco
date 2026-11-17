"""Analisi M4: sensibilità, scenari, Monte Carlo, fattibilità invernale, ricarica a casa.
Dati di prova inventati, tranne il caso della specifica §14.2 sull'autonomia."""
from pathlib import Path

import pytest

from p5 import load_catalog, load_parameters
from p5.analysis import (
    evaluate,
    home_charging_value,
    monte_carlo,
    scenario_verdict,
    sensitivity,
    spider,
    winter_feasibility,
    winter_range_km,
)
from p5.configurator import Answers, load_profiles, merge_parameters

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def ctx():
    params, _ = merge_parameters(load_parameters(ROOT / "data" / "parameters.yaml"),
                                 load_parameters(ROOT / "data" / "demo" / "parameters_demo.yaml"))
    cat = load_catalog(ROOT / "tests" / "fixtures" / "catalog_test.yaml")
    return {"params": params, "profiles": load_profiles(ROOT / "data" / "profiles.yaml"),
            "t": cat.by_id("test_petrol_a"), "e": cat.by_id("test_bev_a"),
            "answers": Answers(parking="private_box", long_trips_per_year=4, long_trip_km=600)}


def test_winter_range_spec_example():
    # specifica §14.2: ë-C3 44 kWh, 43,8 kWh utili, 243 Wh/km a 110 km/h d'inverno → circa 180 km
    assert winter_range_km(43.8, 243) == pytest.approx(180, rel=0.01)


def test_winter_feasibility(ctx):
    res = winter_feasibility(ctx["e"], 300, ctx["params"])
    assert res["range_winter_km"] == pytest.approx(40 * 1000 / 235)
    assert res["usable_km"] == pytest.approx(0.8 * res["range_winter_km"])
    assert res["needs_charging"] is True
    assert winter_feasibility(ctx["e"], 100, ctx["params"])["needs_charging"] is False


def test_sensitivity_rows(ctx):
    out = sensitivity(ctx["t"], ctx["e"], ctx["answers"], ctx["params"], ctx["profiles"])
    keys = {r["key"] for r in out["rows"]}
    assert "common.fuel_price_petrol" in keys and "model.extra_interp" in keys
    fuel = next(r for r in out["rows"] if r["key"] == "common.fuel_price_petrol")
    # carburante più caro → l'elettrica guadagna (ΔTCO scende); il minimo reale coincide con il base
    assert fuel["high_tco_shift"] < 0
    assert fuel["low_tco_shift"] == pytest.approx(0)
    home = next(r for r in out["rows"] if r["key"] == "common.price_home")
    assert home["low_tco_shift"] < 0 < home["high_tco_shift"]
    unaffected = next(r for r in out["rows"] if r["key"] == "category.residual_share_ice_3y")
    assert unaffected["impact_tco"] == pytest.approx(0)   # gli anni scelti sono 5


def test_scenarios_bracket_the_base(ctx):
    out = scenario_verdict(ctx["t"], ctx["e"], ctx["answers"], ctx["params"], ctx["profiles"])
    assert out["favourable"]["delta_tco"] <= out["base"]["delta_tco"] <= out["unfavourable"]["delta_tco"]
    assert out["verdict"] in ("ev_always", "depends", "thermal_always")
    lo, hi = out["interval"]
    assert lo == out["favourable"]["delta_tco"] and hi == out["unfavourable"]["delta_tco"]


def test_spider_passes_through_base(ctx):
    out = spider(ctx["t"], ctx["e"], ctx["answers"], ctx["params"], ctx["profiles"])
    for s in out["series"]:
        mid = next(p for p in s["points"] if p["position"] == 0)
        assert mid["delta_tco"] == pytest.approx(out["base_delta_tco"])


def test_monte_carlo_reproducible(ctx):
    a = monte_carlo(ctx["t"], ctx["e"], ctx["answers"], ctx["params"], ctx["profiles"], samples=100, seed=4)
    b = monte_carlo(ctx["t"], ctx["e"], ctx["answers"], ctx["params"], ctx["profiles"], samples=100, seed=4)
    assert a == b
    assert 0 <= a["prob_ev_cheaper"] <= 1
    assert sum(a["histogram"]["counts"]) == a["valid"]


def test_home_charging_value(ctx):
    out = home_charging_value(ctx["t"], ctx["e"], ctx["answers"], ctx["params"], ctx["profiles"])
    assert out["beta"] > 0
    assert out["annual_value"] == pytest.approx(out["annual_without"] - out["annual_with"])
    assert out["annual_value"] > 0    # con i dati di prova la ricarica a casa conviene


def test_needs_one_thermal_and_one_electric(ctx):
    with pytest.raises(ValueError):
        sensitivity(ctx["e"], ctx["e"], ctx["answers"], ctx["params"], ctx["profiles"])


def test_evaluate(ctx):
    res = evaluate(ctx["t"], ctx["e"], ctx["answers"], ctx["params"], ctx["profiles"])
    assert res["delta_tco"] == pytest.approx(res["tco_electric"] - res["tco_thermal"])
